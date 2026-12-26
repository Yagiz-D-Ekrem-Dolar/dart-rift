# VIDEO-SONUC — Çarpmanın ilk 600 saniyesi: benzetim parçacıklarından GPU videosu

**Tarih:** 2026-12-26 · **GPU:** 15,5 GPU-saat (H100/H200; 14,9 benzetim + 0,6 görüntüleme)
**Protokol:** [`PROTOKOL-VIDEO.md`](PROTOKOL-VIDEO.md) (koşulardan önce kilitli; §7 NOTLAR)
**Neden defterde değil:** `docs/defter/README.md` dizininde kullanıcının commit'lenmemiş
değişiklikleri var; `test_defter_index` her KAYIT'ın dizinde olmasını istiyor. Dizine
dokunmamak için kayıt protokolün yanında; deftere taşınması kullanıcının kararı.
**Kod:** `scripts/video_render.py`, `scripts/video_kurgu.py`, `src/dartrift/video_anlik.py`;
iş betikleri `truba/is_VIDEO.slurm`, `is_VIDEO_RENDER.slurm`, `is_VIDEO_BIRLESTIR.slurm`
**Bilim sonucu değildir:** kilitli yargıları (KAYIT-076, rapor) değiştirmez.

---

## 1. İstek

Kullanıcı (2026-12-26): çarpmayı saniye saniye anlatan, çok kaliteli ve
bilimsel bir MP4. Görüntü TRUBA'da, benzetim motoru üzerinde GPU ile
üretilecek; **elle çizim yok**. "ASAP". GPU sınırı kural 2 (≤ 20) aynen
uygulandı; en çok 7 GPU koştu, 5'i bağımlılıkla bekledi.

## 2. Yöntem

1. **Benzetim.** Raporun 96 koşusuyla birebir sahne ve fizik (7,0 m dış /
   0,35 m iç aralık, üç küreli mermi, 17°, öz-kütleçekimi, 1 s'de geç evre,
   600 s). Üç nokta: `CD_kip` (KAYIT-100'ün en olası iç yapısı), arşivdeki
   **Kayıt 0** ve **Kayıt 77** (rapor Tablo 6). Gözlemci
   (`VideoAnlikGozlemcisi`) yalnız okur ve 1135 an yazar: `2e-5–1 s`
   logaritmik 300, `1–60 s` her 0,2 s, `60–600 s` her 1 s.
2. **Görüntüleyici** (`video_render.py`, NVIDIA Warp): her parçacık eşdeğer
   hacimli küre (`r = (3m / 4πρ₀)^(1/3)`), BVH üzerinde ışın izleme, güneşe
   gölge ışını, çevresel örtme, havasız cisim parlaklığı (Lommel–Seeliger +
   Lambert). Kesitler: `x = 0` düzleminde SPH ara değerlemesi (Wendland C2,
   her parçacığın kendi `h`'si, Shepard). Uzak ejekta: piksel başına
   **izdüşük kütle yoğunluğu** (kg/m²), tane boyu varsayımı yok.
3. **Kurgu** (`video_kurgu.py`): 10 bölüm. Ekrandaki her sayı o karenin
   kendi verisinden ve depodaki **aynı** fonksiyonlarla: `β(t)` =
   `momentum_defteri`, kaçan kütle = `momentum_transfer` ölçütü (`r > 2R`,
   `v_r > v_kaçış`) × 4,2980e9 kg, hedefteki en yüksek basınç, `Δt`.
4. **Üretim:** 4 render parçası paralel (son kalite spp 32, AO 16), `-c copy`
   birleştirme, 720p paylaşım kopyası, §4 kabul raporu (`VIDEO_KONTROL.txt`).

## 3. Kabul (PROTOKOL-VIDEO §4 — beklenen sayıldı)

```
CD_kip   kare 1135/1135 (eksik 0) TAMAM  | beta = 2.789264  kacan kutle = 4.82295e+06 kg
kayit00  kare 1135/1135 (eksik 0) TAMAM  | beta = 3.823562  kacan kutle = 1.51051e+07 kg  | arsiv 3.823562  fark %0.000 -> YENIDEN KOSU (<= %1)
kayit77  kare 1135/1135 (eksik 0) TAMAM  | beta = 3.988384  kacan kutle = 1.51436e+07 kg  | arsiv 3.988388  fark %0.000 -> YENIDEN KOSU (<= %1)

DART-RIFT_carpma_1080p.mp4: width=1920 height=1080 nb_read_frames=3535 duration=117.833333 size=76936242
DART-RIFT_carpma_720p.mp4: width=1280 height=720 nb_read_frames=3535 duration=117.833333 size=16579521

KABUL: TAMAM
```

Kayıt 0'ın yeniden koşusu arşivle **bit düzeyinde** aynı β'yı verdi;
Kayıt 77'de bağıl fark `1,0e-6`. Kaçan kütleler Tablo 6 ile aynı
(15,11 / 15,14 milyon kg).

## 4. Videodaki sayılar (CD koşusu)

| nicelik | değer | kaynak |
|---|---|---|
| ham β (DART doğrultusunda) | **2,789** | JSONL `y[0]` = son kare `momentum_defteri` |
| yönü düzeltilmiş β − 1 | **2,053** (θ = 21,0°) | `beta_gelenegi`, θ bu koşunun kaçan hedef maddesinden |
| gözlem β − 1 (yoğunluğa ölçekli) | 2,54 (+0,19 / −0,25) | rapor Denklem 2 |
| kaçan kütle | **4,82 × 10⁶ kg** | `y[2]` × 4,2980e9 |
| LICIACube bulut kütlesi | (1,6 ± 0,3) × 10⁷ kg (üst sınır) | Lolachi vd. 2025 |
| hedefte en yüksek basınç | 37,3 GPa, t = 183 µs (örneklenen kareler) | kare `P` |
| 1 kPa cephesi en uzak noktaya (117,5 m) | t = 21,1 ms | `sok_varis()` |
| zaman adımı | 4,43 µs (t < 1 s) → 1,73 ms (1,2 s) → 3,79 ms (599 s) | kare `dt` |
| adım sayısı | 225.846 (1 s), 388.392 (599 s) | kare `adim` |
| dondurulan parçacık | 54 (1 s) → 3.323 (599 s) | kare `n_dond` |

**Okuma:** CD koşusunun yönü düzeltilmiş `β − 1`'i gözlemin
`−1σ` alt sınırının (2,29) da altında; kaçan kütle bulut üst sınırının
altında. Video bunu kartta yan yana ve olduğu gibi gösterir; yorum
rapordakidir.

## 5. Bütçe

| iş | süre | GPU |
|---|---|---|
| benzetim 1734606_1 (kayit00) | 5:05:07 | 1 |
| benzetim 1734623_0 (CD_kip) | 4:52:28 | 1 |
| benzetim 1734623_2 (kayit77) | 4:56:23 | 1 |
| düşen ilk deneme 1734606_0/_2 (§7 NOT 8) | 0:00:52 | — |
| deneme render 1734710 [0-2] + önizleme 1734753 | 0:06:13 | 1 |
| son render 1734773 [0-3] | 0:25:09 | 4 |
| birleştirme 1734774 | 0:01:59 | 1 |

Protokolün tahmini (3 × 5–6 + 1–3 GPU-saat) içinde.

## 6. Dürüstlük notları

- **NOT 1 — "~0,1 ms" yaklaşık.** Temas bölümünün altyazısı "hedefteki şok
  basıncı ~0,1 ms'de onlarca GPa'ya çıkıyor" diyor; bu koşuda zirve
  örneklenen karelerde **0,18 ms**'de 37,3 GPa (yerel duman koşusunda
  0,13 ms'de 32,8 GPa). Ekrandaki canlı sayaç her karenin gerçek değerini
  yazar; altyazı mertebe söyler. Yeniden render edilmedi.
- **NOT 2 — gösterim seçimleri videoda yazılı:** kamera, ışık, renk
  ölçekleri, kesit düzlemi, toz parlaklığı; donmuş parçacıklar ekranda
  balistik ilerletilir; `t < 0` kareleri mermiyi başlangıç hızıyla geri
  taşır (PROTOKOL-VIDEO §5, §7 NOT 2).
- **NOT 3 — veriyle düzeltilen altyazılar** (render'dan önce): şok bölümü
  0,1 s yerine 0,04 s'de bitiyor (0,1 s'de hedefin %95'inde P = 0;
  "cismin ağırlığının birkaç katı" cümlesi doğrulanmıyordu); "fırlayan
  maddenin çoğu kaçıyor" çıkarıldı; `f` raporun tanımıyla "hedef blok
  hacim payı" (gerçekleşen blok kütle payı CD %13,5, Kayıt 0 %42,1,
  Kayıt 77 %35,9).
- **NOT 4 — Tablo 6 alıntısı.** Karşılaştırma bölümündeki yönü düzeltilmiş
  β − 1 (3,2056 / 3,2065) rapordan **alıntıdır**; Tablo 6'nın θ yolu
  depoda bulunamadı (§7 NOT 4).

## 7. Dosyalar (TRUBA, `/arf/scratch/egitimg16u3/driftclaude/video/`)

```
render/DART-RIFT_carpma_1080p.mp4  sha256 d7329105a67ef2ac2729ff8bc01da9d171c2bfb35b1311e41739c79ba4ecd25d
render/DART-RIFT_carpma_720p.mp4   sha256 5dde3a034ecfb520dd59be867ea7c0905a6c244f5ba1a0f25b8e070ad6e47201
render/VIDEO_KONTROL.txt
hizli/DART-RIFT_carpma_1080p.mp4   (giriş düğümünde -c copy; resmî dosyayla aynı sha256)
anlik/<theta>/                     3 × 1135 kare (konum, hız, P, ρ, α, u, hasar, gerilme)
```

Render kodu `efa38b0`, benzetim kodu `0b53c91`.
