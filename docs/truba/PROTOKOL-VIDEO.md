# PROTOKOL-VIDEO — çarpmanın ilk 600 saniyesinin GPU görüntülemesi

> **Kilit:** 2026-12-26, koşulardan **önce** yazıldı (kural 6). Sonuç
> gelince kural değişmez; düzeltme yan yana not olarak eklenir.

## 1. Amaç

DART çarpmasını, rapordaki 96 ana benzetimle **aynı sahne ve fizikle**
koşulmuş benzetimlerin kendi parçacıklarından, saniye saniye gösteren bir
MP4. Videodaki her cisim bir SPH parçacığıdır; hiçbir şey elle çizilmez.
Bilim sonucu değildir: kilitli yargıları (KAYIT-076, rapor) değiştirmez.

## 2. Koşular (`truba/is_VIDEO.slurm`, 3 GPU)

Sahne ve fizik `is_HAVUZ.slurm`'un `ORTAK` satırıyla **birebir** aynı
(`7,0 m` dış / `0,35 m` iç aralık, üç küreli mermi, `17°`, elipsoit,
öz-yerçekimi, `1 s`'de geç evre, `600 s`). Tek fark: LHS yerine açık
tasarım (tek nokta) ve `--video-anlik`.

| görev | ad | θ = (α_b, Y₀ [Pa], f) | neden |
|---|---|---|---|
| 0 | `CD_kip` | (1,035593; 159,7312; 0,05) | düzeltilmiş modelin en olası iç yapısı (KAYIT-100) |
| 1 | `kayit00` | (1,026106; 28,29686; 0,476135) | arşiv koşusu 0 (rapor Tablo 6) |
| 2 | `kayit77` | (1,097576; 3,415516; 0,329048) | arşiv koşusu 77 (rapor Tablo 6) |

1 ve 2, raporun "aynı β, farklı iç yapı" örneği: videonun son bölümü.

## 3. Kare planı

`dartrift.anlik_plan.VIDEO_SANIYE_PLANI`: `2e-5–1 s` logaritmik 300 kare,
`1–60 s` her `0,2 s` (295), `60–600 s` her `1 s` (540) → **1135 kare**
her koşuda. Gözlemci (`dartrift.video_anlik`) yalnız okur (A80).

## 4. Kabul (beklediğini sayar)

1. Her koşu `1135/1135` kare yazmalı (`ozet.json`: `yazilan == beklenen`,
   `eksik_simdilik == 0`). Eksik kare **sessiz geçmez**: video o koşu
   için "eksik" diye etiketlenir ya da üretilmez.
2. Her koşunun JSONL satırı (β, ejekta kesri) yazılmış olmalı.
3. **Arşivle uyum (görev 1, 2):** `|β_video − β_arşiv| / β_arşiv ≤ 0,01`
   → videoda "arşivdeki N numaralı koşunun yeniden koşusu" yazılır.
   Aşarsa "aynı ayarlarla yeni koşu" yazılır ve fark belirtilir
   (GPU atomik toplamları bit-aynılığı garanti etmez).

## 5. Görüntüleme kuralları (dürüstlük)

- Her parçacık eşdeğer hacimli küre olarak çizilir:
  `r = (3 m / (4 π ρ₀))^(1/3)` (`ρ₀ = ρ_katı / α₀`, başlangıç yoğunluğu).
- **Benzetimden gelenler:** konum, hız, basınç, yoğunluk, hasar,
  gerilme, malzeme etiketi, donma anı.
- **Görselleştirme seçimleri (videoda yazılır):** kamera yolu, ışık yönü,
  renk ölçekleri, kesit düzlemi.
- **Donmuş parçacıklar** (A92, `r > 3R` ve `v_r > v_esc`): donma
  anından sonra **balistik** ilerletilir (`x + v Δt`); bu bir görüntü
  kolaylığıdır ve videoda belirtilir.
- **`t < 0` kareleri** (yaklaşma): yalnız mermi parçacıkları, ilk karenin
  hızıyla doğrusal geriye taşınır (serbest uçuş; başlangıç koşulu).
- Grafikler (β(t), kaçan kütle) karelerin kendisinden, raporun tanımıyla
  (`momentum_defteri`) hesaplanır.

## 6. Bütçe

3 × ~5–6 GPU-saat (H100) + görüntüleme ~1–3 GPU-saat. Aynı anda en çok
3 + 4 GPU (kural 2: ≤ 20).
