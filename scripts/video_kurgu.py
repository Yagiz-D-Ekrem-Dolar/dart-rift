"""DART-RIFT çarpma videosu — sahne kurgusu, yazılar ve kodlama.

Görüntülerin **tamamı** benzetim parçacıklarından `video_render.Goruntuleyici`
ile (NVIDIA Warp, GPU) üretilir. Bu betik:

1. ara an karelerini (`dartrift.video_anlik`) okur,
2. sahneleri (kamera yolu, görüntü kipi, zaman aralığı) dizer,
3. Türkçe yazıları, zaman sayacını, ölçek ve renk çubuklarını ekler,
4. kareleri ham RGB olarak ffmpeg'e (libx264) borular.

Ekrandaki sayılar (β, kaçan kütle, en yüksek basınç, hız) her kare için
**benzetimin kendi verisinden**, depodaki aynı fonksiyonlarla hesaplanır:
`β` = `momentum_defteri` (koşunun `impuls_egrisi`'yle aynı), kaçan kütle =
`momentum_transfer` ölçütü (`r > 2R`, `v_r > v_kaçış`; gözlenebilir
`ejekta_kutle_kesri` × 4,2980e9 kg, rapor Tablo 6 ile aynı). Elle yazılmış
sayılar yalnız **gözlemler** (kaynaklı) ve sahne girdileridir.

Kullanım::

    python scripts/video_kurgu.py ciz --anlik DIZIN --sahne S0,S1 --cikti a.mp4
    python scripts/video_kurgu.py ciz ... --onizleme 10 --olcek 0.5   # PNG
    python scripts/video_kurgu.py birlestir --cikti son.mp4 a.mp4 b.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

_BURASI = Path(__file__).resolve().parent
sys.path.insert(0, str(_BURASI))
sys.path.insert(0, str(_BURASI.parent / "src"))

from video_render import (  # noqa: E402
    Goruntuleyici,
    Kamera,
    kure_yaricaplari,
    renk_haritasi,
    srgb_dogrusal,
    ton_esle,
)

from dartrift.observables.beta_gelenegi import gelenek_carpani  # noqa: E402
from dartrift.observables.momentum_defteri import momentum_defteri  # noqa: E402
from dartrift.observables.momentum_transfer import escape_speed  # noqa: E402
from dartrift.video_anlik import BLOK, MERMI, kare_oku, statik_oku  # noqa: E402

# ------------------------------------------------------------ sabitler --
FPS = 30
#: rapor Tablo 1 — kaçan kütle kesri bununla çarpılır (Tablo 6 notu)
M_REF = 4.2980e9
YARI_EKSEN = (88.5, 87.0, 58.0)
MERMI_KUTLE, MERMI_HIZ, MERMI_ACI = 579.4, 6144.9, 17.0
EHAT = np.array([0.0, math.sin(math.radians(MERMI_ACI)),
                 -math.cos(math.radians(MERMI_ACI))])
P_IMP = MERMI_KUTLE * MERMI_HIZ
#: hedef yarıçapı (arşiv durum npz'si `R`; sahne tohumu 20260906 sabit).
#: `--durum` verilirse oradan okunur ve bununla karşılaştırılır.
R_SAHNE = 76.38060309123854
T_GECIS = 1.0
#: şok sahnesinin sonu = kazı sahnesinin başı. Gerçek CD karelerinde basınç
#: > 1 kPa bölgesi 0,03 s'de cismin en uzak noktasına (117,5 m) varıyor,
#: 0,1 s'de hedefin %95'inde basınç sıfır (TRUBA, 1734623_0) — sahne boş kalmasın.
T_SOK_SON = 0.04
#: gözlemler (kaynaklı; benzetimden DEĞİL)
BETA_GOZ = "3,61 (+0,19 / −0,25)"            # Cheng vd. 2023, Nature 616
#: rapor Denklem 2 (ρ = 2.374,6 kg/m³): β_göz = 3,5418 (+0,188 / −0,247)
B_GOZ_RHO = "2,54 (+0,19 / −0,25)"
M_BULUT = "(1,6 ± 0,3) × 10⁷ kg"             # Lolachi vd. 2025, PSJ
#: rapor Tablo 6 (yönü düzeltilmiş β − 1); burada HESAPLANMAZ, alıntıdır.
RAPOR_TABLO6 = {"kayit00": "3,2056", "kayit77": "3,2065"}
#: arşiv β'ları (HAVUZ durum npz'leri) — PROTOKOL-VIDEO §4.3 karşılaştırması
BETA_ARSIV = {"kayit00": 3.8235622308470494, "kayit77": 3.988388065728788}


def arsiv_uyumu(kosu) -> tuple[bool, float]:
    """§4.3: `|β_video − β_arşiv| / β_arşiv ≤ 0,01` mi (ve bağıl fark)."""
    if not kosu.y or not _sonlu(kosu.y[0]) or kosu.ad not in BETA_ARSIV:
        return False, float("nan")
    fark = abs(kosu.y[0] - BETA_ARSIV[kosu.ad]) / BETA_ARSIV[kosu.ad]
    return fark <= 0.01, fark

#: PROTOKOL-VIDEO §4.1: kare eksikse her karede yazılır (sessiz geçmez)
EKSIK_ETIKETI = ""

RENK_MATRIS = (0.56, 0.53, 0.49)
RENK_BLOK = (0.34, 0.42, 0.52)
RENK_MERMI = (1.00, 0.72, 0.22)
GUNES_DIS = (0.25, -0.90, 0.50)
GUNES_KESIT = (0.80, -0.35, 0.50)
POZLAMA = 2.4


# ------------------------------------------------------------ biçimler --
_UST = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def sayi(x: float, b: int = 2) -> str:
    """Türkçe sayı: ondalık virgül, binlik nokta (`15.623`, `3,82`)."""
    s = f"{x:,.{b}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def bilimsel(x: float, b: int = 2) -> str:
    if x == 0 or not math.isfinite(x):
        return sayi(x, b)
    e = int(math.floor(math.log10(abs(x))))
    m = x / 10.0 ** e
    if round(abs(m), b) >= 10.0:
        e += 1
        m /= 10.0
    return f"{sayi(m, b)} × 10{str(e).translate(_UST)}"


def zaman_yazi(t: float) -> str:
    a = abs(t)
    isaret = "−" if t < 0 else ""
    if a < 1e-4:
        return f"{isaret}{sayi(a * 1e6, 1)} µs"
    if a < 1e-3:
        return f"{isaret}{sayi(a * 1e6, 0)} µs"
    if a < 1.0:
        ms = a * 1e3
        return f"{isaret}{sayi(ms, 2 if ms < 10 else (1 if ms < 100 else 0))} ms"
    if a < 60.0:
        return f"{isaret}{sayi(a, 2 if a < 10 else 1)} s"
    dk, sn = divmod(int(round(a)), 60)
    return f"{isaret}{sayi(a, 0)} s  ({dk} dk {sn:02d} s)"


def yumusak(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


def loglerp(a: float, b: float, u: float) -> float:
    return a * (b / a) ** min(max(u, 0.0), 1.0)


def lerp(a, b, u):
    return (1.0 - u) * np.asarray(a, np.float64) + u * np.asarray(b, np.float64)


# --------------------------------------------------------------- veri --
class Kosu:
    """Bir video koşusunun ara an dizini (+ isteğe bağlı JSONL/durum)."""

    def __init__(self, dizin, *, jsonl=None, durum=None, ad: str = "") -> None:
        self.dizin = Path(dizin)
        self.ad = ad or self.dizin.name
        self.plan = json.loads((self.dizin / "plan.json").read_text(encoding="utf-8"))
        self.zaman = np.asarray(self.plan["zamanlar"], np.float64)
        self.bilgi = self.plan.get("bilgi", {}) or {}
        st = statik_oku(self.dizin)
        self.m = np.asarray(st["m"], np.float64)
        self.h = np.asarray(st["h"], np.float32)
        self.malzeme = np.asarray(st["malzeme"], np.int8)
        self.alpha0 = np.asarray(st["alpha0"], np.float64)
        self.n = len(self.m)
        self.mevcut = sorted(int(p.name[5:10]) for p in self.dizin.glob("kare_*.npz"))
        if not self.mevcut:
            raise SystemExit(f"{self.dizin}: hic kare yok")
        self._onbellek: OrderedDict = OrderedDict()
        k0 = self.kare(self.mevcut[0])
        # PROTOKOL-VIDEO §5: r = (3m / 4 pi rho0)^(1/3). rho0, ilk kareden
        # (t ~ 23 us) geri cozulur: rho0 = rho alpha / alpha0 -- ezilmemis
        # parcacikta (alpha = alpha0) ilk karenin yogunlugunun kendisi.
        self.rho0 = (np.asarray(k0["rho"], np.float64) * np.asarray(k0["alpha"], np.float64)
                     / self.alpha0)
        self.r = kure_yaricaplari(self.m, self.rho0)
        self.eksik = len(self.mevcut) < len(self.zaman)
        self.hedef = self.malzeme != MERMI
        self.M_h = float(self.m[self.hedef].sum())
        self.R = R_SAHNE
        self.durum = None
        if durum is not None and Path(durum).exists():
            z = np.load(durum, allow_pickle=False)
            self.R = float(z["R"])
            self.durum = {"R": self.R, "t": float(z["t"]),
                          "p_imp": float(z["p_imp"]), "ehat": z["ehat"].tolist()}
            if abs(float(z["p_imp"]) - P_IMP) > 1e-6 * P_IMP:
                raise SystemExit(f"p_imp uyusmuyor: {float(z['p_imp'])} / {P_IMP}")
        self.v_esc = escape_speed(self.M_h, self.R)
        self.y = None
        if jsonl is not None and Path(jsonl).exists():
            satirlar = [json.loads(s) for s in Path(jsonl).read_text(
                encoding="utf-8").splitlines() if s.strip()]
            tam = [s for s in satirlar if s.get("y") is not None]
            if tam:
                self.y = tam[-1]["y"]
        self.theta = self.bilgi.get("theta")
        # carpma noktasi: ilk karede mermi kutle merkezi
        mm = self.malzeme == MERMI
        self.carpma = (k0["x"][mm].astype(np.float64) * self.m[mm, None]).sum(0) / self.m[mm].sum()
        self._defter: dict = {}

    # -- kareler
    def indeks(self, t: float) -> int:
        return int(min(np.searchsorted(self.zaman, t * (1 - 1e-9)), len(self.zaman) - 1))

    def var_olan(self, i: int) -> int:
        """`i` ya da ondan önceki en yakın yazılmış kare."""
        j = int(np.searchsorted(self.mevcut, i, side="right")) - 1
        return self.mevcut[max(j, 0)]

    def kare(self, i: int) -> dict:
        i = self.var_olan(int(i))
        if i in self._onbellek:
            self._onbellek.move_to_end(i)
            return self._onbellek[i]
        k = kare_oku(self.dizin, i)
        k["_i"] = i
        self._onbellek[i] = k
        if len(self._onbellek) > 6:
            self._onbellek.popitem(last=False)
        return k

    def konum(self, k: dict) -> np.ndarray:
        """Gösterim konumu: donmuş parçacıklar `x + v (t − t_dond)` ile
        balistik ilerletilir (çözücü onları yerinde tutar)."""
        x = np.array(k["x"], np.float32, copy=True)
        td = np.asarray(k["t_dond"], np.float64)
        dond = (np.asarray(k["aktif"]) == 0) & np.isfinite(td)
        if dond.any():
            x[dond] += (np.asarray(k["v"], np.float32)[dond]
                        * (float(k["t"]) - td[dond]).astype(np.float32)[:, None])
        return x

    # -- defter (her kare icin benzetimin kendi verisinden)
    def defter(self, i: int) -> dict:
        i = self.var_olan(int(i))
        if i in self._defter:
            return self._defter[i]
        k = self.kare(i)
        x = np.asarray(k["x"], np.float64)
        v = np.asarray(k["v"], np.float64)
        d = momentum_defteri(x, v, self.m, mermi_kesri=(~self.hedef).astype(np.float64),
                             R=self.R, v_esc=self.v_esc, ehat=EHAT, p_imp=P_IMP,
                             yari_eksenler=YARI_EKSEN)
        rr = np.linalg.norm(x, axis=1)
        vr = np.einsum("ij,ij->i", v, x / np.maximum(rr, 1e-300)[:, None])
        kac = (rr > 2.0 * self.R) & (vr > self.v_esc)
        P = np.asarray(k["P"], np.float64)
        vm = np.linalg.norm(v, axis=1)
        sonuc = {"t": float(k["t"]), "beta": float(d["beta_hedef"]),
                 "M_kacan": float(self.m[kac].sum() / self.m.sum() * M_REF),
                 "P_maks_hedef": float(P[self.hedef].max()),
                 "v_maks_hedef": float(vm[self.hedef].max())}
        self._defter[i] = sonuc
        return sonuc

    def yon_duzeltmeli_b(self, i: int):
        """`(β − 1)/cos²θ` (ADR-0060, `beta_gelenegi`): θ, kaçan **hedef**
        maddesinin net momentumu (defter ölçütü) ile DART doğrultusu
        arasındaki açı; bu koşunun kendi karesinden."""
        k = self.kare(i)
        d = momentum_defteri(np.asarray(k["x"], np.float64), np.asarray(k["v"], np.float64),
                             self.m, mermi_kesri=(~self.hedef).astype(np.float64), R=self.R,
                             v_esc=self.v_esc, ehat=EHAT, p_imp=P_IMP, yari_eksenler=YARI_EKSEN)
        P = np.asarray(d["P_ejekta_vektor"], np.float64)
        if not np.linalg.norm(P) > 0:
            return float("nan"), float("nan")
        E = P / np.linalg.norm(P)
        theta = math.degrees(math.acos(min(1.0, abs(float(E @ EHAT)))))
        return (d["beta_hedef"] - 1.0) * gelenek_carpani(E, EHAT), theta

    def defter_dizisi(self, i_son: int) -> list:
        return [self.defter(j) for j in self.mevcut if j <= i_son]


# ----------------------------------------------------------- yazı katmanı --
_FONTLAR: dict = {}


def font(boy: int, kalin: bool = False):
    import matplotlib
    anahtar = (int(boy), bool(kalin))
    if anahtar not in _FONTLAR:
        ad = "DejaVuSans-Bold.ttf" if kalin else "DejaVuSans.ttf"
        _FONTLAR[anahtar] = ImageFont.truetype(
            str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / ad), int(boy))
    return _FONTLAR[anahtar]


def _parcala(metin: str):
    """`_{alt}` ve `^{üst}` imleri → [(parça, kip)] (0 düz, −1 alt, +1 üst)."""
    out, buf, i = [], "", 0
    while i < len(metin):
        if metin[i] in "_^" and metin[i + 1:i + 2] == "{":
            j = metin.index("}", i)
            if buf:
                out.append((buf, 0))
                buf = ""
            out.append((metin[i + 2:j], -1 if metin[i] == "_" else 1))
            i = j + 1
        else:
            buf += metin[i]
            i += 1
    if buf:
        out.append((buf, 0))
    return out


class Katman:
    """Karenin üstüne bindirilen saydam yazı/çizim katmanı (RGBA)."""

    def __init__(self, W: int, H: int) -> None:
        self.W, self.H = W, H
        self.s = H / 1080.0                       # yazi olcegi
        self.img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def px(self, v: float) -> int:
        return int(round(v * self.s))

    def genislik(self, metin: str, boy: int, kalin=False) -> float:
        w = 0.0
        for p, kip in _parcala(metin):
            w += self.d.textlength(p, font=font(boy if kip == 0 else int(boy * 0.62), kalin))
        return w

    def yaz(self, xy, metin: str, boy: int, renk=(255, 255, 255), *, kalin=False,
            alfa: float = 1.0, golge=True, hiza="sol"):
        boy = self.px(boy)
        x, y = xy
        if hiza != "sol":
            w = self.genislik(metin, boy, kalin)
            x = x - (w if hiza == "sag" else w / 2.0)
        a = int(255 * alfa)
        for p, kip in _parcala(metin):
            f = font(boy if kip == 0 else int(boy * 0.62), kalin)
            dy = 0 if kip == 0 else (int(boy * 0.48) if kip < 0 else -int(boy * 0.08))
            if golge:
                self.d.text((x + max(1, boy // 18), y + dy + max(1, boy // 18)), p,
                            font=f, fill=(0, 0, 0, int(a * 0.75)))
            self.d.text((x, y + dy), p, font=f, fill=(*renk[:3], a))
            x += self.d.textlength(p, font=f)
        return x

    def kutu(self, xyxy, alfa: float = 0.55, yaricap: int = 14):
        self.d.rounded_rectangle(xyxy, radius=self.px(yaricap),
                                 fill=(8, 10, 14, int(255 * alfa)))

    def altyazi(self, satirlar, alfa: float = 1.0, boy: int = 34):
        if not satirlar or alfa <= 0.01:
            return
        bp = self.px(boy)
        aralik = int(bp * 1.42)
        w = max(self.genislik(s, bp) for s in satirlar)
        y0 = self.H - self.px(150) - aralik * len(satirlar)
        x0 = (self.W - w) / 2.0
        self.kutu((x0 - self.px(26), y0 - self.px(16), x0 + w + self.px(26),
                   y0 + aralik * len(satirlar) + self.px(6)), alfa=0.58 * alfa)
        for k, s in enumerate(satirlar):
            self.yaz((self.W / 2.0, y0 + k * aralik), s, boy, hiza="orta", alfa=alfa)

    def bolum(self, no: str, ad: str, alfa: float = 1.0):
        x, y = self.px(48), self.px(40)
        self.yaz((x, y), no, 30, (255, 196, 90), kalin=True, alfa=alfa)
        self.yaz((x, y + self.px(40)), ad, 44, kalin=True, alfa=alfa)

    def zaman(self, t: float, ek: str = ""):
        x, y = self.W - self.px(48), self.px(36)
        self.yaz((x, y), "t = " + zaman_yazi(t), 50, kalin=True, hiza="sag")
        if ek:
            self.yaz((x, y + self.px(66)), ek, 22, (200, 205, 215), hiza="sag")

    def imza(self, metin: str):
        self.yaz((self.px(48), self.H - self.px(44)), metin, 19, (170, 176, 188))
        if EKSIK_ETIKETI:
            self.yaz((self.W - self.px(48), self.H - self.px(44)), EKSIK_ETIKETI, 22,
                     (255, 120, 100), kalin=True, hiza="sag")

    def olcek(self, m_px: float, *, xy=None, renk=(235, 235, 235)):
        """Ölçek çubuğu (`m_px`: piksel başına metre)."""
        hedef = 0.16 * self.W * m_px
        us = 10.0 ** math.floor(math.log10(hedef))
        uzun = max(c * us for c in (1, 2, 5) if c * us <= hedef)
        L = uzun / m_px
        x0, y0 = xy if xy else (self.px(48), self.H - self.px(96))
        self.d.rectangle((x0, y0, x0 + L, y0 + self.px(6)), fill=(*renk, 235))
        for xx in (x0, x0 + L):
            self.d.rectangle((xx - 1, y0 - self.px(6), xx + 1, y0 + self.px(12)),
                             fill=(*renk, 235))
        if uzun >= 1000:
            yazi = f"{sayi(uzun / 1000, 0 if uzun % 1000 == 0 else 1)} km"
        elif uzun >= 1:
            yazi = f"{sayi(uzun, 0)} m"
        else:
            yazi = f"{sayi(uzun * 100, 0)} cm"
        self.yaz((x0 + L + self.px(14), y0 - self.px(14)), yazi, 24)

    def renk_cubugu(self, cmap: str, vmin: float, vmax: float, etiket: str, *,
                    log=True, tikler=None, xy=None, alfa: float = 1.0):
        import matplotlib
        h, w = self.px(360), self.px(26)
        x0, y0 = xy if xy else (self.W - self.px(150), self.H / 2.0 - h / 2.0 - self.px(30))
        s = np.linspace(1.0, 0.0, h)[:, None] * np.ones((1, w))
        cm = matplotlib.colormaps[cmap] if isinstance(cmap, str) else cmap
        rgba = (cm(s) * 255).astype(np.uint8)
        rgba[..., 3] = int(255 * alfa)
        self.img.alpha_composite(Image.fromarray(rgba, "RGBA"), (int(x0), int(y0)))
        self.d.rectangle((x0 - 1, y0 - 1, x0 + w, y0 + h), outline=(220, 220, 220, int(200 * alfa)))
        if tikler is None:
            tikler = np.arange(math.ceil(vmin), math.floor(vmax) + 1) if log else \
                np.linspace(vmin, vmax, 5)
        for tk in tikler:
            yy = y0 + h * (1.0 - (tk - vmin) / (vmax - vmin))
            self.d.line((x0 + w, yy, x0 + w + self.px(8), yy),
                        fill=(230, 230, 230, int(230 * alfa)), width=2)
            yazi = ("10^{" + str(int(tk)) + "}") if log else sayi(tk, 1)
            self.yaz((x0 + w + self.px(14), yy - self.px(13)), yazi, 22, alfa=alfa)
        self.yaz((x0 + w / 2.0, y0 - self.px(46)), etiket, 22, hiza="orta", alfa=alfa)

    def lejant(self, ogeler, xy=None, alfa: float = 1.0):
        x0, y0 = xy if xy else (self.W - self.px(330), self.H - self.px(250))
        w = max(self.genislik(y, self.px(22)) for _, y in ogeler) + self.px(50)
        self.kutu((x0 - self.px(14), y0 - self.px(10), x0 + w + self.px(8),
                   y0 + self.px(36) * len(ogeler) + self.px(2)), alfa=0.5 * alfa, yaricap=10)
        for k, (renk, yazi) in enumerate(ogeler):
            yy = y0 + k * self.px(36)
            r8 = tuple(int(255 * c) for c in renk)
            self.d.ellipse((x0, yy + self.px(4), x0 + self.px(20), yy + self.px(24)),
                           fill=(*r8, int(255 * alfa)))
            self.yaz((x0 + self.px(32), yy), yazi, 22, alfa=alfa)

    def zaman_cizelgesi(self, t: float, alfa: float = 1.0):
        """Logaritmik zaman cetveli (10 µs – 600 s) ve şimdiki an."""
        x0, x1 = self.W * 0.30, self.W * 0.70
        y = self.H - self.px(104)
        a, b = math.log10(1e-5), math.log10(600.0)

        def X(tt):
            return x0 + (x1 - x0) * (math.log10(max(tt, 1e-5)) - a) / (b - a)
        self.d.line((x0, y, x1, y), fill=(200, 200, 210, int(160 * alfa)), width=2)
        for tt, et in ((1e-5, "10 µs"), (1e-3, "1 ms"), (1e-1, "0,1 s"), (1.0, "1 s"),
                       (10.0, "10 s"), (600.0, "600 s")):
            xx = X(tt)
            self.d.line((xx, y - self.px(6), xx, y + self.px(6)),
                        fill=(220, 220, 230, int(200 * alfa)), width=2)
            self.yaz((xx, y + self.px(12)), et, 17, (190, 195, 205), hiza="orta", alfa=alfa)
        if t > 0:
            xx = X(min(t, 600.0))
            self.d.line((x0, y, xx, y), fill=(255, 190, 80, int(255 * alfa)), width=4)
            self.d.ellipse((xx - self.px(7), y - self.px(7), xx + self.px(7), y + self.px(7)),
                           fill=(255, 210, 120, int(255 * alfa)))

    def yapistir(self, rgba: np.ndarray, xy):
        self.img.alpha_composite(Image.fromarray(rgba, "RGBA"), (int(xy[0]), int(xy[1])))

    def uygula(self, rgb: np.ndarray) -> np.ndarray:
        # alt bant: yazilar parlak kurelerin ustunde de okunsun (yalniz okunurluk)
        hb = self.px(150)
        k = np.linspace(0.0, 1.0, hb)[:, None, None] ** 1.5
        rgb = rgb.copy()
        rgb[-hb:] = (rgb[-hb:] * (1.0 - 0.62 * k)).astype(np.uint8)
        taban = Image.fromarray(rgb, "RGB").convert("RGBA")
        taban.alpha_composite(self.img)
        return np.asarray(taban.convert("RGB"))


def gecis(u_yerel: float, bas: float, bit: float, sure: float = 0.35) -> float:
    """[bas, bit] saniye aralığında görünen yazının saydamlığı."""
    if u_yerel < bas or u_yerel > bit:
        return 0.0
    return min(1.0, (u_yerel - bas) / sure, (bit - u_yerel) / sure)


def altyazi_sec(t_yerel: float, plan):
    """plan: [(bas, bit, [satir, ...]), ...] → (satırlar, saydamlık)."""
    for bas, bit, satirlar in plan:
        a = gecis(t_yerel, bas, bit)
        if a > 0:
            return satirlar, a
    return None, 0.0


def egri_grafigi(dizi, t_simdi: float, W: int, H: int, *, olcek: float) -> np.ndarray:
    """β(t) ve kaçan kütle M(t) — benzetimin kendi defterinden (RGBA)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = np.array([d["t"] for d in dizi])
    b = np.array([d["beta"] for d in dizi])
    M = np.array([d["M_kacan"] for d in dizi])
    dpi = 100
    fig = plt.figure(figsize=(W / dpi, H / dpi), dpi=dpi)
    fig.patch.set_alpha(0.0)
    ax = fig.add_axes((0.17, 0.24, 0.66, 0.62))
    ax.set_facecolor((0.03, 0.04, 0.06, 0.55))
    fs = 11 * olcek
    ax.plot(t, b, color="#ffc45a", lw=2.2 * olcek)
    ax.set_xscale("log")
    ax.set_xlim(1e-3, 600)
    ax.set_ylim(0.9, max(4.2, float(np.nanmax(b)) * 1.05 if len(b) else 4.2))
    ax.set_ylabel("β(t)", color="#ffc45a", fontsize=fs)
    ax.set_xlabel("t [s]", color="white", fontsize=fs)
    ax.tick_params(colors="white", labelsize=fs * 0.9)
    for sp in ax.spines.values():
        sp.set_color((1, 1, 1, 0.5))
    ax2 = ax.twinx()
    Mp = np.where(M > 0, M, np.nan)
    ax2.plot(t, Mp, color="#7fd4ff", lw=2.2 * olcek)
    ax2.set_yscale("log")
    ax2.set_ylim(1e5, 1e8)
    ax2.set_ylabel("kaçan kütle [kg]", color="#7fd4ff", fontsize=fs)
    ax2.tick_params(colors="white", labelsize=fs * 0.9)
    ax.axvline(t_simdi, color=(1, 1, 1, 0.6), lw=1.0 * olcek)
    fig.canvas.draw()
    rgba = np.asarray(fig.canvas.buffer_rgba()).copy()
    plt.close(fig)
    return rgba


# ------------------------------------------------------------ görüntü --
@dataclass
class Baglam:
    g: Goruntuleyici
    kosu: Kosu
    W: int
    H: int
    spp: int
    ao: int
    karsi: tuple | None = None          # (Kosu, Kosu) S8 icin
    g_yarim: Goruntuleyici | None = None


def kamera_genislik(hedef, yon, genislik: float, *, en_boy: float, fov: float = 30.0,
                    yukari=(0.0, 0.0, 1.0)) -> Kamera:
    """`hedef`e `yon`dan bakan, odak düzleminde `genislik` metre gören kamera."""
    yon = np.asarray(yon, np.float64)
    yon = yon / np.linalg.norm(yon)
    D = genislik / (2.0 * math.tan(math.radians(fov) / 2.0) * en_boy)
    return Kamera(konum=tuple(np.asarray(hedef, np.float64) + D * yon),
                  hedef=tuple(np.asarray(hedef, np.float64)), yukari=yukari, fov=fov)


def malzeme_renkleri(kosu: Kosu) -> np.ndarray:
    c = np.empty((kosu.n, 3), np.float32)
    c[:] = RENK_MATRIS
    c[kosu.malzeme == BLOK] = RENK_BLOK
    c[kosu.malzeme == MERMI] = RENK_MERMI
    return srgb_dogrusal(c)


def alan_renkleri(kosu: Kosu, deger, cmap, vmin, vmax, *, esik_u: float = 0.0) -> np.ndarray:
    """Alan renk haritası; eşiğin altı malzeme rengine karışır (bağlam)."""
    taban = malzeme_renkleri(kosu)
    alan = srgb_dogrusal(renk_haritasi(np.maximum(deger, vmin * 1e-3), cmap, vmin, vmax, log=True))
    s = np.clip((np.log10(np.maximum(deger, 1e-300)) - math.log10(vmin))
                / (math.log10(vmax) - math.log10(vmin)), 0.0, 1.0)
    k = np.clip((s - esik_u) / 0.12, 0.0, 1.0)[:, None].astype(np.float32)
    return (1.0 - k) * taban + k * alan


def kesit_maskesi(x: np.ndarray, *, buyut: float = 1.03) -> np.ndarray:
    """Görünür parçacıklar: elipsoidin içindeki `x > 0` yarı gösterilmez
    (iç görünsün), dışarıdaki ejekta hep gösterilir. Görselleştirme seçimi."""
    a, b, c = (buyut * e for e in YARI_EKSEN)
    q = (x[:, 0] / a) ** 2 + (x[:, 1] / b) ** 2 + (x[:, 2] / c) ** 2
    return ~((x[:, 0] > 0.0) & (q < 1.0))


def elipsoit_q(x: np.ndarray) -> np.ndarray:
    a, b, c = YARI_EKSEN
    return np.sqrt((x[:, 0] / a) ** 2 + (x[:, 1] / b) ** 2 + (x[:, 2] / c) ** 2)


def kure_ciz(b: Baglam, x, r, renk, kam: Kamera, *, gunes=GUNES_DIS, maske=None,
             pozlama=POZLAMA, dolgu=0.02, g=None):
    g = g or b.g
    if maske is not None:
        x, r, renk = x[maske], r[maske], renk[maske]
    rgb, dz, _ = g.kure(x, r, renk, kam, gunes=gunes, spp=b.spp, ao_n=b.ao,
                        ao_mesafe=2.5, ao_guc=0.65, dolgu=dolgu)
    return rgb * pozlama, dz


TOZ_RENGI = (0.93, 0.86, 0.74)
TOZ_KAZANC = 1.9


def toz_alfa(s):
    return np.asarray(s, np.float32) ** 0.8 * 0.92


def toz_renk_haritasi():
    """Renk çubuğu için toz eşlemesinin KENDİSİ (siyah zemin üstünde)."""
    from matplotlib.colors import ListedColormap
    s = np.linspace(0.0, 1.0, 256)
    toz = srgb_dogrusal(np.array(TOZ_RENGI, np.float32)) * TOZ_KAZANC
    rgb = ton_esle(toz[None, None, :] * toz_alfa(s)[None, :, None])[0] / 255.0
    return ListedColormap(rgb)


def toz_bindir(b: Baglam, rgb_lin, dz, x, m, boy, kam: Kamera, *, g=None,
               lo: float = 0.0, hi: float = 3.5):
    """Uzak ejekta: piksel başına **izdüşük kütle yoğunluğu** Σ [kg/m²]
    (benzetim kütlesi; tane boyu varsayımı yok), log ölçekte parlaklık."""
    g = g or b.g
    sig = g.toz(x, m, boy, kam, dz)
    s = np.clip((np.log10(np.maximum(sig, 1e-12)) - lo) / (hi - lo), 0.0, 1.0)
    a = toz_alfa(s)[..., None]
    toz = srgb_dogrusal(np.array(TOZ_RENGI, np.float32)) * TOZ_KAZANC
    return rgb_lin * (1.0 - a) + toz * a, sig


def dilim_goruntu(b: Baglam, k: dict, merkez, genislik: float, *, alan: str = "P",
                  W=None, H=None, g=None):
    """y–z düzleminde (x = merkez_x) SPH ara değerlemesi → sRGB görüntü."""
    import matplotlib
    g = g or b.g
    W = W or b.W
    H = H or b.H
    kosu = b.kosu
    x = np.asarray(k["x"], np.float32)
    V = (kosu.m / np.asarray(k["rho"], np.float64)).astype(np.float32)
    if alan == "P":
        f1 = np.log10(np.maximum(np.asarray(k["P"], np.float64), 1.0)).astype(np.float32)
        lo, hi, cmap = 3.0, 10.5, "inferno"
    else:
        vm = np.linalg.norm(np.asarray(k["v"], np.float64), axis=1)
        f1 = np.log10(np.maximum(vm, 1e-4)).astype(np.float32)
        lo, hi, cmap = -2.0, 3.5, "viridis"
    f2 = np.zeros(kosu.n, np.float32)
    f3 = ((kosu.malzeme == MERMI).astype(np.float32) - (kosu.malzeme == BLOK).astype(np.float32))
    sw, c1, _, c3 = g.dilim(x, kosu.h, V, f1, f2, f3, koken=merkez, e1=(0.0, 1.0, 0.0),
                            e2=(0.0, 0.0, 1.0), olcek=genislik / W)
    a = np.clip((sw - 0.2) / 0.5, 0.0, 1.0)[..., None]
    s = np.clip((c1 - lo) / (hi - lo), 0.0, 1.0)
    img = matplotlib.colormaps[cmap](s)[..., :3]
    taban = np.array([0.11, 0.11, 0.13])
    k_ = np.clip(s * 5.0, 0.0, 1.0)[..., None]
    img = (taban * (1 - k_) + img * k_) * a
    for maske, renk in ((c3 > 0.5, (0.25, 0.92, 1.0)), (c3 < -0.5, (0.92, 0.95, 1.0))):
        kenar = (maske ^ np.roll(maske, 1, 0)) | (maske ^ np.roll(maske, 1, 1))
        kenar |= np.roll(kenar, 1, 0) | np.roll(kenar, 1, 1)       # 2 px kalinlik
        kenar[:2, :] = kenar[:, :2] = False                         # np.roll sarmasi
        img[kenar] = img[kenar] * 0.15 + 0.85 * np.array(renk)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8), (lo, hi, cmap)


# ------------------------------------------------------------ sahneler --
def _theta_yazi(kosu: Kosu):
    th = kosu.theta
    if not th:
        return None
    return (sayi(th[0], 3), sayi(th[1], 0 if th[1] >= 100 else 1), sayi(100 * th[2], 1))


def _bilgi_satiri(kosu: Kosu) -> str:
    """Kısa iç yapı satırı. f, raporun tanımıyla blokların HEDEFLENEN hacim
    payıdır (gerçekleşen kütle payı farklıdır: CD koşusunda %5 hedefe %13,5)."""
    t = _theta_yazi(kosu)
    if t is None:
        return ""
    return f"α_{{b}} = {t[0]}  ·  Y_{{0}} = {t[1]} Pa  ·  f = %{t[2]}"


def _bilgi_uzun(kosu: Kosu) -> list:
    t = _theta_yazi(kosu)
    if t is None:
        return ["", ""]
    return [f"Bu koşu: blok gözenekliliği α_{{b}} = {t[0]} · matris dayanımı Y_{{0}} = {t[1]} Pa",
            f"hedef blok hacim payı f = %{t[2]} · mavi-gri küreler: bloklar"]


IMZA = ("Görüntü: SPH parçacıkları (konum, kütle, yoğunluk, basınç, hız) — NVIDIA Warp ile "
        "GPU ışın izleme · TRUBA")


def s0_baslik(b: Baglam):
    n = 5 * FPS
    kosu = b.kosu
    k = kosu.kare(kosu.mevcut[0])
    x = kosu.konum(k)
    renk = malzeme_renkleri(kosu)
    gorunur = kosu.malzeme != MERMI
    for f in range(n):
        u = f / (n - 1)
        az = math.radians(-70 + 25 * u)
        yon = (math.cos(az), math.sin(az), 0.42)
        kam = kamera_genislik((0, 0, 0), yon, 420.0, en_boy=b.W / b.H, fov=28)
        rgb, _ = kure_ciz(b, x, kosu.r, renk, kam, maske=gorunur)
        rgb = rgb * (0.35 + 0.65 * yumusak(u * 2.0))
        kat = Katman(b.W, b.H)
        a = gecis(f / FPS, 0.6, 4.7, 0.6)
        kat.kutu((b.W * 0.19, b.H * 0.36 - kat.px(24), b.W * 0.81, b.H * 0.36 + kat.px(226)),
                 alfa=0.45 * a, yaricap=20)
        kat.yaz((b.W / 2, b.H * 0.36), "DART → Dimorphos", 84, kalin=True, hiza="orta", alfa=a)
        kat.yaz((b.W / 2, b.H * 0.36 + kat.px(110)), "Çarpmanın ilk 600 saniyesi", 46,
                hiza="orta", alfa=a)
        kat.yaz((b.W / 2, b.H * 0.36 + kat.px(180)),
                "GPU SPH benzetimi · her görüntü benzetim parçacıklarından ışın izlenerek üretildi",
                26, (205, 210, 220), hiza="orta", alfa=a)
        kat.yaz((b.W / 2, b.H - kat.px(120)), "DART-RIFT · Dalar, Salihoğlu, Sezer", 28,
                (255, 205, 120), hiza="orta", alfa=a)
        yield kat.uygula(ton_esle(rgb))


def s1_model(b: Baglam):
    kosu = b.kosu
    k = kosu.kare(kosu.mevcut[0])
    x = kosu.konum(k)
    renk = malzeme_renkleri(kosu)
    gorunur = kosu.malzeme != MERMI
    kesit = kesit_maskesi(x) & gorunur
    n1, n2, n3 = 5 * FPS, 5 * FPS, 6 * FPS
    eb = b.W / b.H
    plan = [(0.2, 4.8, ["Hedef: Dimorphos modeli — 177 × 174 × 116 m elipsoit, 4,30 × 10⁹ kg",
                        f"{sayi(kosu.n, 0)} SPH parçacığı: her küre bir parçacık "
                        "(yarıçapı kütlesinden, eşdeğer hacim)"]),
            (5.2, 9.8, _bilgi_uzun(kosu)),
            (10.2, 15.8, ["Çözünürlük merdiveni: çarpma bölgesinde 0,35 m, dışa doğru 7 m",
                          "Mermiye yakın bölge 20 kat daha ince parçacıklarla çözülüyor"])]
    toplam = n1 + n2 + n3
    for f in range(toplam):
        ty = f / FPS
        kat = Katman(b.W, b.H)
        if f < n1:
            u = f / (n1 - 1)
            az = math.radians(-45 + 40 * u)
            kam = kamera_genislik((0, 0, 0), (math.cos(az), math.sin(az), 0.42), 400.0,
                                  en_boy=eb, fov=28)
            rgb, dz = kure_ciz(b, x, kosu.r, renk, kam, maske=gorunur)
        else:
            if f < n1 + n2:
                u = yumusak((f - n1) / (n2 - 1))
                hedef = (0.0, 0.0, 0.0)
                gen = 330.0
                yon = (1.0, -0.25 + 0.15 * u, 0.30)
            else:
                u = yumusak((f - n1 - n2) / (n3 - 1))
                hedef = lerp((0.0, 0.0, 0.0), (0.0, kosu.carpma[1], kosu.carpma[2] - 12.0), u)
                gen = loglerp(330.0, 60.0, u)
                yon = (1.0, -0.10, 0.30 - 0.05 * u)
            kam = kamera_genislik(hedef, yon, gen, en_boy=eb, fov=28)
            rgb, dz = kure_ciz(b, x, kosu.r, renk, kam, maske=kesit, gunes=GUNES_KESIT)
            gen_m = gen
            kat.olcek(gen_m / b.W)
            kat.lejant([(RENK_MATRIS, "matris"), (RENK_BLOK, "blok")])
        satir, a = altyazi_sec(ty, plan)
        kat.bolum("BÖLÜM 1", "Hedef modeli")
        kat.altyazi(satir, a)
        kat.imza(IMZA if f < n1 else "Kesit: elipsoidin x > 0 yarısı gösterilmiyor · her küre "
                 "bir SPH parçacığı (yarıçapı eşdeğer hacimden)")
        yield kat.uygula(ton_esle(rgb))


def s2_yaklasma(b: Baglam):
    kosu = b.kosu
    k = kosu.kare(kosu.mevcut[0])
    x0 = kosu.konum(k)
    t0 = float(k["t"])
    renk = malzeme_renkleri(kosu)
    mm = kosu.malzeme == MERMI
    n = 5 * FPS
    eb = b.W / b.H
    hedef = (0.0, kosu.carpma[1] - 3.0, kosu.carpma[2] + 5.0)
    plan = [(0.2, 2.4, ["DART: 579,4 kg, 6,145 km/s; yerel normale 17° açıyla",
                        "Mermi kütlesi üç küreye dağıtılmış: gövde %88, iki yan küre %6 + %6"]),
            (2.6, 4.9, ["t < 0 kareleri: mermi, ilk benzetim karesinden çarpma hızıyla",
                        "geriye doğrusal taşındı (temastan önce kuvvet yok)"])]
    for f in range(n):
        u = f / (n - 1)
        t = -2.4e-3 * (1.0 - u)
        x = x0.copy()
        x[mm] += (EHAT * MERMI_HIZ * (t - t0)).astype(np.float32)
        kam = kamera_genislik(hedef, (1.0, -0.30, 0.42), 36.0, en_boy=eb, fov=28)
        rgb, _ = kure_ciz(b, x, kosu.r, renk, kam, gunes=GUNES_DIS)
        kat = Katman(b.W, b.H)
        kat.bolum("BÖLÜM 2", "Yaklaşma")
        kat.zaman(t)
        kat.olcek(36.0 / b.W)
        kat.lejant([(RENK_MATRIS, "matris"), (RENK_BLOK, "blok"), (RENK_MERMI, "mermi (DART)")])
        satir, a = altyazi_sec(f / FPS, plan)
        kat.altyazi(satir, a)
        kat.zaman_cizelgesi(1e-6)
        kat.imza(IMZA)
        yield kat.uygula(ton_esle(rgb))


def _dilim_sahnesi(b: Baglam, i0, i1, tekrar, gen0, gen1, merkez0, merkez1, plan,
                   bolum_no, bolum_ad, alan="P"):
    kosu = b.kosu
    sira = list(range(i0, i1 + 1))
    n = len(sira) * tekrar
    for f in range(n):
        i = sira[f // tekrar]
        u = f / max(n - 1, 1)
        k = kosu.kare(i)
        gen = loglerp(gen0, gen1, yumusak(u))
        merkez = lerp(merkez0, merkez1, yumusak(u))
        img, (lo, hi, cmap) = dilim_goruntu(b, k, merkez, gen, alan=alan)
        d = kosu.defter(i)
        kat = Katman(b.W, b.H)
        kat.bolum(bolum_no, bolum_ad)
        kat.zaman(float(k["t"]), f"benzetim karesi {k['_i'] + 1} / {len(kosu.zaman)}")
        if alan == "P":
            kat.renk_cubugu(cmap, lo, hi, "basınç [Pa]")
            pm = d["P_maks_hedef"]
            pm_yazi = (sayi(pm / 1e9, 2) + " GPa") if pm >= 1e8 else (sayi(pm / 1e6, 2) + " MPa")
            kat.yaz((b.W - kat.px(48), kat.px(150)), f"hedefte en yüksek basınç: {pm_yazi}",
                    26, (255, 210, 140), hiza="sag")
        else:
            kat.renk_cubugu(cmap, lo, hi, "hız [m/s]")
        kat.lejant([((0.25, 0.92, 1.0), "mermi sınırı"), ((0.92, 0.95, 1.0), "blok sınırı")],
                   xy=(b.W - kat.px(330), b.H - kat.px(250)))
        kat.olcek(gen / b.W)
        satir, a = altyazi_sec(f / FPS, plan)
        kat.altyazi(satir, a)
        kat.zaman_cizelgesi(float(k["t"]))
        kat.imza("Kesit: x = 0 (çarpma) düzleminde SPH çekirdek ara değerlemesi "
                 "(Wendland C2, her parçacığın kendi h'si)")
        yield kat.uygula(img)


def s3_temas(b: Baglam):
    kosu = b.kosu
    i1 = kosu.indeks(1.0e-3)
    c = kosu.carpma
    plan = [(0.2, 3.4, ["Temas: mermi yüzeye 6,1 km/s hızla giriyor",
                        "Şok dalgası mermiyi ve yüzeyi birkaç mikrosaniyede sıkıştırıyor"]),
            (3.6, 7.5, ["Mermi ezilip yayılıyor (camgöbeği kontur); şok yarıküre biçiminde "
                        "ilerliyor",
                        "Hedefteki şok basıncı ~0,1 ms'de onlarca GPa'ya çıkıp hızla düşüyor"])]
    yield from _dilim_sahnesi(b, 0, i1, 2, 3.0, 9.0, (0.0, c[1], c[2] - 0.6),
                              (0.0, c[1], c[2] - 2.2), plan, "BÖLÜM 3", "Temas ve sıkışma")


def sok_varis(kosu: Kosu, i0: int, i1: int, esik: float = 1.0e3):
    """Basıncı `esik`i aşan hedef bölgesinin çarpma noktasından en uzak
    hedef noktasına (ilk kare) %95 yaklaştığı ilk an — koşunun kendi
    karelerinden; yoksa None. Döner: (t, r_uzak)."""
    c = np.asarray(kosu.carpma, np.float64)
    x0 = np.asarray(kosu.kare(kosu.mevcut[0])["x"], np.float64)[kosu.hedef]
    r_uzak = float(np.linalg.norm(x0 - c, axis=1).max())
    for i in range(i0, i1 + 1):
        k = kosu.kare(i)
        P = np.asarray(k["P"], np.float64)[kosu.hedef]
        r = np.linalg.norm(np.asarray(k["x"], np.float64)[kosu.hedef] - c, axis=1)[P > esik]
        if r.size and r.max() >= 0.95 * r_uzak:
            return float(k["t"]), r_uzak
    return None, r_uzak


def s4_sok(b: Baglam):
    kosu = b.kosu
    i0 = kosu.indeks(1.0e-3)
    i1 = kosu.indeks(T_SOK_SON)
    c = kosu.carpma
    t_var, r_uzak = sok_varis(kosu, i0, i1)
    print(f"  S4: 1 kPa cephesi en uzak noktaya ({r_uzak:.1f} m) t = {t_var} s", flush=True)
    ikinci = (f"~{sayi(t_var * 1e3, 0)} ms'de dalga cismin en uzak noktasına "
              f"(~{sayi(r_uzak, 0)} m) ulaşıyor" if t_var is not None else
              "Dalga cismin derinliklerine ilerliyor")
    plan = [(0.2, 3.3, ["Şok dalgası cismin içine yarıküre biçiminde yayılıyor",
                        "Gözenekli malzeme (P–α modeli) ezilirken şokun enerjisini soğuruyor"]),
            (3.5, 6.6, ["Beyaz kontur: kesitten geçen bloklar · renk: basınç (log ölçek)",
                        ikinci])]
    yield from _dilim_sahnesi(b, i0, i1, 2, 9.0, 190.0, (0.0, c[1], c[2] - 2.2),
                              (0.0, 0.0, 0.0), plan, "BÖLÜM 4", "Şok cismin içinde")


def _hiz_renkli(kosu: Kosu, k: dict) -> np.ndarray:
    vm = np.linalg.norm(np.asarray(k["v"], np.float64), axis=1)
    return alan_renkleri(kosu, vm, "viridis", 1e-2, 1e2, esik_u=0.0)


def s5_kazi(b: Baglam):
    kosu = b.kosu
    i0 = kosu.indeks(T_SOK_SON)
    i_g = kosu.indeks(T_GECIS)
    i1 = kosu.indeks(20.0)
    sira = [(i, 2) for i in range(i0, i_g)] + [(i_g, 2 * FPS)] + \
        [(i, 1) for i in range(i_g + 1, i1 + 1)]
    kareler = [i for i, tk in sira for _ in range(tk)]
    n = len(kareler)
    eb = b.W / b.H
    c = kosu.carpma
    sure = n / FPS
    tg = sum(tk for i, tk in sira if i < i_g) / FPS
    plan = [(0.2, tg * 0.5, ["Kazı: şokun arkasında madde dışarı doğru akıyor; krater büyüyor",
                             "Renk: parçacık hızı (log ölçek); yavaş madde gri"]),
            (tg * 0.5 + 0.2, tg - 0.1,
             ["Ejekta perdesi yükseliyor — hızlı madde kraterin kenarından fırlıyor",
              f"Dimorphos'tan kaçış hızı yalnızca ~{sayi(100 * kosu.v_esc, 1)} cm/s "
              "(modelin kütlesi ve yarıçapından)"]),
            (tg, tg + 2.0, ["t = 1 s: geç evre geçişi (Raducan & Jutzi 2022)",
                            "Şok bitti; madde düşük ses hızlı granüler akış olarak modelleniyor"]),
            (tg + 2.2, sure, ["Zaman adımı ~4 µs'den ~4 ms'ye büyüyor: 600 saniye koşulabiliyor",
                              "Krater ve ejekta konisi büyümeye devam ediyor"])]
    for f, i in enumerate(kareler):
        u = f / max(n - 1, 1)
        k = kosu.kare(i)
        x = kosu.konum(k)
        renk = _hiz_renkli(kosu, k)
        gor = kesit_maskesi(x)
        gen = loglerp(40.0, 260.0, yumusak(u))
        hedef = lerp((0.0, c[1], c[2] - 4.0), (0.0, c[1] * 0.5 - 10.0, c[2] + 20.0), yumusak(u))
        kam = kamera_genislik(hedef, (1.0, -0.30, 0.22), gen, en_boy=eb, fov=28)
        rgb, _ = kure_ciz(b, x, kosu.r, renk, kam, maske=gor, gunes=GUNES_KESIT, dolgu=0.06)
        d = kosu.defter(i)
        kat = Katman(b.W, b.H)
        kat.bolum("BÖLÜM 5", "Kazı ve ejekta perdesi")
        kat.zaman(float(k["t"]), f"benzetim karesi {k['_i'] + 1} / {len(kosu.zaman)}"
                  f"  ·  Δt = {zaman_yazi(float(k['dt']))}")
        kat.renk_cubugu("viridis", -2.0, 2.0, "hız [m/s]")
        kat.yaz((b.W - kat.px(48), kat.px(150)), f"β(t) = {sayi(d['beta'], 3)}", 28,
                (255, 210, 140), hiza="sag")
        kat.yaz((b.W - kat.px(48), kat.px(190)),
                f"kaçan kütle: {bilimsel(d['M_kacan'], 2) + ' kg' if d['M_kacan'] > 0 else '—'}",
                24, (150, 215, 255), hiza="sag")
        kat.olcek(gen / b.W)
        satir, a = altyazi_sec(f / FPS, plan)
        kat.altyazi(satir, a)
        kat.zaman_cizelgesi(float(k["t"]))
        kat.imza("Kesit: elipsoit içindeki x > 0 parçacıkları gösterilmiyor (ejektanın tamamı "
                 "görünür) · renk: benzetimdeki parçacık hızı")
        yield kat.uygula(ton_esle(rgb))


def s6_koni(b: Baglam):
    kosu = b.kosu
    i0 = kosu.indeks(20.0) + 1
    i1 = len(kosu.zaman) - 1
    kareler = list(range(i0, i1 + 1)) + [i1] * (3 * FPS)
    n = len(kareler)
    eb = b.W / b.H
    sure = n / FPS
    plan = [(0.2, 7.5, ["Ejekta konisi: kaçan madde DART'ın geliş yönüne ters açılıyor",
                        "Uzak ejekta: piksel başına izdüşük kütle yoğunluğu (benzetim kütlesi)"]),
            (7.8, 16.0, ["Dondurulan uzak parçacıklar (r > 3R) ekranda balistik ilerletildi",
                         "Momentum aktarımı β(t) ve kaçan kütle, ejekta kaçtıkça büyüyor"]),
            (16.3, sure - 0.2, ["Kaçan maddenin geri tepmesi Dimorphos'a mermi momentumunun",
                                "β katı kadar itki veriyor: β > 1 ⇒ ejekta itkiyi büyütüyor"])]
    for f, i in enumerate(kareler):
        u = min(1.0, f / max(len(kareler) - 3 * FPS - 1, 1))
        k = kosu.kare(i)
        x = kosu.konum(k)
        renk = malzeme_renkleri(kosu)
        gen = loglerp(300.0, 4000.0, yumusak(u))
        az = math.radians(-25.0 - 20.0 * u)
        kam = kamera_genislik((0.0, -0.08 * gen, 0.12 * gen), (math.cos(az), math.sin(az), 0.30),
                              gen, en_boy=eb, fov=28)
        piksel_m = gen / b.W
        uzak = (elipsoit_q(x) > 1.10) & (kosu.r < 1.5 * piksel_m)
        rgb, dz = kure_ciz(b, x, kosu.r, renk, kam, maske=~uzak)
        rgb, _ = toz_bindir(b, rgb, dz, x[uzak], kosu.m[uzak],
                            np.maximum(kosu.r[uzak], 0.5 * piksel_m), kam, lo=0.0, hi=3.5)
        d = kosu.defter(i)
        kat = Katman(b.W, b.H)
        kat.bolum("BÖLÜM 6", "Ejekta konisi")
        kat.zaman(float(k["t"]), f"benzetim karesi {k['_i'] + 1} / {len(kosu.zaman)}"
                  f"  ·  Δt = {zaman_yazi(float(k['dt']))}")
        gw, gh = kat.px(560), kat.px(330)
        kat.yapistir(egri_grafigi(kosu.defter_dizisi(i), float(k["t"]), gw, gh, olcek=kat.s * 1.6),
                     (b.W - gw - kat.px(30), kat.px(130)))
        kat.renk_cubugu(toz_renk_haritasi(), 0.0, 3.5, "izdüşük kütle [kg/m²]",
                        xy=(b.W - kat.px(150), kat.px(560)), tikler=[0, 1, 2, 3])
        kat.yaz((kat.px(48), kat.px(150)), f"β(t) = {sayi(d['beta'], 3)}", 30,
                (255, 210, 140), kalin=True)
        kat.yaz((kat.px(48), kat.px(194)),
                f"kaçan kütle = {bilimsel(d['M_kacan'], 2)} kg", 26, (150, 215, 255))
        kat.olcek(piksel_m)
        satir, a = altyazi_sec(f / FPS, plan)
        kat.altyazi(satir, a)
        kat.zaman_cizelgesi(float(k["t"]))
        kat.imza(IMZA)
        yield kat.uygula(ton_esle(rgb))


def _sonlu(v) -> bool:
    return v is not None and math.isfinite(float(v))


def s7_sonuc(b: Baglam):
    kosu = b.kosu
    i1 = len(kosu.zaman) - 1
    k = kosu.kare(i1)
    x = kosu.konum(k)
    renk = malzeme_renkleri(kosu)
    d = kosu.defter(i1)
    eb = b.W / b.H
    gen = 4000.0
    piksel_m = gen / b.W
    n = 10 * FPS
    beta = kosu.y[0] if (kosu.y and _sonlu(kosu.y[0])) else d["beta"]
    M = kosu.y[2] * M_REF if (kosu.y and _sonlu(kosu.y[2])) else d["M_kacan"]
    b_duz, theta = kosu.yon_duzeltmeli_b(i1)
    print(f"  S7: beta={beta:.5f}  M={M:.5g}  (b-1)/cos2={b_duz:.4f}  theta={theta:.2f} derece",
          flush=True)
    for f in range(n):
        u = f / (n - 1)
        az = math.radians(-45.0 - 12.0 * u)
        kam = kamera_genislik((0.0, -0.08 * gen, 0.12 * gen), (math.cos(az), math.sin(az), 0.30),
                              gen, en_boy=eb, fov=28)
        uzak = (elipsoit_q(x) > 1.10) & (kosu.r < 1.5 * piksel_m)
        rgb, dz = kure_ciz(b, x, kosu.r, renk, kam, maske=~uzak)
        rgb, _ = toz_bindir(b, rgb, dz, x[uzak], kosu.m[uzak],
                            np.maximum(kosu.r[uzak], 0.5 * piksel_m), kam, lo=0.0, hi=3.5)
        rgb = rgb * 0.45
        kat = Katman(b.W, b.H)
        kat.bolum("BÖLÜM 7", "600. saniye: sonuçlar")
        a = gecis(f / FPS, 0.3, 9.9, 0.5)
        x0, y0 = b.W * 0.12, b.H * 0.22
        kat.kutu((x0 - kat.px(30), y0 - kat.px(30), b.W * 0.90 + kat.px(30), y0 + kat.px(560)),
                 alfa=0.82 * a)
        sat = [("", "bu benzetim", "gözlem"),
               ("β (ham; DART doğrultusunda)", sayi(beta, 4),
                "β = " + BETA_GOZ + "  (Cheng vd. 2023)"),
               ("β − 1 (ejekta doğrultusunda)", sayi(b_duz, 3) if _sonlu(b_duz) else "—",
                B_GOZ_RHO + "  (yoğunluğa ölçekli)"),
               ("kaçan kütle", bilimsel(M, 2) + " kg", M_BULUT + "  (Lolachi vd. 2025)")]
        for r_, (c0, c1, c2) in enumerate(sat):
            yy = y0 + r_ * kat.px(92) + (kat.px(20) if r_ > 0 else 0)
            kal = r_ == 0
            kat.yaz((x0, yy), c0, 30, (220, 225, 235), kalin=kal, alfa=a)
            kat.yaz((x0 + b.W * 0.25, yy), c1, 34 if r_ else 30, (255, 205, 120),
                    kalin=True, alfa=a)
            kat.yaz((x0 + b.W * 0.40, yy), c2, 28 if r_ else 30, (150, 215, 255), kalin=kal, alfa=a)
        yy = y0 + kat.px(400)
        kat.yaz((x0, yy), "İç yapı: " + _bilgi_satiri(kosu), 26, alfa=a)
        kat.yaz((x0, yy + kat.px(46)),
                "Gözlem β'yı net ejekta doğrultusuna göre tanımlar; benzetimin β − 1'i cos²θ'ya "
                f"bölünerek çevrildi (θ = {sayi(theta, 1)}°,",
                22, (200, 205, 215), alfa=a)
        kat.yaz((x0, yy + kat.px(80)),
                "bu koşunun kaçan maddesinden; ADR-0060). Bulut kütlesi görüş alanındaki "
                "madde için bir üst sınırdır.",
                22, (200, 205, 215), alfa=a)
        kat.imza(IMZA)
        yield kat.uygula(ton_esle(rgb))


def s8_karsilastir(b: Baglam):
    A, B = b.karsi
    g = b.g_yarim
    Wy = b.W // 2
    eb = Wy / b.H
    i0 = A.indeks(1.0)
    i1 = min(len(A.zaman), len(B.zaman)) - 1
    kareler = list(range(i0, i1 + 1, 2)) + [i1] * (3 * FPS)
    n = len(kareler)
    uy = [arsiv_uyumu(k) for k in (A, B)]
    print(f"  S8 arsiv uyumu (PROTOKOL-VIDEO 4.3): kayit00 {uy[0]}  kayit77 {uy[1]}", flush=True)
    if all(u for u, _ in uy):
        ikinci = ("(rapor Tablo 6) — burada arşivdeki koşuların yeniden koşusu "
                  f"(β farkı %{sayi(100 * max(f for _, f in uy), 2)})")
    else:
        ikinci = "(rapor Tablo 6) — aynı ayarlarla yeni koşular; β arşivden farklı: " + ", ".join(
            f"%{sayi(100 * f, 2)}" if _sonlu(f) else "JSONL yok" for _, f in uy)
    plan = [(0.3, 6.0, ["Arşivdeki 0 ve 77 numaralı benzetimler: üç iç yapı özelliği de farklı",
                        ikinci]),
            (6.3, n / FPS - 0.2, ["Matris dayanımı 28 Pa'ya karşı 3,4 Pa — yine de kaçan kütle ve",
                                  "yönü düzeltilmiş β − 1 neredeyse aynı: "
                                  "β tek başına iç yapıyı ayırt edemez"])]
    for f, i in enumerate(kareler):
        u = min(1.0, f / max(len(kareler) - 3 * FPS - 1, 1))
        gen = loglerp(240.0, 1600.0, yumusak(u))
        piksel_m = gen / Wy
        paneller = []
        for kosu in (A, B):
            k = kosu.kare(i)
            x = kosu.konum(k)
            renk = malzeme_renkleri(kosu)
            gor = kesit_maskesi(x)
            uzak = (elipsoit_q(x) > 1.10) & (kosu.r < 1.5 * piksel_m)
            kam = kamera_genislik((0.0, -0.10 * gen, 0.18 * gen), (1.0, -0.05, 0.10), gen,
                                  en_boy=eb, fov=28)
            sec = gor & ~uzak
            rgb, dz = g.kure(x[sec], kosu.r[sec], renk[sec], kam, gunes=GUNES_KESIT, spp=b.spp,
                             ao_n=b.ao, ao_mesafe=2.5, ao_guc=0.65)[:2]
            rgb = rgb * POZLAMA
            rgb, _ = toz_bindir(b, rgb, dz, x[uzak], kosu.m[uzak],
                                np.maximum(kosu.r[uzak], 0.5 * piksel_m), kam, g=g, lo=0.0, hi=3.5)
            paneller.append(ton_esle(rgb))
        img = np.concatenate(paneller, axis=1)
        img[:, Wy - 1:Wy + 1] = 90
        kat = Katman(b.W, b.H)
        kat.bolum("BÖLÜM 8", "Farklı iç yapı, aynı β")
        kat.zaman(float(A.kare(i)["t"]))
        for j, (kosu, ad) in enumerate(((A, "Kayıt 0"), (B, "Kayıt 77"))):
            x0 = j * Wy + kat.px(48)
            y0 = kat.px(170)
            th = kosu.theta or [float("nan")] * 3
            kat.yaz((x0, y0), ad, 34, (255, 205, 120), kalin=True)
            kat.yaz((x0, y0 + kat.px(48)), f"α_{{b}} = {sayi(th[0], 3)}   "
                    f"Y_{{0}} = {sayi(th[1], 1)} Pa   f = %{sayi(100 * th[2], 1)}", 22)
            d = kosu.defter(i)
            kat.yaz((x0, y0 + kat.px(84)), f"β(t) = {sayi(d['beta'], 3)}   kaçan kütle = "
                    f"{bilimsel(d['M_kacan'], 2)} kg", 22, (150, 215, 255))
            if f >= len(kareler) - 3 * FPS:
                anahtar = "kayit00" if j == 0 else "kayit77"
                kat.yaz((x0, y0 + kat.px(120)), "yönü düzeltilmiş β − 1 = "
                        f"{RAPOR_TABLO6[anahtar]} (rapor Tablo 6)", 22, (255, 210, 140))
        kat.olcek(piksel_m, xy=(kat.px(48), b.H - kat.px(96)))
        kat.lejant([(RENK_MATRIS, "matris"), (RENK_BLOK, "blok")],
                   xy=(b.W - kat.px(250), b.H - kat.px(230)))
        satir, a = altyazi_sec(f / FPS, plan)
        kat.altyazi(satir, a)
        kat.imza(IMZA)
        yield kat.uygula(img)


GRI1, GRI2 = (210, 215, 225), (200, 205, 215)


def s9_jenerik(b: Baglam):
    n = 12 * FPS
    kosu = b.kosu
    surum = str(kosu.bilgi.get("surum", ""))[:10]
    satirlar = [
        ("DART-RIFT", 54, (255, 205, 120), True),
        ("Yağız Dalar · Salihoğlu · Sezer", 30, (235, 235, 235), False),
        ("", 18, (0, 0, 0), False),
        ("Benzetim: 3B SPH, Tillotson + P–α, Grady–Kipp, Barnes–Hut kütleçekimi, FP64 — "
         "NVIDIA Warp", 24, GRI1, False),
        ("Görüntü: aynı motorla GPU ışın izleme (küre = parçacık, yarıçap = eşdeğer hacim)", 24,
         (210, 215, 225), False),
        ("Hesap: TRUBA (TÜBİTAK ULAKBİM) H100/H200 · kod sürümü " + surum, 24, GRI1, False),
        ("", 18, (0, 0, 0), False),
        ("Dürüstlük notları", 28, (255, 205, 120), True),
        ("Benzetimden: konum, kütle, yoğunluk, basınç, hız, β(t), kaçan kütle", 22, GRI2, False),
        ("Görselleştirme seçimi: kamera, ışık, renk haritaları, kesit düzlemi, "
         "toz parlaklık ölçeği", 22, GRI2, False),
        ("Dondurulan uzak parçacıklar balistik ilerletildi; t < 0 kareleri geriye "
         "doğrusal taşıma", 22, GRI2, False),
        ("Gözlemler: Cheng vd. 2023 (β), Lolachi vd. 2025 (bulut kütlesi)", 22, GRI2, False),
        ("", 18, (0, 0, 0), False),
        ("Zenodo 10.5281/zenodo.23284193 · github.com/Yagiz-D-Ekrem-Dolar/dart-rift", 24,
         (150, 215, 255), False),
    ]
    siyah = np.zeros((b.H, b.W, 3), np.uint8)
    for f in range(n):
        kat = Katman(b.W, b.H)
        a = gecis(f / FPS, 0.3, 11.7, 0.6)
        y = b.H * 0.13
        for metin, boy, renk, kal in satirlar:
            if metin:
                kat.yaz((b.W / 2, y), metin, boy, renk, kalin=kal, hiza="orta", alfa=a)
            y += kat.px(boy * 1.55)
        yield kat.uygula(siyah)


SAHNELER = {"S0": s0_baslik, "S1": s1_model, "S2": s2_yaklasma, "S3": s3_temas,
            "S4": s4_sok, "S5": s5_kazi, "S6": s6_koni, "S7": s7_sonuc,
            "S8": s8_karsilastir, "S9": s9_jenerik}


# ------------------------------------------------------------ kodlama --
def ffmpeg_yolu() -> str:
    yol = shutil.which("ffmpeg") or str(Path(sys.executable).parent / "ffmpeg")
    if not Path(yol).exists() and not shutil.which(yol):
        raise SystemExit("ffmpeg bulunamadi (TRUBA: gpu-2024.0 ortaminin bin/ dizini)")
    return yol


class Kodlayici:
    def __init__(self, cikti: Path, W: int, H: int, crf: int = 16) -> None:
        cikti.parent.mkdir(parents=True, exist_ok=True)
        self.p = subprocess.Popen(
            [ffmpeg_yolu(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow",
             "-crf", str(crf), "-pix_fmt", "yuv420p", "-profile:v", "high",
             "-movflags", "+faststart", str(cikti)], stdin=subprocess.PIPE)

    def yaz(self, img: np.ndarray) -> None:
        self.p.stdin.write(np.ascontiguousarray(img, np.uint8).tobytes())

    def kapat(self) -> None:
        self.p.stdin.close()
        rc = self.p.wait()
        if rc != 0:
            raise SystemExit(f"ffmpeg rc={rc}")


def komut_ciz(a) -> int:
    W = int(round(1920 * a.olcek / 2) * 2)
    H = int(round(1080 * a.olcek / 2) * 2)
    kosu = Kosu(a.anlik, jsonl=a.jsonl, durum=a.durum, ad=a.ad)
    g = Goruntuleyici(W, H, device=a.cihaz)
    karsi = None
    g_yarim = None
    if a.karsi:
        karsi = (Kosu(a.karsi[0], jsonl=a.karsi_jsonl[0] if a.karsi_jsonl else None, ad="kayit00"),
                 Kosu(a.karsi[1], jsonl=a.karsi_jsonl[1] if a.karsi_jsonl else None, ad="kayit77"))
        g_yarim = Goruntuleyici(W // 2, H, device=a.cihaz)
    b = Baglam(g=g, kosu=kosu, W=W, H=H, spp=a.spp, ao=a.ao, karsi=karsi, g_yarim=g_yarim)
    global EKSIK_ETIKETI
    eksikler = [k for k in (kosu, *(karsi or ())) if k.eksik]
    if eksikler:
        EKSIK_ETIKETI = "EKSİK KOŞU: " + ", ".join(
            f"{k.ad} {len(k.mevcut)}/{len(k.zaman)} kare" for k in eksikler)
        print("UYARI " + EKSIK_ETIKETI, flush=True)
    print(f"kosu: {kosu.dizin}  kare {len(kosu.mevcut)}/{len(kosu.zaman)}  n={kosu.n}  "
          f"R={kosu.R:.4f}  v_esc={kosu.v_esc:.5f}  carpma={np.round(kosu.carpma, 3).tolist()}",
          flush=True)
    kod = None if a.onizleme else Kodlayici(Path(a.cikti), W, H, crf=a.crf)
    if a.onizleme:
        Path(a.cikti).mkdir(parents=True, exist_ok=True)
    say = 0
    t0 = time.time()
    for ad in a.sahne.split(","):
        ts = time.time()
        n_s = 0
        for img in SAHNELER[ad](b):
            if kod:
                kod.yaz(img)
            elif n_s % a.onizleme == 0:
                Image.fromarray(img).save(Path(a.cikti) / f"{ad}_{n_s:04d}.png")
            n_s += 1
            say += 1
        print(f"  {ad}: {n_s} kare  {time.time() - ts:.1f} s", flush=True)
    if kod:
        kod.kapat()
    son = kosu.defter(kosu.mevcut[-1])
    print(f"toplam {say} kare ({say / FPS:.1f} s video)  {time.time() - t0:.1f} s", flush=True)
    print(f"son kare t={son['t']:.4g}  beta_video={son['beta']:.6f}  "
          f"M_kacan_video={son['M_kacan']:.6g}"
          + (f"  |  JSONL beta={kosu.y[0]:.6f}  M={kosu.y[2] * M_REF:.6g}"
             if (kosu.y and _sonlu(kosu.y[0]) and _sonlu(kosu.y[2])) else ""), flush=True)
    return 0


def komut_birlestir(a) -> int:
    liste = Path(a.cikti).with_suffix(".liste.txt")
    liste.write_text("".join(f"file '{Path(p).resolve()}'\n" for p in a.parcalar), encoding="utf-8")
    rc = subprocess.call([ffmpeg_yolu(), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                          "-i", str(liste), "-c", "copy", "-movflags", "+faststart", str(a.cikti)])
    print(f"birlestirildi: {a.cikti}  rc={rc}")
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    alt = ap.add_subparsers(dest="komut", required=True)
    c = alt.add_parser("ciz")
    c.add_argument("--anlik", required=True, type=Path)
    c.add_argument("--jsonl", type=Path)
    c.add_argument("--durum", type=Path)
    c.add_argument("--ad", default="ana", help="ana kosunun adi (etiketlerde)")
    c.add_argument("--karsi", nargs=2, type=Path)
    c.add_argument("--karsi-jsonl", nargs=2, type=Path)
    c.add_argument("--sahne", default=",".join(SAHNELER))
    c.add_argument("--cikti", required=True)
    c.add_argument("--olcek", type=float, default=1.0)
    c.add_argument("--spp", type=int, default=16)
    c.add_argument("--ao", type=int, default=8)
    c.add_argument("--crf", type=int, default=16)
    c.add_argument("--onizleme", type=int, default=0,
                   help="N>0: video yerine her N. kareyi PNG yaz (cikti = dizin)")
    c.add_argument("--cihaz", default="cuda:0")
    bb = alt.add_parser("birlestir")
    bb.add_argument("--cikti", required=True)
    bb.add_argument("parcalar", nargs="+")
    a = ap.parse_args(argv)
    return komut_ciz(a) if a.komut == "ciz" else komut_birlestir(a)


if __name__ == "__main__":
    raise SystemExit(main())
