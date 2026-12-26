"""FAZ 5 — **merdivenli** ensemble sürücüsü.

## Neden yeni bir sürücü

Önceki ensemble (`faz46_g4c_hazir_ensemble.py`) şokun hiç oluşmadığı
bir rejimde koştu. Ölçüldü (rapor A19): `G4-C`'nin `q2 = 0,907`'lik
korelasyonu **taban artığından** geliyordu; gerçek sinyalin `q2`'si
**`-0,33`**. Yani vekil eğitildi ama anlamsız bir gözlenebilir
üzerine.

Bu sürücü üç şeyi düzeltiyor:

| | eski | **yeni** |
|---|---|---|
| çözünürlük | tek basamak, şok yok | **merdiven** (`%45,18` sıkışma) |
| şok denetimi | yok | **ADR-0049 kapısı** — geçmeyen nokta `nan` |
| krater ölçüsü | mutlak yarıçap (taban artıklı) | Lagrange'cı yer değiştirme |

## Kaldığı yerden devam

`ensemble_kos` JSONL'i satır satır yazıyor ve tamamlanmış noktaları
atlıyor. Bir SLURM işi kesilse bile ilerleme **kaybolmaz**; iş
yeniden gönderilir ve kaldığı yerden sürer.

## Maliyet

Ölçüldü (`2026-08-31`): merdiven `N ≈ 76 700`, `t_end = 0,2 s` için
`27 429` adım -> H100'de **`~4,3 saat/nokta`**. `40` nokta seri
`~7 gün`, `20` GPU paralel **`~9 saat`**.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

from faz48_iki_asama import SAHNE, _mat  # noqa: E402

from dartrift.inference.design import (  # noqa: E402
    DART_UZAYI,
    DART_UZAYI_S3,
    DART_UZAYI_S4,
    factorial_design,
    lhs_design,
)
from dartrift.inference.ensemble import ayar_karmasi, ensemble_kos  # noqa: E402
from dartrift.inference.forward import (  # noqa: E402
    GOZLENEBILIRLER,
    ileri_kosu_merdiven,
)

#: A25/A26 ile dogrulanmis merdiven -- METRE cinsinden, DISTAN ICE.
MERDIVEN = ("48:2.8", "24:1.4", "12:0.7", "6:0.35", "3:0.175")

#: Kaba merdiven -- `Rb_R1` olcegi. Olculen: `N = 17 201`,
#: `00:05:06`/kosu. `MERDIVEN` (orta) `N = 69 886` ve `~1,2 sa`.
#: 48 kosuluk bir ayirt edilebilirlik taramasi orta olcekte
#: `58` saat, kaba olcekte `4` saat surer.
MERDIVEN_KABA = ("48:5.6", "24:2.8", "12:1.4", "6:0.7", "3:0.35")

#: INCE merdiven -- ucuncu cozunurluk seviyesi (uzman Soru 18: "ucuncu
#: nokta araya degil DAHA INCEYE"; oran 2 korunuyor). Olculen
#: (2026-09-11): `N = 487 358` (orta `69 379`, kaba `16 954`),
#: `h_min = 0,175`, kurulum `50 s` (CPU). A52 (BVH) olmadan pratik degil.
MERDIVEN_INCE = ("48:1.4", "24:0.7", "12:0.35", "6:0.175", "3:0.0875")

#: Kisayollar -- yazim hatasi riskini kaldirir.
MERDIVEN_KISAYOL = {"kaba": MERDIVEN_KABA, "orta": MERDIVEN,
                    "ince": MERDIVEN_INCE}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-lhs", type=int, default=32,
                    help="Latin hiperkup nokta sayisi (kenarlar ayrica)")
    ap.add_argument("--kenarlar", action="store_true",
                    help="tam carpanli kenar noktalarini da ekle")
    ap.add_argument("--tasarim-dosyasi", type=Path, default=None,
                    help="JSON {'theta': [[a_b, Y0, f], ...]} -- LHS YERINE "
                         "acik nokta listesi (Protokol L duyarlilik pilotu)")
    ap.add_argument("--t-end", type=float, default=0.2)
    ap.add_argument("--spacing", type=float, default=7.0)
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--root-seed", type=int, default=None)
    ap.add_argument("--matris-cekme-yok", action="store_true",
                    help="TANI KOLU (E2 sonucu): matris hedef "
                         "parcaciklarinda negatif basinci sifira kirp. "
                         "Uretim modeli DEGIL.")
    ap.add_argument("--sahne-tohum", type=int, default=None,
                    help="SAHNE gerceklemesi (blok yerlesimi, hasar) "
                         "icin ayri tohum. Verilmezse tasarim tohumu. "
                         "Protokol G gurultu tabani bunu kullanir.")
    ap.add_argument("--kademeler", nargs="+", default=None,
                    help="r:s ciftleri, ikisi de METRE. Verilmezse "
                         "uretim merdiveni. `kaba` kisayolu R1 "
                         "olcegini kurar (N = 17 201, 5 dk/nokta).")
    ap.add_argument("--alpha-av", type=float, default=1.0,
                    help="yapay viskozite dogrusal terim (uretim 1,0). "
                         "A56: bu ensemble'a hic gecmiyordu.")
    ap.add_argument("--beta-av", type=float, default=2.0,
                    help="yapay viskozite karesel terim (uretim 2,0)")
    ap.add_argument("--cfl", type=float, default=0.25,
                    help="zaman adimi carpani (uretim 0,25). Protokol J: "
                         "SABIT h'de Delta t yarilama deneyi (A72).")
    ap.add_argument("--akma-kipi", choices=("son", "ara"), default="son",
                    help="'son' eski davranis (kuvvet GERI DONDURULMEMIS "
                         "gerilmeyi gorur); 'ara' her kuvvet cagrisindan "
                         "once akma yuzeyine donus (A72)")
    ap.add_argument("--blok-uretici", choices=("v1", "v2"), default="v1",
                    help="'v1' eski (doyar, sessiz); 'v2' GERCEK hacim "
                         "kesrine ulasir ya da hata verir (A74)")
    ap.add_argument("--malzeme-kaynagi", choices=("kaba", "geometri"),
                    default="kaba",
                    help="ince parcacik malzemesi: 'kaba' ebeveynden kopya "
                         "(eski) ya da 'geometri' surekli blok alanindan (A74)")
    ap.add_argument("--komsu-arama", choices=("hash", "bvh"), default="hash",
                    help="'hash' tek kuresel yaricap (eski); 'bvh' destek "
                         "kutulu BVH + sirali CSR (A52)")
    ap.add_argument("--mermi-eos", choices=("hedef", "aluminyum"),
                    default="hedef",
                    help="'hedef' mermi hedefin Tillotson'unu kullanir "
                         "(eski); 'aluminyum' kendi EOS'u (A75)")
    ap.add_argument("--matris-cekme-siniri", type=float, default=None,
                    help="GRANULER DAL: matris cekme dayanimi T_m [Pa], "
                         "P_eff = max(P, -T_m) (uzman S1). 0 = --matris-cekme-yok")
    ap.add_argument("--mermi-h-kipi", choices=("merdiven", "kendi"),
                    default="merdiven",
                    help="'merdiven' h_mermi = 2 s_min (eski; kabada h/s~10); "
                         "'kendi' h_mermi = 2 s_mermi (uzman S5)")
    ap.add_argument("--ilk-dt-duzelt", action="store_true",
                    help="ilk dt'den ONCE degerlendir (A77): ilk dt aksi "
                         "halde temas oncesi alanlarla ~2 kat buyuk secilir")
    ap.add_argument("--carpma-sahasi", choices=("rastgele", "matris", "blok"),
                    default="rastgele",
                    help="Protokol L sonucu: 'matris' carpma noktasinin "
                         "--saha-yaricapi kuresinde blok YOK; 'blok' carpma "
                         "noktasi gomulu bir blogun icinde (v2 ister)")
    ap.add_argument("--saha-yaricapi", type=float, default=3.0)
    ap.add_argument("--saha-blok-yaricapi", type=float, default=4.0)
    ap.add_argument("--blok-rmin", type=float, default=None,
                    help="blok yaricapi alt siniri [m] (SAHNE: 14)")
    ap.add_argument("--blok-rmax", type=float, default=None,
                    help="blok yaricapi ust siniri [m] (SAHNE: 42)")
    ap.add_argument("--sok-kapisi-kapali", action="store_true",
                    help="TANI AMACLI: ADR-0049 kapisini kapat")
    ap.add_argument("--uzay-s4", action="store_true",
                   help="ADR-0053 KABUL + PROTOKOL-DO olcumu: Y0 onseli "
                        "[1e0, 1e5] Pa olan DART_UZAYI_S4. Uretim havuzu "
                        "BUNU kullanir (PROTOKOL-HAVUZ S3.1).")
    ap.add_argument("--eski-uzay", action="store_true",
                    help="ADR-0044 ONCESI DART_UZAYI kullan "
                         "(yalnizca gerileme/karsilastirma; sonuc S3 "
                         "onseli sayilmaz)")
    # DILIM (rapor A31): alti gorev ayni anda baslayip BOS dosya
    # gordu ve hepsi i = 0'dan basladi -- 108 GPU-saat harcanip 18
    # saatlik is elde edildi (%83 israf). `ensemble_kos`'un kaldigi
    # yerden devami SIRALI kesinti icin dogru, ESZAMANLI gorevler icin
    # degil. Care: paylasim yerine BOLUSUM.
    ap.add_argument("--dilim", default=None,
                    help="'i/n' -- bu gorev tasarimin i. dilimini kossun "
                         "(A31; eszamanli gorevlerde ZORUNLU)")
    ap.add_argument("--out", required=True, help="JSONL yolu")
    ap.add_argument("--dayanim-kesme", action="store_true",
                    help="A80: u >= u_iv ya da rho*alpha/rho0 < 0,5 olan parcacikta "
                         "S = 0 (buharlasmis/dagilmis madde kayma gerilmesi "
                         "tasimaz). Varsayilan KAPALI (bit-ayni).")
    ap.add_argument("--yogunluk-tabani", action="store_true",
                    help="A83: sureklilik yogunlugu rho >= 0,01 rho0/alpha "
                         "(bosluga dagilan madde). Varsayilan KAPALI.")
    # PROTOKOL U -- model yeterliligi taramasi (kesif). Varsayilanlar
    # verilmezse malzeme ve sahne AYNEN (bit-ayni); verilenler ozet.json'a
    # ve fizik_ozeti'ne (repr(material), sahne_taban) girer.
    ap.add_argument("--mu-f", type=float, default=None,
                    help="U: Lundborg ic surtunme katsayisi (uretim 0,6)")
    ap.add_argument("--porozite-pe", type=float, default=None,
                    help="U: P-alpha elastik esik Pe [Pa] (uretim 1e6)")
    ap.add_argument("--porozite-ps", type=float, default=None,
                    help="U: P-alpha tam ezilme Ps [Pa] (uretim 1e8)")
    ap.add_argument("--yigin-yogunlugu", type=float, default=None,
                    help="U: hedef yigin yogunlugu [kg/m3] (SAHNE 1800)")
    ap.add_argument("--yercekimi", action="store_true",
                    help="V adayi: oz-yercekimi ACIK (uretim KAPALI; ADR-0028 maliyet, "
                         "~15,7x yavas). Malzeme repr'i fizik_ozeti'ne girer.")
    ap.add_argument("--hasar", action="store_true",
                    help="V adayi: Grady-Kipp hasar ACIK (uretim KAPALI; "
                         "configs/p3_dimorphos.yaml acik diyor, ADR-0027)")
    ap.add_argument("--onsel-disi-izin", action="store_true",
                    help="U: tasarim dosyasi onsel sinirlarinin disinda olabilir "
                         "(ozet.json'a onsel_disi=true yazilir; CIKARIM VERISI DEGIL)")
    ap.add_argument("--patlama-tanisi", type=Path, default=None,
                    help="A80: her 25 adimda sonluluk; ilk bozulmada tani "
                         "(patlama_tani.json + npz) bu dizine yazilir. "
                         "Fizige dokunmaz; yalniz tani kosulari icin.")
    # VIDEO (2026-12-26): ara an kareleri. Gozlemci yalniz OKUR (A80
    # sozlesmesi) -> fizik ayni; bu iki bayrak KOSU KIMLIGINE GIRMEZ
    # (asagida) ki video kosusu uretim kosusuyla ayni kimligi tasisin.
    ap.add_argument("--video-anlik", type=Path, default=None,
                    help="VIDEO: planlanan anlarda parcacik durumu bu dizine "
                         "(her theta icin alt dizin) yazilir; "
                         "dartrift.video_anlik. Fizige dokunmaz.")
    ap.add_argument("--video-plan", default="saniye",
                    choices=("saniye", "sinematik"),
                    help="VIDEO kare plani (dartrift.anlik_plan): 'saniye' = "
                         "2e-5-1 s log 300 + 1-60 s her 0,2 s + 60-600 s her 1 s")
    # ---------------- ADR-0050 literatur paketi (varsayilan KAPALI) -------
    g = ap.add_argument_group(
        "ADR-0050 literatur paketi",
        "Raducan & Jutzi 2022 / Raducan 2024 / Owen 2022 -- "
        "docs/LITERATUR-DART-SIMULASYONLARI.md S8")
    g.add_argument("--gec-evre-t", type=float, default=None,
                   help="gec evre gecis ani [s]; --gec-evre-A ile birlikte")
    g.add_argument("--gec-evre-A", type=float, default=None,
                   help="gec evre hacim modulu [Pa] (L1 ~1e5, L3 ~2,7e4)")
    g.add_argument("--gec-evre-gerilme-olcekleme-yok", action="store_true",
                   help="gecerken deviatorik S OLCEKLENMEZ (karsilastirma kolu)")
    g.add_argument("--gec-evre-alpha-av", type=float, default=None,
                   help="A98: gecisten SONRA yapay viskozite dogrusal katsayisi "
                        "(verilmezse --alpha-av aynen kalir)")
    g.add_argument("--gec-evre-beta-av", type=float, default=None,
                   help="A98: gecisten SONRA yapay viskozite karesel katsayisi")
    g.add_argument("--gec-evre-duzeltilmis-sureklilik", action="store_true",
                   help="A101: gecisten SONRA yogunluk -rho tr(L) ile "
                        "(serbest yuzeyde tam hacim degisimi)")
    g.add_argument("--h-orani", type=float, default=None,
                   help="keskin cekirdek: h = ORAN * s_yerel (varsayilan 2; "
                        "verilmezse bit-ayni). Sonuc h'ye mi N'ye mi bagli "
                        "(COZUNURLUK-DENETIMI 8.3)")
    g.add_argument("--av-tanisi-her", type=int, default=0,
                   help="A98 TANI: her N adimda AV gucu/ivme payi (0 = kapali)")
    g.add_argument("--dondurma-k", type=float, default=None,
                   help="r > k*R ve v_r > v_esc parcaciklari dondur (ADR-0050)")
    g.add_argument("--dondurma-her", type=int, default=200,
                   help="dondurma denetimi kac adimda bir (varsayilan 200)")
    g.add_argument("--impuls-log", action="store_true",
                   help="beta(t) ornekleme zamanlari LOGARITMIK (uzun kosu)")
    g.add_argument("--beta-km", action="store_true",
                   help="son durumda beta'yi kutle merkezi yoluyla da hesapla "
                        "+ ejekta koni acisi (L1, L17)")
    g.add_argument("--gerinim-yumusama-eps", type=float, default=None,
                   help="gerinimle kohezyon kaybi esigi eps_c (L1: 1,0); "
                        "verilmezse KAPALI")
    g.add_argument("--gerinim-yumusama-bicim", choices=("dogrusal", "basamak"),
                   default="dogrusal", help="kohezyon kaybi bicimi")
    g.add_argument("--adim-bildir", type=int, default=0,
                   help="her N adimda bir t/dt/gecis/donmus yaz (uzun kosu; "
                        "0 = kapali)")
    g.add_argument("--azami-adim", type=int, default=None,
                   help="ileri modelin adim ust siniri (varsayilan 400000)")
    g.add_argument("--hedef-yaricapi", type=float, default=None,
                   help="kure hedef yaricapi [m] (SAHNE 82)")
    g.add_argument("--hedef-yari-eksenler", type=float, nargs=3, default=None,
                   metavar=("A", "B", "C"),
                   help="BASIK ELIPSOIT hedef yari eksenleri [m] "
                        "(L2 Dimorphos: 88.5 87 58); kacis olcutu de elipsoit olur")
    g.add_argument("--carpma-acisi", type=float, default=None,
                   help="yuzey normalinden sapma [derece] (DART ~17, L20)")
    g.add_argument("--carpma-azimut", type=float, default=None,
                   help="egik carpmada tegetsel yon [derece]")
    g.add_argument("--nisan", type=float, nargs=3, default=None,
                   metavar=("X", "Y", "Z"),
                   help="carpma noktasini belirleyen nisan yonu (varsayilan 0 0 1)")
    g.add_argument("--istege-bagli-gozlemli", nargs="*", default=(),
                   metavar="AD",
                   help="ADR-0055/A114: olculemeyen bu gozlemliler `nan` olur "
                        "ve KAYIT DUSMEZ (ornek: krater_derinlik). Bos "
                        "birakilirsa eski davranis: tek `nan` butun kaydi "
                        "dusurur. Uretim havuzu `krater_derinlik` verir.")
    g.add_argument("--mermi-uc-kure", action="store_true",
                   help="DART uc kure mermisi (%%88 govde + 2 x %%6 panel, "
                        "2,215 m); kure mermi beta'yi %%10-20 fazla veriyor (L9)")
    g.add_argument("--mermi-yuvarlanma", type=float, default=0.0,
                   help="uc kure diziliminin gelis ekseni etrafinda donusu [derece]")
    g.add_argument("--mermi-kutlesi", type=float, default=None,
                   help="mermi kutlesi [kg] (DART 579,4; L1 kiyasi 500)")
    g.add_argument("--mermi-hizi", type=float, default=None,
                   help="mermi hizi [m/s] (DART 6144,9; L1 kiyasi 6000)")
    g.add_argument("--mermi-yogunlugu", type=float, default=None,
                   help="mermi yogunlugu [kg/m3] (L1 kiyasi 1000)")
    g.add_argument("--mermi-parcacik", type=int, default=None,
                   help="A98: istenen mermi parcacik sayisi (SAHNE 800); "
                        "mermi cozunurlugu sinamasi")
    g.add_argument("--mermi-aralik-orani", type=float, default=None,
                   help="A100: mermi araligi = en ince hedef araligi / ORAN; "
                        "parcacik sayisi merdivenden turetilir (oz-benzer "
                        "temas; P1 kaba/800 icin ~3,65). --mermi-parcacik "
                        "ile birlikte verilemez")
    g.add_argument("--model-sinifi", default=None, choices=("M0", "M1"),
                   help="M0 homojen (bloksuz, L1 kiyasi), M1 bloklu (uretim)")
    g.add_argument("--blok-kesri", type=float, default=None,
                   help="sahne tabaninda f_boulder. DIKKAT: tasarimdaki "
                        "theta[2] bunu EZER (sahne_parametreleri). Homojen "
                        "kiyas kolu icin --model-sinifi M0 kullanin: M0 dalinda "
                        "blok uretilmez ve f_boulder yoksayilir.")
    a = ap.parse_args()

    kok = int(SAHNE["root_seed"]) if a.root_seed is None else a.root_seed
    # A57: TASARIM tohumu ile SAHNE tohumu AYRI olmali.
    #
    # Tek tohum ikisini birden suruyordu: `lhs_design(..., root_seed=kok)`
    # VE `sahne_taban={**SAHNE, "root_seed": kok}`. Protokol G ayni 24
    # noktayi IKI gerceklemeyle kosup gurultu tabanini olcuyor; tek
    # tohumla ikinci kol FARKLI theta'lar orneklerdi ve `ayirt_raporu`
    # hicbir eslesme bulamazdi (F = nan). Kampanya cope giderdi.
    #
    # Varsayilan DEGISMIYOR: verilmezse sahne tohumu tasarim tohumudur.
    sahne_kok = kok if a.sahne_tohum is None else int(a.sahne_tohum)
    # UZAY SECIMI -- ADR-0044 (KABUL EDILDI) varsayilani S3'tur.
    # Onceki surumde burada kosulsuz `DART_UZAYI` yaziliydi ve is 1539871
    # (K5 pilot) onunla kostu: 19/24 nokta S3'un gerekceli `1,30` sinirinin
    # DISINDA kaldi. Noktalar fiziken kurulabilir cikti (24/24, matris
    # gozenekligi %17,6-52,7, hicbiri %67 esigini asmiyor) -- yani sonuc
    # cop degil, ama kullanilan ONSEL kabul edilmis onsel DEGIL.
    if a.eski_uzay and a.uzay_s4:
        raise SystemExit("--eski-uzay ve --uzay-s4 birlikte verilemez")
    UZAY = (DART_UZAYI if a.eski_uzay
            else DART_UZAYI_S4 if a.uzay_s4 else DART_UZAYI_S3)
    onsel_disi = False
    if a.eski_uzay:
        print("  ! TERK EDILMIS UZAY (ADR-0044): sonuc S3 onseli SAYILMAZ",
              flush=True)
    if a.tasarim_dosyasi is not None:
        # ACIK TASARIM (Protokol L): noktalar dosyadan, LHS kullanilmaz.
        # Uzay sinirlari yine denetlenir -- onsel disi nokta sessizce
        # kosulmasin.
        tasarim = np.atleast_2d(np.asarray(
            json.loads(a.tasarim_dosyasi.read_text(encoding="utf-8"))["theta"],
            dtype=np.float64))
        lo, hi = np.asarray(UZAY.lo, float), np.asarray(UZAY.hi, float)
        if tasarim.shape[1] != 3:
            raise SystemExit(f"tasarim dosyasi 3 sutun olmali: {tasarim.shape}")
        onsel_disi = bool(np.any(tasarim < lo) or np.any(tasarim > hi))
        if onsel_disi and not a.onsel_disi_izin:
            raise SystemExit(f"tasarim dosyasi onsel sinirlarinin disinda: "
                             f"{tasarim.tolist()} (lo={lo}, hi={hi})")
        if onsel_disi:
            print("  ! ONSEL DISI TASARIM (Protokol U, kesif): cikarim verisi DEGIL",
                  flush=True)
    else:
        tasarim = lhs_design(UZAY, a.n_lhs, root_seed=kok)
    if a.kenarlar:
        tasarim = np.vstack([factorial_design(UZAY, levels=2), tasarim])

    tam_n = len(tasarim)
    dilim_bilgi = "yok (TEK gorev)"
    if a.dilim:
        i_s, n_s = (int(v) for v in a.dilim.split("/"))
        if not (0 <= i_s < n_s):
            raise SystemExit(f"--dilim 'i/n' ve 0 <= i < n olmali, "
                             f"{a.dilim!r} geldi")
        secim = np.arange(tam_n) % n_s == i_s
        tasarim = tasarim[secim]
        dilim_bilgi = f"{i_s}/{n_s}  ({len(tasarim)}/{tam_n} nokta)"
        if len(tasarim) == 0:
            raise SystemExit(f"dilim {a.dilim} bos -- n cok buyuk")

    # `kaba` kisayolu -- yazim hatasi riskini kaldirir.
    if a.kademeler is None:
        merdiven = MERDIVEN
    elif len(a.kademeler) == 1 and a.kademeler[0] in MERDIVEN_KISAYOL:
        merdiven = MERDIVEN_KISAYOL[a.kademeler[0]]
    else:
        merdiven = tuple(a.kademeler)

    print("=" * 78, flush=True)
    print("FAZ 5 — MERDIVENLI ENSEMBLE", flush=True)
    print("=" * 78, flush=True)
    print(f"  uzay        : {UZAY.names}"
          f"{'  [TERK EDILMIS]' if a.eski_uzay else ''}"
          f"{'  [S4: ADR-0053 KABUL]' if a.uzay_s4 else ''}", flush=True)
    print(f"  Y0 araligi  : {UZAY.lo[1]:.3g} - {UZAY.hi[1]:.3g} Pa", flush=True)
    print(f"  nokta       : {len(tasarim)}  (lhs {a.n_lhs}"
          f"{' + kenarlar' if a.kenarlar else ''})", flush=True)
    print(f"  dilim       : {dilim_bilgi}", flush=True)
    print(f"  merdiven    : {' '.join(merdiven)}  (metre)", flush=True)
    print(f"  t_end       : {a.t_end} s", flush=True)
    print(f"  cfl         : {a.cfl}  (uretim 0,25)", flush=True)
    print(f"  akma kipi   : {a.akma_kipi}", flush=True)
    if a.h_orani is not None:
        print(f"  h/s         : {a.h_orani}  (keskin cekirdek; varsayilan 2)",
              flush=True)
    # A74: sahne tabani -- varsayilanlar verilmezse SAHNE AYNEN kalir
    # (bit-ayni); verilen her alan `_fizik_ozeti`ne sahne_taban
    # uzerinden girer.
    sahne_ek = {}
    if a.yigin_yogunlugu is not None:
        sahne_ek["bulk_density"] = float(a.yigin_yogunlugu)
    # ADR-0050: hedef sekli / mermi geometrisi / carpma acisi
    if a.hedef_yaricapi is not None:
        sahne_ek["radius"] = float(a.hedef_yaricapi)
    if a.hedef_yari_eksenler is not None:
        sahne_ek["shape"] = "ellipsoid"
        sahne_ek["semi_axes"] = [float(t) for t in a.hedef_yari_eksenler]
        sahne_ek["radius"] = None
    if a.carpma_acisi is not None:
        sahne_ek["angle_deg"] = float(a.carpma_acisi)
    if a.carpma_azimut is not None:
        sahne_ek["azimuth_deg"] = float(a.carpma_azimut)
    if a.nisan is not None:
        sahne_ek["aim"] = [float(t) for t in a.nisan]
    if a.mermi_uc_kure:
        from dartrift.setup.impactor import DART_UC_KURE

        sahne_ek["mermi_kureleri"] = list(DART_UC_KURE)
        sahne_ek["mermi_yuvarlanma_deg"] = float(a.mermi_yuvarlanma)
    if a.mermi_kutlesi is not None:
        sahne_ek["impactor_mass"] = float(a.mermi_kutlesi)
    if a.mermi_hizi is not None:
        sahne_ek["impactor_speed"] = float(a.mermi_hizi)
    if a.mermi_yogunlugu is not None:
        sahne_ek["impactor_density"] = float(a.mermi_yogunlugu)
    if a.mermi_parcacik is not None:
        if a.mermi_parcacik < 8:
            raise SystemExit("--mermi-parcacik >= 8 olmali")
        sahne_ek["n_impactor"] = int(a.mermi_parcacik)
    if a.mermi_aralik_orani is not None:
        # A100: mermi merdivenle birlikte incelir (oz-benzer temas bolgesi).
        if a.mermi_parcacik is not None:
            raise SystemExit("--mermi-parcacik ve --mermi-aralik-orani "
                             "birlikte verilemez")
        import inspect

        from dartrift.setup.impactor import eslesik_mermi_sayisi
        from dartrift.setup.refine import kademe_ayristir
        from dartrift.setup.scene import build_scene as _bs

        _var = inspect.signature(_bs).parameters
        _taban = {**SAHNE, **sahne_ek}
        _kutle = float(_taban.get("impactor_mass",
                                  _var["impactor_mass"].default))
        _yog = float(_taban.get("impactor_density",
                                _var["impactor_density"].default))
        _s_min = min(float(a.spacing) / lam for _, lam in
                     kademe_ayristir(merdiven, float(a.spacing)))
        sahne_ek["n_impactor"] = eslesik_mermi_sayisi(
            _s_min, mass=_kutle, density=_yog, oran=float(a.mermi_aralik_orani))
        print(f"  mermi (A100): s_hedef_min={_s_min:g} m  oran="
              f"{a.mermi_aralik_orani:g}  -> n_impactor="
              f"{sahne_ek['n_impactor']}", flush=True)
    if a.model_sinifi is not None:
        sahne_ek["model_class"] = a.model_sinifi
    if a.blok_kesri is not None:
        sahne_ek["f_boulder"] = float(a.blok_kesri)
    # PROTOKOL U: malzeme bir kez kurulur; degisiklik yoksa _mat() AYNEN.
    import dataclasses as _dc

    MALZEME = _mat()
    malzeme_ek = {}
    if a.mu_f is not None:
        MALZEME = _dc.replace(MALZEME, strength=_dc.replace(MALZEME.strength, mu_f=float(a.mu_f)))
        malzeme_ek["mu_f"] = float(a.mu_f)
    if a.porozite_pe is not None or a.porozite_ps is not None:
        _pe = MALZEME.porosity.Pe if a.porozite_pe is None else float(a.porozite_pe)
        _ps = MALZEME.porosity.Ps if a.porozite_ps is None else float(a.porozite_ps)
        if not (0 < _pe < _ps):
            raise SystemExit(f"0 < Pe < Ps olmali: Pe={_pe}, Ps={_ps}")
        MALZEME = _dc.replace(MALZEME, porosity=_dc.replace(MALZEME.porosity, Pe=_pe, Ps=_ps))
        malzeme_ek.update(Pe=_pe, Ps=_ps)
    if a.yercekimi:
        MALZEME = _dc.replace(MALZEME, gravity=_dc.replace(MALZEME.gravity, enabled=True))
        malzeme_ek["yercekimi"] = True
    if a.hasar:
        MALZEME = _dc.replace(MALZEME, damage=_dc.replace(MALZEME.damage, enabled=True))
        malzeme_ek["hasar"] = True
    if malzeme_ek:
        print(f"  malzeme ek  : {malzeme_ek}  (Protokol U/V)", flush=True)
    if a.blok_uretici != "v1":
        sahne_ek["blok_uretici"] = a.blok_uretici
    if a.carpma_sahasi != "rastgele":
        sahne_ek["carpma_sahasi"] = a.carpma_sahasi
        sahne_ek["saha_yaricapi"] = float(a.saha_yaricapi)
        sahne_ek["saha_blok_yaricapi"] = float(a.saha_blok_yaricapi)
    if a.blok_rmin is not None:
        sahne_ek["r_min"] = float(a.blok_rmin)
    if a.blok_rmax is not None:
        sahne_ek["r_max"] = float(a.blok_rmax)
    print(f"  blok alani  : uretici={a.blok_uretici}  malzeme={a.malzeme_kaynagi}"
          f"  {sahne_ek or '(SAHNE varsayilani)'}", flush=True)
    print(f"  sok kapisi  : {'KAPALI (TANI)' if a.sok_kapisi_kapali else 'ACIK'}",
          flush=True)
    print(f"  gozlenebilir: {GOZLENEBILIRLER}", flush=True)
    print(f"  root_seed   : {kok}  (tasarim)", flush=True)
    print(f"  sahne_tohum : {sahne_kok}  (gerceklem)", flush=True)

    t0 = time.perf_counter()

    def _ilerleme(i, n, mesaj):
        print(f"    [{i + 1:>3}/{n}] {mesaj}  "
              f"({time.perf_counter() - t0:.0f} s)", flush=True)

    yol = Path(a.out)
    if a.dilim:
        yol = yol.with_suffix(f".dilim{a.dilim.replace('/', '_')}.jsonl")

    # ADR-0050 kosu ayarlari
    gec_evre = None
    if (a.gec_evre_t is None) != (a.gec_evre_A is None):
        raise SystemExit("--gec-evre-t ve --gec-evre-A birlikte verilmeli")
    if a.gec_evre_t is not None:
        gec_evre = {"t_gecis": float(a.gec_evre_t), "A": float(a.gec_evre_A),
                    "gerilme_olcekle": not a.gec_evre_gerilme_olcekleme_yok}
        # A98: yalniz VERILDIYSE eklenir -> fizik ozeti eski kosularla AYNI.
        if a.gec_evre_alpha_av is not None:
            gec_evre["alpha_av"] = float(a.gec_evre_alpha_av)
        if a.gec_evre_beta_av is not None:
            gec_evre["beta_av"] = float(a.gec_evre_beta_av)
        # A101: yalniz VERILDIYSE eklenir (fizik ozeti eski kosularla AYNI).
        if a.gec_evre_duzeltilmis_sureklilik:
            gec_evre["duzeltilmis_sureklilik"] = True
    elif a.gec_evre_alpha_av is not None or a.gec_evre_beta_av is not None:
        raise SystemExit("--gec-evre-alpha/beta-av gec evre (--gec-evre-t) ister")
    elif a.gec_evre_duzeltilmis_sureklilik:
        raise SystemExit("--gec-evre-duzeltilmis-sureklilik gec evre "
                         "(--gec-evre-t) ister")
    dondurma = (None if a.dondurma_k is None
                else {"k_uzak": float(a.dondurma_k),
                      "her_adim": int(a.dondurma_her)})
    if gec_evre or dondurma or a.beta_km or a.impuls_log:
        print(f"  ADR-0050    : gec_evre={gec_evre}  dondurma={dondurma}  "
              f"beta_km={a.beta_km}  impuls={'log' if a.impuls_log else 'dogrusal'}",
              flush=True)

    # A114 / ADR-0055 (KABUL EDILDI 2026-10-05): istege bagli gozlemliler.
    # `--istege-bagli-gozlemli krater_derinlik` verilirse krater cikaricisinin
    # (hakli) reddi YALNIZ o bileseni `nan` yapar; `beta` ve ejekta kesri
    # yasar. Bos birakilirsa ESKI davranis: tek `nan` butun kaydi dusurur.
    # Olculdu (KAYIT-074): DART sahnesinin uc kosusundan IKISI boyle dustu.
    _ISTEGE_BAGLI = tuple(str(t) for t in (a.istege_bagli_gozlemli or ()))
    _bilinmeyen = set(_ISTEGE_BAGLI) - set(GOZLENEBILIRLER)
    if _bilinmeyen:
        raise SystemExit(f"bilinmeyen gozlemli: {sorted(_bilinmeyen)}; "
                         f"gecerli adlar {GOZLENEBILIRLER}")
    _NAN_IZINLI = tuple(i for i, ad in enumerate(GOZLENEBILIRLER)
                        if ad in _ISTEGE_BAGLI)
    _ZORUNLU = [i for i in range(len(GOZLENEBILIRLER)) if i not in _NAN_IZINLI]
    if _ISTEGE_BAGLI:
        print(f"  ADR-0055    : istege bagli gozlemli {_ISTEGE_BAGLI} "
              f"(dizin {_NAN_IZINLI}) -- bunlarda `nan` kaydi DUSURMEZ",
              flush=True)

    def _ileri(theta):
        gozlemci = None
        if a.patlama_tanisi is not None:
            from dartrift.inference.patlama_tanisi import PatlamaGozlemcisi

            gozlemci = PatlamaGozlemcisi(a.patlama_tanisi)
        if a.video_anlik is not None:
            # VIDEO: her theta kendi alt dizinine; patlama tanisi da
            # isteniyorsa ikisi SIRAYLA cagrilir (ikisi de yalniz okur).
            from dartrift.video_anlik import (
                VideoAnlikGozlemcisi,
                theta_dizin_adi,
                video_plani_zamanlari,
            )

            _vg = VideoAnlikGozlemcisi(
                a.video_anlik / theta_dizin_adi(theta),
                video_plani_zamanlari(a.video_plan, float(a.t_end)),
                bilgi={"theta": [float(t) for t in np.ravel(theta)],
                       "plan": a.video_plan, "t_end": float(a.t_end),
                       "surum": surum, "spacing": float(a.spacing),
                       "merdiven": list(merdiven),
                       "sahne_tohum": int(sahne_kok)})
            if gozlemci is None:
                gozlemci = _vg
            else:
                _pg = gozlemci

                def gozlemci(adim, t, dt, sol, _pg=_pg, _vg=_vg):
                    _pg(adim, t, dt, sol)
                    _vg(adim, t, dt, sol)
        y = ileri_kosu_merdiven(
            np.atleast_2d(theta), material=MALZEME, device=a.device,
            t_end=a.t_end, kademeler=merdiven, spacing=a.spacing,
            # A46: `None` gecince `build_scene` VARSAYILANI `M0` oluyor ve
            # `M0` dalinda `boulders = None` -- yani `f_boulder` ve
            # `boulder_alpha0` SESSIZCE yoksayiliyordu. Uc cikarim
            # ekseninden IKISI sahneye hic ulasmiyordu. `SAHNE`'nin
            # kendisi `model_class = 'M1'` tasiyor; gonderilmiyordu.
            sahne_taban={**SAHNE, "root_seed": sahne_kok, **sahne_ek},
            sok_yargisi=not a.sok_kapisi_kapali,
            durum_dizini=yol.with_suffix(".durumlar"),
            surum=surum, alpha_av=a.alpha_av, beta_av=a.beta_av,
            matris_cekme_yok=a.matris_cekme_yok,
            cfl=a.cfl, akma_kipi=a.akma_kipi,
            malzeme_kaynagi=a.malzeme_kaynagi,
            komsu_arama=a.komsu_arama, mermi_eos=a.mermi_eos,
            ilk_degerlendirme=a.ilk_dt_duzelt,
            matris_cekme_siniri=a.matris_cekme_siniri,
            mermi_h_kipi=a.mermi_h_kipi, adim_gozlemcisi=gozlemci,
            dayanim_kesme=a.dayanim_kesme, yogunluk_tabani=a.yogunluk_tabani,
            gec_evre=gec_evre, dondurma=dondurma, beta_km=a.beta_km,
            adim_bildir=int(a.adim_bildir),
            gerinim_yumusama=(None if a.gerinim_yumusama_eps is None else
                              {"eps_c": float(a.gerinim_yumusama_eps),
                               "bicim": a.gerinim_yumusama_bicim}),
            impuls_zaman="log" if a.impuls_log else "dogrusal",
            av_tanisi_her=int(a.av_tanisi_her),
            **({"h_orani": float(a.h_orani)} if a.h_orani is not None else {}),
            istege_bagli=_ISTEGE_BAGLI,
            **({"azami_adim": int(a.azami_adim)} if a.azami_adim else {}))[0]
        # A114/ADR-0055: ZORUNLU bilesenler sonlu olmali; istege bagli
        # olanlarda `nan` serbest (kayit dusmez).
        if not np.all(np.isfinite(y[_ZORUNLU])):
            raise RuntimeError(f"nokta okunamadi (zorunlu bilesen): {y}")
        return y

    # AYRI DOSYA (A31'in ikinci yuzu): ayni dosyaya eszamanli EKLEME
    # satir bozabilir. Dilimler sonradan birlestirilir. `yol` yukarida
    # tanimli cunku `_ileri` durum dizinini ondan tureti yor.
    # KOD SURUMU (rapor A40). 'Dosya var' ile 'gecerli bilimsel veri
    # var' ayni sey degil: L1 bir kez 47 saniyede COMPLETED donup
    # HICBIR SEY kosmadi cunku devam mantigi iki gun eski kodla ve
    # provenance kaydi olmadan uretilmis satirlari 'tamam' saydi.
    # Artik surumu uysmayan satir GECERSIZ ve o nokta yeniden kosulur.
    surum = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True,
        text=True, check=False).stdout.strip() or None
    print(f"  kod surumu  : {surum or 'BILINMIYOR'}", flush=True)
    # Kod sürümü tek başına yeterli değil: aynı commit ve tasarım tohumu
    # farklı sahne tohumu, merdiven, CFL veya geç evre ayarıyla koşabilir.
    # Noktanın theta'sı ayrıca ensemble sürücüsünde satır başına sınanır.
    # VIDEO bayraklari (`video_*`) kimlige GIRMEZ: gozlemci yalniz okur,
    # fizik ayni. Boylece video bayragi olmayan kosularin kimligi de
    # bayrak eklenmeden onceki haliyle BIT-AYNI kalir.
    kosu_kimligi = ayar_karmasi({
        "args": {k: str(v) if isinstance(v, Path) else v
                 for k, v in vars(a).items() if not k.startswith("video_")},
        "sahne": {**SAHNE, "root_seed": sahne_kok, **sahne_ek},
        "malzeme": _dc.asdict(MALZEME),
        "merdiven": merdiven,
        "uzay": {"names": UZAY.names, "lo": UZAY.lo,
                 "hi": UZAY.hi, "log": UZAY.log},
        "gozlenebilirler": GOZLENEBILIRLER,
        "surum": surum,
    })
    durum = ensemble_kos(tasarim, _ileri, yol, root_seed=kok,
                         nan_izinli=_NAN_IZINLI,
                         ilerleme=_ilerleme, surum=surum,
                         kosu_kimligi=kosu_kimligi)
    print(chr(10) + f"  tamamlanan : {durum.tamamlanan}/{durum.toplam}", flush=True)
    print(f"  dusen      : {durum.dusen}   atlanan: {durum.atlanan}", flush=True)
    if durum.bozuk_satir:
        print(f"  BOZUK SATIR: {durum.bozuk_satir} -- kesinti aninda "
              f"yarim yazilmis; o noktalar yeniden kosuldu", flush=True)
    print(f"  duvar      : {time.perf_counter() - t0:.0f} s", flush=True)
    ozet = yol.with_suffix(".ozet.json")
    ozet.write_text(json.dumps({
        "n_nokta": int(durum.toplam), "n_tamam": int(durum.tamamlanan),
        "n_dusen": int(durum.dusen), "n_atlanan": int(durum.atlanan),
        "n_bozuk_satir": int(durum.bozuk_satir),
        "merdiven": list(merdiven),
        "t_end": a.t_end, "spacing": a.spacing, "root_seed": kok,
        "sahne_tohum": sahne_kok,
        "sok_kapisi": not a.sok_kapisi_kapali, "dilim": a.dilim,
        "cfl": a.cfl, "akma_kipi": a.akma_kipi,
        "blok_uretici": a.blok_uretici, "malzeme_kaynagi": a.malzeme_kaynagi,
        "komsu_arama": a.komsu_arama, "mermi_eos": a.mermi_eos,
        "ilk_dt_duzelt": a.ilk_dt_duzelt,
        "matris_cekme_siniri": a.matris_cekme_siniri,
        "mermi_h_kipi": a.mermi_h_kipi,
        "dayanim_kesme": bool(a.dayanim_kesme),
        "yogunluk_tabani": bool(a.yogunluk_tabani),
        "sahne_ek": sahne_ek,
        "malzeme_ek": malzeme_ek,
        "gec_evre": gec_evre,
        "dondurma": dondurma,
        "beta_km": bool(a.beta_km),
        "impuls_zaman": "log" if a.impuls_log else "dogrusal",
        "adim_bildir": int(a.adim_bildir),
        "av_tanisi_her": int(a.av_tanisi_her),
        "mermi_aralik_orani": a.mermi_aralik_orani,
        "h_orani": a.h_orani,
        "gerinim_yumusama": (None if a.gerinim_yumusama_eps is None else
                             {"eps_c": float(a.gerinim_yumusama_eps),
                              "bicim": a.gerinim_yumusama_bicim}),
        "azami_adim": a.azami_adim,
        "onsel_disi": bool(a.tasarim_dosyasi is not None and onsel_disi),
        "surum": surum,
        "kosu_kimligi": kosu_kimligi,
        "n_tasarim_tam": int(tam_n),
        "gozlenebilirler": list(GOZLENEBILIRLER),
        "duvar_s": time.perf_counter() - t0,
        **({"video_anlik": str(a.video_anlik), "video_plan": a.video_plan}
           if a.video_anlik is not None else {}),
    }, indent=2), encoding="utf-8")
    print(f"\nyazildi: {a.out}  ve  {ozet}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
