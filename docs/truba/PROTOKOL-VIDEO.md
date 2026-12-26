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

## 7. NOTLAR (2026-12-26, koşular sürerken; yukarıdaki kurallar değişmedi)

Kural 5/6 gereği hiçbir satır silinmedi; uygulamanın kurallardan ayrıldığı
ya da onları ayrıntılandırdığı yerler yan yana yazılır.

- **NOT 1 — §5 `ρ₀`.** Statik dosyada `ρ_katı` yok; `ρ₀` ilk kareden
  (`t ≈ 23 µs`) geri çözülür: `ρ₀ = ρ α / α₀`. Ezilmemiş parçacıkta
  (`α = α₀`) bu, ilk karenin yoğunluğunun kendisidir.
- **NOT 2 — §5 `t < 0`.** "İlk karenin hızı" yerine **başlangıç koşulunun
  hızı** kullanıldı (`6144,9 m/s`, `ê`): ilk karede temas eden ön
  parçacıklar yavaşlamış oluyor (yerel duman koşusunda görüldü); onların
  hızıyla `2,4 ms` geri taşıma mermiyi metrelerce bozuk gösterirdi.
  Maddenin parantezindeki tanım ("serbest uçuş; başlangıç koşulu") budur.
- **NOT 3 — §5 grafikler.** `β(t)` = `momentum_defteri` (koşunun
  `impuls_egrisi`'yle aynı). **Kaçan kütle** raporun kendi tanımıyla:
  `momentum_transfer` ölçütü (`r > 2R`, `v_r > v_kaçış`) × `4,2980e9 kg`
  (Tablo 6 notu). Arşivdeki kayıt 0 / 77 son durumlarında bu yol Tablo 6'yı
  verdi: `15,105` / `15,144` milyon kg, `β` `3,82356` / `3,98839`.
- **NOT 4 — yön düzeltmesi (sonuç kartı).** `(β − 1) / cos²θ`,
  `beta_gelenegi.gelenek_carpani` (ADR-0060); `θ` = kaçan **hedef**
  maddesinin (defter ölçütü) net momentumu ile `ê` arasındaki açı. Arşiv
  son durumlarında: `3,2278` (Tablo 6: `3,2056`, fark `%0,69`) ve `3,2016`
  (`3,2065`, `%0,15`) — Tablo 6'nın `θ` yolu depoda bulunamadı. Bu yüzden
  kayıt 0 / 77 için Tablo 6 **alıntılanır**; CD koşusu için bu yol
  kullanılır ve videoda adıyla yazılır.
- **NOT 5 — eklenen görselleştirme seçimleri** (videoda yazılır): uzak
  ejekta için **piksel başına izdüşük kütle yoğunluğu** (kg/m²; benzetim
  kütlesi, tane boyu varsayımı yok) — cisim dışındaki (elipsoit `q > 1,10`)
  ve `1,5` pikselden küçük kalan parçacıklarda. Kesit görüntüsünde yalnız
  elipsoidin içindeki `x > 0` parçacıkları gizlenir (ejekta tam görünür).
  Gölge ve çevresel örtme (AO) ışık seçimidir.
- **NOT 6 — basınç sayacı** hedef parçacıklarıyla sınırlı: mermi
  kalıntısındaki sıkışmış alüminyum `0,8 ms`'de `42 GPa` gösteriyor (duman
  koşusu); hedefteki zirve `~33 GPa` (`~0,13 ms`).
- **NOT 7 — §4.1 ve §4.3 koda bağlandı** (`scripts/video_kurgu.py`): kare
  eksikse her karede "EKSİK KOŞU: …" yazılır; karşılaştırma sahnesinin
  "yeniden koşu" cümlesi yalnız `|Δβ|/β ≤ 0,01` ise çıkar, aksi halde
  "aynı ayarlarla yeni koşu" ve fark yazılır.
- **NOT 8 — düşen ilk deneme.** `1734606_0` ve `_2`, kolyoz39'daki bir
  H200'ü Warp başlatamadığı için hiç koşmadan "tamam" göründü (ensemble
  noktayı DÜŞEN sayıp `rc=0`). İş betiği artık Warp'la sınar ve düşen
  noktayı `rc 95` sayar (`254ddc2`); ikisi `1734623` ile yeniden koşuldu,
  arızalı denemenin dosyaları `*.dustu_1734606` adıyla saklandı.
- **SONUÇ (2026-12-26):** üç koşu 1135/1135 kare, §4 kabulü TAMAM; video ve sayılar
  [VIDEO-SONUC.md](VIDEO-SONUC.md).
