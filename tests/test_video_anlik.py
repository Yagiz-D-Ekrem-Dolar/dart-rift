"""Video ara an gözlemcisi (`dartrift.video_anlik`) sınavları — GPU'suz.

Sahte çözücü, gözlemcinin okuduğu alanları `.numpy()` ile verir; gözlemci
bunun dışında hiçbir şeye dokunmamalı (A80 sözleşmesi).
"""
from __future__ import annotations

import inspect
import json
from pathlib import Path

import numpy as np
import pytest

from dartrift.anlik_plan import VIDEO_SANIYE_PLANI, kare_zamanlari
from dartrift.video_anlik import (
    BLOK,
    MATRIS,
    MERMI,
    VideoAnlikGozlemcisi,
    kare_oku,
    statik_oku,
    theta_dizin_adi,
    video_plani_zamanlari,
)


class _Dizi:
    def __init__(self, a):
        self.a = np.asarray(a)

    def numpy(self):
        return self.a.copy()


class _SahteCozucu:
    """Gözlemcinin okuduğu alanlar; her `ilerlet` bir adım."""

    def __init__(self, n=10, *, maskesiz=False):
        rng = np.random.default_rng(3)
        self.n = n
        self.x = _Dizi(rng.normal(size=(n, 3)))
        self.v = _Dizi(rng.normal(size=(n, 3)))
        self.m = _Dizi(np.full(n, 2.0))
        self.h_arr = _Dizi(np.full(n, 0.5))
        self.alpha_ref = _Dizi(np.full(n, 1.3))
        self.P = _Dizi(np.zeros(n))
        self.rho = _Dizi(np.full(n, 2000.0))
        self.alpha = _Dizi(np.full(n, 1.3))
        self.u = _Dizi(np.zeros(n))
        self.S = _Dizi(np.zeros((n, 3, 3)))
        self.active = _Dizi(np.ones(n, dtype=np.uint8))
        self._damage = False
        self.gec_evre = None
        self._dondurulmus = 0
        mermi = np.zeros(n, dtype=np.uint8)
        mermi[:2] = 1
        matris = np.zeros(n, dtype=np.uint8)
        matris[2:7] = 1
        self._mermi = None if maskesiz else _Dizi(mermi)
        self._cekme_kirp = None if maskesiz else _Dizi(matris)

    @property
    def dondurulmus_sayisi(self):
        return self._dondurulmus

    def dondur(self, i):
        a = self.active.a.copy()
        a[i] = 0
        self.active = _Dizi(a)
        self._dondurulmus += 1


def _kos(g, sol, dts):
    t = 0.0
    for k, dt in enumerate(dts, start=1):
        t += dt
        g(k, t, dt, sol)
    return t


def test_saniye_plani_1135_kare_ve_600_s_ile_bitiyor():
    t = kare_zamanlari(VIDEO_SANIYE_PLANI, t_sifir=False)
    assert t.size == 1135
    assert np.all(np.diff(t) > 0)
    assert t[0] > 2.0e-5 and np.isclose(t[-1], 600.0)
    # ilk bolum logaritmik: ardisik oran sabit
    r = t[1:300] / t[:299]
    assert np.allclose(r, r[0])


def test_plan_t_end_ile_kirpiliyor_ve_bos_plan_reddediliyor():
    assert video_plani_zamanlari("saniye", 600.0).size == 1135
    k = video_plani_zamanlari("saniye", 1.0)
    assert k.size == 300 and np.isclose(k[-1], 1.0)
    with pytest.raises(ValueError, match="hic kare yok"):
        video_plani_zamanlari("saniye", 1.0e-5)
    with pytest.raises(ValueError, match="bilinmeyen"):
        video_plani_zamanlari("yok", 1.0)


def test_hicbir_kare_kacmiyor_degisken_dt_ve_tek_adimda_cok_kare(tmp_path):
    zam = np.array([0.1, 0.15, 0.2, 0.5, 0.9, 1.0])
    sol = _SahteCozucu()
    g = VideoAnlikGozlemcisi(tmp_path, zam)
    # ikinci adim 0.15 ve 0.2'yi BIRLIKTE atliyor; son adim t_end'in bir
    # ulp ALTINDA bitiyor (dongu `t >= t_end (1 - 1e-12)` ile kirilir).
    _kos(g, sol, [0.12, 0.1, 0.3, 0.4, 0.08 - 1e-15])
    assert g.plan.eksik() == []
    assert g.yazilan == zam.size
    for i in range(zam.size):
        k = kare_oku(tmp_path, i)
        assert k["t"] >= k["t_plan"] * (1 - 1e-9)
    oz = json.loads((tmp_path / "ozet.json").read_text(encoding="utf-8"))
    assert oz["yazilan"] == oz["beklenen"] == zam.size
    assert oz["eksik_simdilik"] == 0


def test_statik_dosya_malzeme_etiketleri_cozucu_maskelerinden(tmp_path):
    sol = _SahteCozucu()
    g = VideoAnlikGozlemcisi(tmp_path, [0.5])
    _kos(g, sol, [0.6])
    st = statik_oku(tmp_path)
    assert list(st["malzeme"][:2]) == [MERMI, MERMI]
    assert np.all(st["malzeme"][2:7] == MATRIS)
    assert np.all(st["malzeme"][7:] == BLOK)
    assert st["m"].dtype == np.float64


def test_maskesiz_cozucude_HATA_etiketsiz_video_uretilmez(tmp_path):
    sol = _SahteCozucu(maskesiz=True)
    g = VideoAnlikGozlemcisi(tmp_path, [0.5])
    with pytest.raises(ValueError, match="mermi-eos aluminyum"):
        _kos(g, sol, [0.6])


def test_donma_ani_bir_onceki_cagrinin_t_si(tmp_path):
    sol = _SahteCozucu()
    g = VideoAnlikGozlemcisi(tmp_path, [0.05, 0.35])
    g(1, 0.1, 0.1, sol)
    g(2, 0.2, 0.1, sol)
    # ileri dongu: gozlemci (adim 2) SONRA dondurma -> donma ani t = 0.2
    sol.dondur(4)
    g(3, 0.3, 0.1, sol)
    g(4, 0.4, 0.1, sol)
    k = kare_oku(tmp_path, 1)
    assert k["aktif"][4] == 0
    assert np.isclose(k["t_dond"][4], 0.2)
    assert np.isnan(k["t_dond"][0])
    assert k["n_dond"] == 1
    # donmadan onceki karede donma ani yok
    assert np.all(np.isnan(kare_oku(tmp_path, 0)["t_dond"]))


def test_gozlemci_cozucuye_YAZMIYOR(tmp_path):
    sol = _SahteCozucu()
    once = {k: getattr(sol, k).a.copy() for k in ("x", "v", "P", "rho", "S")}
    g = VideoAnlikGozlemcisi(tmp_path, [0.5, 1.0])
    _kos(g, sol, [0.6, 0.6])
    for k, a in once.items():
        assert np.array_equal(getattr(sol, k).a, a)


def test_theta_dizin_adi_ayirt_edici_ve_3_bilesen_ister():
    a = theta_dizin_adi([1.035593220338983, 159.7312280060254, 0.05])
    b = theta_dizin_adi([1.02611, 28.2969, 0.476135])
    assert a != b and "/" not in a and "\\" not in a
    with pytest.raises(ValueError):
        theta_dizin_adi([1.0, 2.0])


def test_cli_video_bayraklari_kosu_kimligine_GIRMEZ():
    """Gözlemci yalnız okur; video koşusu üretim koşusuyla aynı kimliği
    taşımalı, video bayrağı olmayan koşuların kimliği de bit-aynı kalmalı."""
    yol = Path(__file__).resolve().parents[1] / "scripts" / "faz5_ensemble_merdiven.py"
    k = yol.read_text(encoding="utf-8")
    assert 'if not k.startswith("video_")' in k
    assert "VideoAnlikGozlemcisi(" in k


def test_gozlemci_imzasi_adim_gozlemcisi_sozlesmesine_uyuyor():
    p = list(inspect.signature(VideoAnlikGozlemcisi.__call__).parameters)
    assert p == ["self", "adim", "t", "dt", "sol"]
