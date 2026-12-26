"""Video için ara an (snapshot) yazıcısı — `adim_gozlemcisi` sözleşmesiyle.

## Ne yapar

`ileri_kosu_merdiven(..., adim_gozlemcisi=g)` her adımdan sonra
`g(adim, t, dt, sol)` çağırır (A80). Bu gözlemci, planlanan kare
anlarından biri geçildiğinde çözücünün **o anki** parçacık durumunu
diske yazar. Böylece videodaki her kare benzetimin kendi parçacıklarından
gelir; ara kare uydurulmaz.

## Ne YAPMAZ (A80 sözleşmesi)

Çözücüye **yazmaz**: hiçbir alanı değiştirmez, adım sırasını ve `dt`'yi
etkilemez. Yalnız `.numpy()` ile kopya alır. Gözlemci verilmezse üretim
yolu bit-aynıdır; verilirse fizik yine aynıdır (yalnız GPU → CPU kopya
süresi eklenir).

## Donmuş parçacıklar (A92)

`uzak_kacanlari_dondur` uzağa kaçan parçacığı etkinlikten çıkarır;
konumu ve hızı **olduğu gibi** saklanır. Videoda bu parçacıklar `3R`
kabuğunda donup kalmış görünürdü — bu benzetimin değil bir hesap
kısayolunun izi. Bu yüzden her parçacığın **donma anı** (`t_dond`)
kaydedilir; görüntüleyici donmuş parçacığı o andan itibaren **balistik**
ilerletebilir (`x + v (t - t_dond)`), ve bunu yaptığını yazar.

Donma, ileri döngüde gözlemci çağrısından **sonra** yapılır; bu yüzden
`k` adımında donan parçacık `k + 1` çağrısında görülür ve donma anı
olarak bir önceki çağrının `t`'si yazılır (tam donma anı).

## Malzeme etiketleri

`0` matris, `1` blok, `2` mermi. Etiketler çözücünün kendi maskelerinden
okunur (`_mermi`: `mermi_eos="aluminyum"`, `_cekme_kirp`:
`matris_cekme_yok`). İkisinden biri yoksa gözlemci **hata verir** —
sessizce yanlış etiketli video üretmektense hiç üretmemek doğru.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .anlik_plan import (
    VIDEO_PLANI,
    VIDEO_SANIYE_PLANI,
    AnlikPlanlayici,
    kare_zamanlari,
)

__all__ = [
    "VIDEO_PLANLARI",
    "video_plani_zamanlari",
    "theta_dizin_adi",
    "VideoAnlikGozlemcisi",
    "kare_oku",
    "statik_oku",
]

#: Adlandırılmış planlar. "sinematik" eski `VIDEO_PLANI` (`t = 0` dahil
#: tanımlandığı için ilk karesi ATILIR: gözlemci `t = 0`'ı göremez).
VIDEO_PLANLARI = {"saniye": VIDEO_SANIYE_PLANI, "sinematik": VIDEO_PLANI}

#: Kare zamanının hangi göreli toleransla "geçildi" sayılacağı. Döngü
#: `t >= t_end (1 - 1e-12)` ile bittiği için son adımın `t`'si `t_end`'in
#: bir ulp altında kalabilir; tolerans olmasa son kare (`600 s`) kaybolurdu.
_TOL = 1e-9

#: Malzeme etiketleri (statik dosyada `malzeme`).
MATRIS, BLOK, MERMI = 0, 1, 2


def video_plani_zamanlari(ad: str, t_end: float) -> np.ndarray:
    """Planın `t_end`'e kadar olan kare zamanları (`t = 0` hariç).

    `t_end`'den sonraki kareler hiç gelmeyeceği için ATILIR; aksi halde
    kısa (duman) koşu her seferinde "eksik kare" raporlardı.
    """
    if ad not in VIDEO_PLANLARI:
        raise ValueError(f"bilinmeyen video plani {ad!r}; "
                         f"gecerli: {sorted(VIDEO_PLANLARI)}")
    if not (np.isfinite(t_end) and t_end > 0.0):
        raise ValueError(f"t_end pozitif olmali, {t_end} geldi")
    t = kare_zamanlari(VIDEO_PLANLARI[ad], t_sifir=False)
    t = t[t > 0.0]
    t = t[t <= float(t_end) * (1.0 + _TOL)]
    if t.size == 0:
        raise ValueError(f"t_end = {t_end} s icin planda hic kare yok")
    return t


def theta_dizin_adi(theta) -> str:
    """Bir tasarım noktasının alt dizin adı (aynı koşuda birden çok nokta)."""
    th = np.asarray(theta, dtype=np.float64).ravel()
    if th.size != 3:
        raise ValueError(f"theta 3 bilesenli olmali, {th.size} geldi")
    return f"ab{th[0]:.6f}_Y{th[1]:.6g}_f{th[2]:.6f}".replace("+", "")


def _np(a):
    return np.asarray(a.numpy())


class VideoAnlikGozlemcisi:
    """Planlanan anlarda parçacık durumunu `dizin`'e yazan adım gözlemcisi.

    Dosyalar:

    - `plan.json`   — kare zamanları ve biçim (kurulurken).
    - `statik.npz`  — kütle, `h`, `alpha0`, malzeme etiketi (ilk çağrıda).
    - `kare_NNNNN.npz` — `t`, `adim`, `x`, `v`, `P`, `rho`, `alpha`, `u`,
      `aktif`, `t_dond`, `svm` (von Mises), varsa `D` (hasar).
    - `ozet.json`   — yazılan/beklenen kare sayısı (her karede güncellenir).
    """

    def __init__(self, dizin, zamanlar, *, bilgi: dict | None = None) -> None:
        self.dizin = Path(dizin)
        self.dizin.mkdir(parents=True, exist_ok=True)
        self.plan = AnlikPlanlayici(zamanlar)
        self._t_onceki = 0.0
        self._t_dond: np.ndarray | None = None
        self._bas_aktif: np.ndarray | None = None
        self._n_dond = 0
        self.yazilan = 0
        self._son_t = float("nan")
        (self.dizin / "plan.json").write_text(json.dumps({
            "bicim": "video_anlik/1",
            "n_kare": int(self.plan.n_kare),
            "zamanlar": [float(t) for t in self.plan.zamanlar],
            "malzeme_etiketleri": {"matris": MATRIS, "blok": BLOK,
                                   "mermi": MERMI},
            "bilgi": bilgi or {},
        }, indent=1), encoding="utf-8")

    # -- ilk cagri: statik alanlar ---------------------------------------
    def _ilk(self, sol) -> None:
        mermi = getattr(sol, "_mermi", None)
        matris = getattr(sol, "_cekme_kirp", None)
        if mermi is None or matris is None:
            raise ValueError(
                "video gozlemcisi malzeme etiketlerini cozucunun maskelerinden "
                "okur: --mermi-eos aluminyum (mermi maskesi) ve "
                "--matris-cekme-yok (matris maskesi) ister. Etiketsiz video "
                "uretilmez.")
        mermi = _np(mermi).astype(bool)
        matris = _np(matris).astype(bool)
        if np.any(mermi & matris):
            raise ValueError("mermi ve matris maskeleri kesisiyor")
        malzeme = np.where(mermi, MERMI, np.where(matris, MATRIS, BLOK))
        self._bas_aktif = _np(sol.active).astype(bool)
        self._t_dond = np.full(int(sol.n), np.nan)
        np.savez(self.dizin / "statik.npz",
                 m=_np(sol.m).astype(np.float64),
                 h=_np(sol.h_arr).astype(np.float32),
                 alpha0=_np(sol.alpha_ref).astype(np.float32),
                 malzeme=malzeme.astype(np.int8),
                 bas_aktif=self._bas_aktif.astype(np.uint8))

    # -- her adim ---------------------------------------------------------
    def __call__(self, adim: int, t: float, dt: float, sol) -> None:
        if self._t_dond is None:
            self._ilk(sol)
        n_d = int(sol.dondurulmus_sayisi)
        if n_d != self._n_dond:
            # Donma bir ONCEKI adimin sonunda (gozlemciden sonra) yapildi.
            act = _np(sol.active).astype(bool)
            yeni = ~act & self._bas_aktif & np.isnan(self._t_dond)
            self._t_dond[yeni] = self._t_onceki
            self._n_dond = n_d
        t_ust = float(t) * (1.0 + _TOL)
        idx = self.plan.gereken(self._t_onceki, t_ust)
        self._t_onceki = t_ust
        if idx:
            self._yaz(idx, int(adim), float(t), float(dt), sol)

    def _yaz(self, idx, adim: int, t: float, dt: float, sol) -> None:
        S = _np(sol.S).astype(np.float64)
        alan = {
            "x": _np(sol.x).astype(np.float32),
            "v": _np(sol.v).astype(np.float32),
            "P": _np(sol.P).astype(np.float32),
            "rho": _np(sol.rho).astype(np.float32),
            "alpha": _np(sol.alpha).astype(np.float32),
            "u": _np(sol.u).astype(np.float32),
            "aktif": _np(sol.active).astype(np.uint8),
            "t_dond": self._t_dond.copy(),
            # von Mises esdeger gerilmesi sqrt(3/2 S:S) [Pa]
            "svm": np.sqrt(1.5 * np.einsum("nij,nij->n", S, S)).astype(np.float32),
        }
        if getattr(sol, "_damage", False):
            alan["D"] = _np(sol.D).astype(np.float32)
        gec = getattr(sol, "gec_evre", None) is not None
        for i in idx:
            gecici = self.dizin / f".kare_{i:05d}.tmp.npz"
            np.savez(gecici, t=np.float64(t), t_plan=np.float64(self.plan.zamanlar[i]),
                     adim=np.int64(adim), dt=np.float64(dt),
                     gec_evre=np.bool_(gec), n_dond=np.int64(self._n_dond), **alan)
            gecici.replace(self.dizin / f"kare_{i:05d}.npz")
            self.yazilan += 1
        self._son_t = t
        (self.dizin / "ozet.json").write_text(json.dumps({
            "yazilan": int(self.yazilan), "beklenen": int(self.plan.n_kare),
            "son_t": float(t), "son_adim": int(adim),
            "eksik_simdilik": int(len(self.plan.eksik())),
        }), encoding="utf-8")


def statik_oku(dizin) -> dict:
    """`statik.npz`'yi sözlük olarak okur."""
    with np.load(Path(dizin) / "statik.npz") as z:
        return {k: z[k] for k in z.files}


def kare_oku(dizin, i: int) -> dict:
    """`kare_NNNNN.npz`'yi sözlük olarak okur (skalerler Python sayısı)."""
    with np.load(Path(dizin) / f"kare_{int(i):05d}.npz") as z:
        out = {}
        for k in z.files:
            a = z[k]
            out[k] = a.item() if a.ndim == 0 else a
        return out
