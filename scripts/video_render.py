"""DART-RIFT video görüntüleyicisi — benzetim motoruyla (NVIDIA Warp) GPU ışın izleme.

Benzetimi koşturan motor (Warp) görüntüyü de üretir: her SPH parçacığı,
kütlesi ve başlangıç yoğunluğundan gelen **eşdeğer hacimli küre** olarak
ışın izlenir. Elle çizilmiş hiçbir cisim yoktur; yazılar, ölçek çubuğu ve
renk çubukları kurgu aşamasında (`video_kurgu.py`) eklenir ve öyle
etiketlenir.

## Üç kip

- **küre** — 3B ışın izleme. Yüzey parlaklığı havasız cisimler için
  kullanılan Lommel–Seeliger + Lambert karışımı (McEwen'in "ay-Lambert"
  yasası); güneşe doğru **gölge ışını**; isteğe bağlı kesit düzlemi
  (düzlemin bir yanındaki parçacıklar sahneden çıkarılır, iç görünür).
- **dilim** — kesit düzleminde SPH ara değerlemesi (Wendland C2, her
  parçacığın kendi `h`'si, Shepard normalleştirmesi). Basınç, hız gibi
  alanların 2B haritası; şok cephesi böyle görünür.
- **toz** — uzağa saçılan ejekta için optik derinlik. Parçacık kütlesi
  `m`, tane yarıçapı `a` ve tane yoğunluğu `ρ_t` **varsayımıyla** kesit
  alanına çevrilir (`σ = 3 m / (4 ρ_t a)`), piksel başına `τ` toplanır,
  parlaklık `1 − e^(−τ)`. Gövdenin derinlik tamponu örtmeyi verir.
  Varsayım yalnız görüntü içindir; hiçbir sayıya girmez.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import warp as wp

__all__ = [
    "Kamera",
    "Goruntuleyici",
    "kure_yaricaplari",
    "srgb_dogrusal",
    "ton_esle",
    "renk_haritasi",
]


# ---------------------------------------------------------------- kamera --
@dataclass
class Kamera:
    """İğne deliği kamera. `fov` düşey görüş açısı [derece]."""

    konum: tuple
    hedef: tuple
    yukari: tuple = (0.0, 0.0, 1.0)
    fov: float = 30.0

    def taban(self):
        o = np.asarray(self.konum, np.float64)
        f = np.asarray(self.hedef, np.float64) - o
        f /= np.linalg.norm(f)
        y = np.asarray(self.yukari, np.float64)
        r = np.cross(f, y)
        nr = np.linalg.norm(r)
        if nr < 1e-9:
            # yukari ileriye paralel: herhangi bir dik eksen sec
            y = np.array([1.0, 0.0, 0.0]) if abs(f[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            r = np.cross(f, y)
            nr = np.linalg.norm(r)
        r /= nr
        u = np.cross(r, f)
        return o, f, r, u

    def piksel_olcegi(self, H: int, uzaklik: float) -> float:
        """`uzaklik`taki bir pikselin metre karşılığı (ölçek çubuğu için)."""
        return 2.0 * uzaklik * math.tan(math.radians(self.fov) / 2.0) / H


# ------------------------------------------------------------ warp kodu --
@wp.func
def _kure_kesis(o: wp.vec3, d: wp.vec3, c: wp.vec3, r: float) -> float:
    oc = o - c
    b = wp.dot(oc, d)
    cc = wp.dot(oc, oc) - r * r
    disk = b * b - cc
    if disk < 0.0:
        return -1.0
    s = wp.sqrt(disk)
    t = -b - s
    if t > 1.0e-5:
        return t
    t = -b + s
    if t > 1.0e-5:
        return t
    return -1.0


@wp.func
def _en_yakin(bvh: wp.uint64, o: wp.vec3, d: wp.vec3,
              merkez: wp.array(dtype=wp.vec3), yaricap: wp.array(dtype=float),
              t_ust: float):
    q = wp.bvh_query_ray(bvh, o, d, -1)
    i = int(0)
    t_en = t_ust
    vurus = int(-1)
    while wp.bvh_query_next(q, i, t_en):
        t = _kure_kesis(o, d, merkez[i], yaricap[i])
        if t > 0.0 and t < t_en:
            t_en = t
            vurus = i
    return vurus, t_en


@wp.func
def _engel(bvh: wp.uint64, o: wp.vec3, d: wp.vec3,
           merkez: wp.array(dtype=wp.vec3), yaricap: wp.array(dtype=float),
           disla: int, t_ust: float) -> int:
    """`t_ust`'ten yakın herhangi bir küre var mı (gölge ve örtme ışını)."""
    q = wp.bvh_query_ray(bvh, o, d, -1)
    i = int(0)
    sonuc = int(0)
    while wp.bvh_query_next(q, i, t_ust):
        if i != disla:
            t = _kure_kesis(o, d, merkez[i], yaricap[i])
            if t > 0.0 and t < t_ust:
                sonuc = 1
                break
    return sonuc


@wp.kernel
def _kure_k(bvh: wp.uint64,
            merkez: wp.array(dtype=wp.vec3), yaricap: wp.array(dtype=float),
            renk: wp.array(dtype=wp.vec3),
            W: int, H: int,
            ko: wp.vec3, kf: wp.vec3, kr: wp.vec3, ku: wp.vec3,
            tan_y: float, en_boy: float,
            gunes: wp.vec3, ls_agirlik: float, dolgu: float,
            golge: int, spp: int, tohum: int,
            ao_n: int, ao_mesafe: float, ao_guc: float,
            cikti: wp.array(dtype=wp.vec3), derinlik: wp.array(dtype=float),
            kimlik: wp.array(dtype=int)):
    tid = wp.tid()
    px = tid % W
    py = tid // W
    rng = wp.rand_init(tohum, tid)
    top = wp.vec3(0.0, 0.0, 0.0)
    d_en = float(1.0e30)
    k_en = int(-1)
    for _s in range(spp):
        jx = float(0.5)
        jy = float(0.5)
        if spp > 1:
            jx = wp.randf(rng)
            jy = wp.randf(rng)
        u = (2.0 * (float(px) + jx) / float(W) - 1.0) * tan_y * en_boy
        v = (1.0 - 2.0 * (float(py) + jy) / float(H)) * tan_y
        d = wp.normalize(kf + u * kr + v * ku)
        vurus, t = _en_yakin(bvh, ko, d, merkez, yaricap, 1.0e30)
        if vurus >= 0:
            p = ko + t * d
            n = wp.normalize(p - merkez[vurus])
            mu0 = wp.dot(n, gunes)
            mu = wp.max(-wp.dot(n, d), 1.0e-3)
            isik = float(0.0)
            if mu0 > 0.0:
                gor = float(1.0)
                if golge != 0:
                    o2 = p + n * (1.0e-3 * yaricap[vurus] + 1.0e-4)
                    if _engel(bvh, o2, gunes, merkez, yaricap, vurus, 1.0e30) != 0:
                        gor = 0.0
                ls = 2.0 * mu0 / (mu0 + mu)
                isik = gor * ((1.0 - ls_agirlik) * mu0 + ls_agirlik * ls)
            ao = float(1.0)
            if ao_n > 0:
                # kosinus agirlikli yarikure ornekleri: komsu kureler
                # birbirini ne kadar ORTUYOR (derinlik ipucu, isik degil)
                a = wp.vec3(1.0, 0.0, 0.0)
                if wp.abs(n[0]) > 0.9:
                    a = wp.vec3(0.0, 1.0, 0.0)
                tt = wp.normalize(wp.cross(a, n))
                bb = wp.cross(n, tt)
                o3 = p + n * (1.0e-3 * yaricap[vurus] + 1.0e-4)
                vur = int(0)
                for _k in range(ao_n):
                    r1 = wp.randf(rng)
                    r2 = wp.randf(rng)
                    fi = 6.2831853 * r1
                    rr = wp.sqrt(r2)
                    dd = tt * (wp.cos(fi) * rr) + bb * (wp.sin(fi) * rr) + n * wp.sqrt(1.0 - r2)
                    vur += _engel(bvh, o3, dd, merkez, yaricap, vurus,
                                  ao_mesafe * yaricap[vurus])
                ao = 1.0 - float(vur) / float(ao_n)
            top = top + renk[vurus] * ((isik + dolgu) * (1.0 - ao_guc + ao_guc * ao))
            z = t * wp.dot(d, kf)
            if z < d_en:
                d_en = z
                k_en = vurus
    cikti[tid] = top / float(spp)
    derinlik[tid] = d_en
    kimlik[tid] = k_en


@wp.func
def _wendland_c2(q: float) -> float:
    # 3B Wendland C2, destek 2h: W = 21/(16 pi) (1 - q/2)^4 (2q + 1) / h^3
    if q >= 2.0:
        return 0.0
    a = 1.0 - 0.5 * q
    return 0.41778174 * a * a * a * a * (2.0 * q + 1.0)


@wp.kernel
def _dilim_k(bvh: wp.uint64,
             x: wp.array(dtype=wp.vec3), h: wp.array(dtype=float),
             hacim: wp.array(dtype=float),
             f1: wp.array(dtype=float), f2: wp.array(dtype=float),
             f3: wp.array(dtype=float),
             W: int, H: int, koken: wp.vec3, e1: wp.vec3, e2: wp.vec3,
             olcek: float,
             toplam_w: wp.array(dtype=float),
             c1: wp.array(dtype=float), c2: wp.array(dtype=float),
             c3: wp.array(dtype=float)):
    tid = wp.tid()
    px = tid % W
    py = tid // W
    u = (float(px) + 0.5 - 0.5 * float(W)) * olcek
    v = (0.5 * float(H) - float(py) - 0.5) * olcek
    p = koken + u * e1 + v * e2
    q = wp.bvh_query_aabb(bvh, p, p, -1)
    j = int(0)
    sw = float(0.0)
    s1 = float(0.0)
    s2 = float(0.0)
    s3 = float(0.0)
    while wp.bvh_query_next(q, j, 1.0e30):
        hj = h[j]
        r = wp.length(p - x[j])
        w = _wendland_c2(r / hj) / (hj * hj * hj) * hacim[j]
        sw += w
        s1 += w * f1[j]
        s2 += w * f2[j]
        s3 += w * f3[j]
    toplam_w[tid] = sw
    if sw > 0.0:
        c1[tid] = s1 / sw
        c2[tid] = s2 / sw
        c3[tid] = s3 / sw
    else:
        c1[tid] = 0.0
        c2[tid] = 0.0
        c3[tid] = 0.0


@wp.kernel
def _toz_k(x: wp.array(dtype=wp.vec3), kesit: wp.array(dtype=float),
           boy: wp.array(dtype=float),
           W: int, H: int,
           ko: wp.vec3, kf: wp.vec3, kr: wp.vec3, ku: wp.vec3,
           tan_y: float, en_boy: float, piksel_aci: float,
           derinlik: wp.array(dtype=float),
           tau: wp.array(dtype=float)):
    """Her parçacığın kesit alanını, kendi boyuna (`boy`, metre) karşılık
    gelen Gauss ayak iziyle piksellere dağıtır: `τ += σ w / A_piksel`."""
    i = wp.tid()
    q = x[i] - ko
    z = wp.dot(q, kf)
    if z <= 1.0e-3:
        return
    xn = wp.dot(q, kr) / (z * tan_y * en_boy)
    yn = wp.dot(q, ku) / (z * tan_y)
    fx = (xn + 1.0) * 0.5 * float(W) - 0.5
    fy = (1.0 - yn) * 0.5 * float(H) - 0.5
    pa = z * piksel_aci                      # bir pikselin o derinlikte metre karsiligi
    sg = wp.max(0.6, boy[i] / pa)            # ayak izi sigma [px]
    sg = wp.min(sg, 12.0)
    R = int(wp.ceil(2.5 * sg))
    if fx < -float(R) or fy < -float(R) or fx > float(W + R) or fy > float(H + R):
        return
    tau0 = kesit[i] / (pa * pa)              # kesit / piksel alani
    cx = int(wp.floor(fx + 0.5))
    cy = int(wp.floor(fy + 0.5))
    iki_s2 = 2.0 * sg * sg
    wt = float(0.0)
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            ddx = float(cx + dx) - fx
            ddy = float(cy + dy) - fy
            wt += wp.exp(-(ddx * ddx + ddy * ddy) / iki_s2)
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            gx = cx + dx
            gy = cy + dy
            if gx >= 0 and gy >= 0 and gx < W and gy < H:
                k = gy * W + gx
                if z < derinlik[k]:
                    ddx = float(gx) - fx
                    ddy = float(gy) - fy
                    w = wp.exp(-(ddx * ddx + ddy * ddy) / iki_s2) / wt
                    wp.atomic_add(tau, k, tau0 * w)


# -------------------------------------------------------- konak yardimi --
def kure_yaricaplari(m, rho_bas) -> np.ndarray:
    """Eşdeğer hacimli küre yarıçapı `r = (3 m / (4 π ρ))^(1/3)`."""
    m = np.asarray(m, np.float64)
    rho = np.asarray(rho_bas, np.float64)
    if np.any(rho <= 0):
        raise ValueError("rho_bas pozitif olmali")
    return np.cbrt(3.0 * m / (4.0 * np.pi * rho)).astype(np.float32)


def srgb_dogrusal(c) -> np.ndarray:
    c = np.clip(np.asarray(c, np.float32), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def ton_esle(lin, pozlama: float = 1.0) -> np.ndarray:
    """Doğrusal ışıktan 8 bit sRGB (yumuşak omuzlu Reinhard benzeri)."""
    x = np.asarray(lin, np.float32) * float(pozlama)
    x = x / (1.0 + 0.15 * x)          # yumusak omuz: parlak noktalar patlamasin
    x = np.clip(x, 0.0, 1.0)
    s = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)
    return np.clip(s * 255.0 + 0.5, 0, 255).astype(np.uint8)


def renk_haritasi(deger, cmap: str, vmin: float, vmax: float, *,
                  log: bool = False) -> np.ndarray:
    """Değerleri matplotlib renk haritasıyla sRGB'ye (n, 3) çevirir."""
    import matplotlib

    d = np.asarray(deger, np.float64)
    if log:
        d = np.log10(np.maximum(d, 1e-300))
        vmin, vmax = math.log10(vmin), math.log10(vmax)
    s = np.clip((d - vmin) / (vmax - vmin), 0.0, 1.0)
    return np.asarray(matplotlib.colormaps[cmap](s)[..., :3], np.float32)


# ---------------------------------------------------------- goruntuleyici --
class Goruntuleyici:
    """Warp çekirdeklerini tutan GPU görüntüleyici (`W x H` piksel)."""

    def __init__(self, W: int, H: int, device: str = "cuda:0") -> None:
        wp.init()
        self.W, self.H = int(W), int(H)
        self.dev = device
        n = self.W * self.H
        self._cikti = wp.zeros(n, dtype=wp.vec3, device=device)
        self._derin = wp.zeros(n, dtype=float, device=device)
        self._kimlik = wp.zeros(n, dtype=int, device=device)
        self._sw = wp.zeros(n, dtype=float, device=device)
        self._c1 = wp.zeros(n, dtype=float, device=device)
        self._c2 = wp.zeros(n, dtype=float, device=device)
        self._c3 = wp.zeros(n, dtype=float, device=device)
        self._tau = wp.zeros(n, dtype=float, device=device)

    def _kam(self, kam: Kamera):
        o, f, r, u = kam.taban()
        tan_y = math.tan(math.radians(kam.fov) / 2.0)
        return (wp.vec3(*o), wp.vec3(*f), wp.vec3(*r), wp.vec3(*u),
                float(tan_y), float(self.W) / float(self.H))

    def kure(self, merkez, yaricap, renk_lin, kam: Kamera, *, gunes,
             ls_agirlik: float = 0.6, dolgu: float = 0.02, golge: bool = True,
             spp: int = 4, tohum: int = 1, ao_n: int = 0,
             ao_mesafe: float = 3.0, ao_guc: float = 0.5):
        """3B ışın izleme. Döner: doğrusal RGB `(H, W, 3)`, z-derinlik
        `(H, W)` (boşlukta `1e30`), piksel başına parçacık kimliği (`-1`)."""
        merkez = np.ascontiguousarray(merkez, np.float32)
        yaricap = np.ascontiguousarray(yaricap, np.float32)
        renk_lin = np.ascontiguousarray(renk_lin, np.float32)
        n = len(merkez)
        if n == 0:
            bos = np.zeros((self.H, self.W, 3), np.float32)
            return bos, np.full((self.H, self.W), 1e30, np.float32), \
                np.full((self.H, self.W), -1, np.int32)
        c = wp.array(merkez, dtype=wp.vec3, device=self.dev)
        r = wp.array(yaricap, dtype=float, device=self.dev)
        k = wp.array(renk_lin, dtype=wp.vec3, device=self.dev)
        lo = wp.array(merkez - yaricap[:, None], dtype=wp.vec3, device=self.dev)
        hi = wp.array(merkez + yaricap[:, None], dtype=wp.vec3, device=self.dev)
        bvh = wp.Bvh(lo, hi)
        g = np.asarray(gunes, np.float64)
        g = g / np.linalg.norm(g)
        ko, kf, kr, ku, tan_y, en_boy = self._kam(kam)
        wp.launch(_kure_k, dim=self.W * self.H, device=self.dev, inputs=[
            bvh.id, c, r, k, self.W, self.H, ko, kf, kr, ku, tan_y, en_boy,
            wp.vec3(*g), float(ls_agirlik), float(dolgu), int(bool(golge)),
            int(spp), int(tohum), int(ao_n), float(ao_mesafe), float(ao_guc),
            self._cikti, self._derin, self._kimlik])
        rgb = self._cikti.numpy().reshape(self.H, self.W, 3)
        dz = self._derin.numpy().reshape(self.H, self.W)
        kid = self._kimlik.numpy().reshape(self.H, self.W)
        return rgb, dz, kid

    def dilim(self, x, h, hacim, f1, f2, f3, *, koken, e1, e2, olcek: float):
        """Düzlemde SPH ara değerlemesi. Döner `(toplam_w, f1, f2, f3)`, her
        biri `(H, W)`. `toplam_w ~ 1` madde içi, `~ 0` boşluk."""
        x = np.ascontiguousarray(x, np.float32)
        h = np.ascontiguousarray(h, np.float32)
        destek = 2.0 * h
        xa = wp.array(x, dtype=wp.vec3, device=self.dev)
        lo = wp.array(x - destek[:, None], dtype=wp.vec3, device=self.dev)
        hi = wp.array(x + destek[:, None], dtype=wp.vec3, device=self.dev)
        bvh = wp.Bvh(lo, hi)
        wp.launch(_dilim_k, dim=self.W * self.H, device=self.dev, inputs=[
            bvh.id, xa, wp.array(h, dtype=float, device=self.dev),
            wp.array(np.asarray(hacim, np.float32), dtype=float, device=self.dev),
            wp.array(np.asarray(f1, np.float32), dtype=float, device=self.dev),
            wp.array(np.asarray(f2, np.float32), dtype=float, device=self.dev),
            wp.array(np.asarray(f3, np.float32), dtype=float, device=self.dev),
            self.W, self.H, wp.vec3(*np.asarray(koken, np.float64)),
            wp.vec3(*np.asarray(e1, np.float64)), wp.vec3(*np.asarray(e2, np.float64)),
            float(olcek), self._sw, self._c1, self._c2, self._c3])
        sh = (self.H, self.W)
        return (self._sw.numpy().reshape(sh), self._c1.numpy().reshape(sh),
                self._c2.numpy().reshape(sh), self._c3.numpy().reshape(sh))

    def toz(self, x, kesit, boy, kam: Kamera, derinlik):
        """Ejekta optik derinliği `τ` `(H, W)`; `derinlik` gövdenin z-tamponu,
        `boy` her parçacığın ayak izi sigması [m]."""
        x = np.ascontiguousarray(x, np.float32)
        if len(x) == 0:
            return np.zeros((self.H, self.W), np.float32)
        self._tau.zero_()
        ko, kf, kr, ku, tan_y, en_boy = self._kam(kam)
        piksel_aci = 2.0 * tan_y / self.H
        dz = wp.array(np.ascontiguousarray(derinlik, np.float32).ravel(),
                      dtype=float, device=self.dev)
        wp.launch(_toz_k, dim=len(x), device=self.dev, inputs=[
            wp.array(x, dtype=wp.vec3, device=self.dev),
            wp.array(np.asarray(kesit, np.float32), dtype=float, device=self.dev),
            wp.array(np.asarray(boy, np.float32), dtype=float, device=self.dev),
            self.W, self.H, ko, kf, kr, ku, tan_y, en_boy, float(piksel_aci),
            dz, self._tau])
        return self._tau.numpy().reshape(self.H, self.W)
