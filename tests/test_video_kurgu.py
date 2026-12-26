"""Video kurgusu ve görüntüleyicisinin sınavları (VIDEO 2/3).

Biçim yardımcıları (Türkçe sayı, zaman, üst/alt imi) GPU'suz; ışın izleyici
ve SPH dilimi `gpu` imli: tek kürede derinlik ve aydınlatma, düzgün kafeste
Shepard toplamı ~1.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

vk = pytest.importorskip("video_kurgu")
vr = pytest.importorskip("video_render")


def test_turkce_sayi_bicimi():
    assert vk.sayi(15623, 0) == "15.623"
    assert vk.sayi(3.82356, 4) == "3,8236"
    assert vk.sayi(1234.5, 1) == "1.234,5"
    assert vk.bilimsel(1.5105e7, 2) == "1,51 × 10⁷"
    assert vk.bilimsel(9.996e6, 2) == "1,00 × 10⁷"        # yuvarlama basamagi tasir
    assert vk.bilimsel(2.5e-3, 1) == "2,5 × 10⁻³"


def test_zaman_yazisi_her_olcekte():
    assert vk.zaman_yazi(2.29e-5) == "22,9 µs"
    assert vk.zaman_yazi(7.64e-4) == "764 µs"
    assert vk.zaman_yazi(1.25e-3) == "1,25 ms"
    assert vk.zaman_yazi(0.35) == "350 ms"
    assert vk.zaman_yazi(1.0) == "1,00 s"
    assert vk.zaman_yazi(-2.4e-3) == "−2,40 ms"
    assert vk.zaman_yazi(600.0) == "600 s  (10 dk 00 s)"


def test_alt_ust_imi_ayristirma():
    assert vk._parcala("α_{b} = 1") == [("α", 0), ("b", -1), (" = 1", 0)]
    assert vk._parcala("10^{7} kg") == [("10", 0), ("7", 1), (" kg", 0)]
    assert vk._parcala("düz") == [("düz", 0)]


def test_kamera_odak_genisligi():
    for gen in (3.0, 36.0, 4000.0):
        kam = vk.kamera_genislik((1.0, 2.0, 3.0), (1.0, -0.3, 0.4), gen, en_boy=16 / 9, fov=28)
        D = np.linalg.norm(np.subtract(kam.konum, kam.hedef))
        gorulen = 2.0 * D * math.tan(math.radians(kam.fov) / 2.0) * 16 / 9
        assert gorulen == pytest.approx(gen, rel=1e-12)
        assert kam.piksel_olcegi(1080, D) * 1920 == pytest.approx(gen, rel=1e-12)


def test_kure_yaricapi_esdeger_hacim():
    m = np.array([98.9, 632344.0])
    r = vr.kure_yaricaplari(m, np.array([2306.1, 2306.1]))
    assert np.allclose(4.0 / 3.0 * np.pi * r.astype(np.float64) ** 3 * 2306.1, m, rtol=1e-5)
    with pytest.raises(ValueError):
        vr.kure_yaricaplari(m, np.array([2306.1, 0.0]))


def test_kesit_maskesi_ejektayi_hep_gosterir():
    x = np.array([[10.0, 0.0, 0.0],      # icte, x > 0 -> gizli
                  [-10.0, 0.0, 0.0],     # icte, x < 0 -> gorunur
                  [200.0, 0.0, 0.0]])    # disarida (ejekta), x > 0 -> gorunur
    assert vk.kesit_maskesi(x).tolist() == [False, True, True]


def test_ton_esleme_sinirlari():
    out = vr.ton_esle(np.array([[[0.0, 0.5, 100.0]]], np.float32))
    assert out.dtype == np.uint8 and out[0, 0, 0] == 0 and out[0, 0, 2] == 255


@pytest.mark.gpu
def test_tek_kure_derinlik_ve_isik():
    wp = pytest.importorskip("warp")
    wp.init()
    if not wp.is_cuda_available():
        pytest.skip("CUDA yok")
    g = vr.Goruntuleyici(64, 64)
    kam = vr.Kamera(konum=(10.0, 0.0, 0.0), hedef=(0.0, 0.0, 0.0), fov=30.0)
    rgb, dz, kid = g.kure(np.zeros((1, 3)), np.array([1.0]), np.ones((1, 3)), kam,
                          gunes=(1.0, 0.0, 0.0), spp=1, dolgu=0.0, golge=True)
    assert kid[32, 32] == 0 and kid[0, 0] == -1
    assert dz[32, 32] == pytest.approx(9.0, abs=0.02)      # z = 10 - r
    assert rgb[32, 32].min() > 0.9                          # karsidan tam isik
    assert dz[0, 0] > 1e29 and rgb[0, 0].max() == 0.0


@pytest.mark.gpu
def test_dilim_shepard_toplami_madde_icinde_bir():
    wp = pytest.importorskip("warp")
    wp.init()
    if not wp.is_cuda_available():
        pytest.skip("CUDA yok")
    s = 0.5
    ax = np.arange(-6, 7) * s
    x = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    n = len(x)
    g = vr.Goruntuleyici(32, 32)
    sw, c1, c2, c3 = g.dilim(x, np.full(n, 2.0 * s), np.full(n, s ** 3), np.full(n, 7.0),
                             x[:, 1], np.zeros(n), koken=(0.0, 0.0, 0.0), e1=(0.0, 1.0, 0.0),
                             e2=(0.0, 0.0, 1.0), olcek=2.0 / 32)
    assert np.all(np.abs(sw - 1.0) < 0.06)                 # kafesin ortasi: dolu
    assert np.allclose(c1, 7.0, atol=1e-4)                 # sabit alan korunur
    # dogrusal alan (y) Shepard ile ~korunur (simetrik kafes)
    u = (np.arange(32) + 0.5 - 16.0) * (2.0 / 32)
    assert np.allclose(c2, u[None, :], atol=0.02)
