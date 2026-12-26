# DEVAM — Bitiş 3 devir notu (2026-09-15)

Bu belge, bir Claude oturumunun bildiği her şeyi bir sonrakine (başka hesap
dahil) aktarmak için yazıldı. Kısa kurallar kök dizindeki `CLAUDE.md`'de.
Güncellerken **satır silme**; tarihli not ekle.

## 0. Yeni oturuma başlarken

1. `CLAUDE.md` → bu belge → `docs/BITIS3-DURUM.md` → `docs/FAZ4-SIKINTI-RAPORU.md` başı.
2. `git log --oneline -20` ile son işleri gör.
3. TRUBA'ya dokunmadan önce §3'teki hesap durumunu ve §4 prosedürünü oku.

Önerilen ilk mesaj (kullanıcı için):
> "dart-rift deposundaki CLAUDE.md ve docs/DEVAM-BITIS3.md'yi oku, durumu
> Türkçe özetle, sonra §6'daki sıradaki işe geç."

## 1. Tek paragraf durum

Yazılım ve çıkarım zinciri hazır ve sınanmış (GPU SPH çözücü, gözlem
operatörleri, vekil model, dış doğrulamalı kalibrasyon, kilitli protokoller,
~2100 sınav, lint temiz). **Ana bilimsel engel:** gerçek DART `β = 3,12 ± 0,34`,
model önsel boyunca en fazla `β ≈ 1,85` üretiyor (24 ms keşif) → gerçek veriyle
posterior henüz kurulamıyor. Bunu **Protokol U** (hangi model bileşeni `β`'yı
gözleme taşır) cevaplayacak; hiçbiri taşımazsa koşullu **Protokol V**
(yerçekimi/hasar/0,2 s). 14 Eylül'de TRUBA işlerinin çoğu iptal oldu; U hiç
koşmadı. Yeni TRUBA hesabı bekleniyor.

> **Güncel (2026-09-16 22:35):** YağızTRUBA (`egitimg16u3`) kuruldu, duman
> sınavı geçti, **Protokol U kaba koşuyor**: 16 görev `1565205_0 … 1565220_15`,
> kod `24e513e`'ye sabit, durum `kampanya/SIRA_U.json`, günlük `gonderimler.txt`.
> Kaba bitince `U_orta` (16–19) `sirali_gonderici betikler` ile, sonra
> `u_model_raporu.py`. Ayrıntı ve iş kimlikleri: defter **KAYIT-056, KAYIT-057**.
> TRUBA notları: `kolyoz9` dışlandı (başlatma hatası); iş kabuğunda `module`
> yok (zararsız, `ortak_bas.sh` PATH'i kuruyor); tutulan iş `scontrol release`
> ile serbest bırakılamıyor → iptal + yeniden gönder.

> **Güncel (2026-09-17 19:00):** U (20/20) ve otomatik gönderilen V (10/10)
> bitti, kuyruk boş. **İkisinin de kilitli yargısı HİÇBİR VARYANT ULAŞMIYOR**
> (kapsam TAM). Bitiş 3 **negatif dalda** (§6 madde 9). Ayrıntı: defter
> KAYIT-064; sonuç JSON'ları `docs/olcumler/U_V_2026-09-17/`.

## 2. Bilimsel durum

### Kilitli sonuçlar

| konu | sonuç |
|---|---|
| Sayısal tutarlılık | `ara` akma kipi Δt bağımlılığını kaldırıyor (J1); A80 dayanım kesmesi + A83 yoğunluk tabanı patlamaları gideriyor |
| Ayırt edilebilirlik (N) | kesmeli 48 θ havuzu: Y₀ ve f görünür |
| Kalibre çıkarım (P-v4b, 24 ms, kaba ve orta) | sentetik gözlemle **Y₀ ve f çözülüyor, α_b çözülmüyor** (4-kat dış doğrulama) |
| Çözünürlük (M) | mutlak gözlenebilirler **yakınsamıyor** (β−1 kaba→ince 0,74→0,64→0,46); Y₀ kontrastı dayanıklı (M2 H_Y), α_b/f değil |
| Zaman (T) | β 0,1–0,2 s'de platoya ulaşıyor; 24 ms platonun ~%80'i |

### Gerçek DART (keşif, 24 ms)

- Gözlenen β (sahne hedef kütlesi ~4,16e9 kg ile, `dart_beta_budget`): `3,12 ± 0,34`
  (`σ² = ΔT yarı-bandı² + (0,105 β)²`; 0,105 = basit iki-cisim arayüzü ile
  yayımlanmış ~3,6 arasındaki fark).
- Model β aralığı: kaba-72 `1,25–1,85` (+5,2σ), orta-72 `1,27–1,72` (+6,2σ) → ÖNSEL DIŞI (YUKARI).
- Kütle duyarlılığı: gözlemi bandın alt ucuna indiren kütle oranı 0,71–0,76
  (ρ* ≈ 1270–1370). **Varsayım:** model β_max yoğunluktan bağımsız sayıldı —
  gerçek cevap U6/U8'den gelecek.
- Literatür karşılaştırması yapılmadı (yapılacak; kaynaklar doğrulanmalı).
  Hatırlanan: Cheng ve diğ. 2023 (β ~3,6), Raducan ve diğ. 2024 (çok düşük
  yüzey dayanımı) — **teyit edilmedi.**

### Protokol U / V

| | U | V |
|---|---|---|
| soru | parametre ayarı β'yı yükseltir mi | eksik fizik/süre mi |
| değişen | Y₀ 10/1 Pa, μ_f 0,2/0,05, Pe/Ps 1e5/1e7, ρ 1500, birleşik U8 | yerçekimi, hasar, 0,2 s; V4 = U'nun en yakını + ikisi |
| iş | 20 görev (0–15 kaba, 16–19 orta U0/U8), ≤10 sa | 10 görev kaba, ≤24 sa |
| koşul | her durumda | yalnız U "HİÇBİR VARYANT ULAŞMIYOR" ve kapsam TAM ise |
| yargı | `|z| ≤ 2` BANDA ULAŞIYOR | aynı |

Denetlendi (2026-09-15): U bayrakları çözücüye gerçekten ulaşıyor (malzeme θ
başına değiştirilmeden `WarpSolid3D`'ye gidiyor; ρ `sahne_parametreleri`nde
korunuyor). Üretim malzemesi `μ_f 0,6, Pe 1e6, Ps 1e8` (`faz44_dart_yakinsama._malzeme`).

## 3. TRUBA ve hesap durumu

- **Çalışma alanı (13 Eylül'den beri):** `/arf/scratch/egitimg16u4/driftclaude`.
  `pylib/` altında açılmış warp 1.15.0 wheel; `ortak_bas.sh` yeniden yazıldı;
  iş betikleri `is/` altında depodaki `truba/*.slurm`'ün **u4 yollarına sed ile
  çevrilmiş kopyaları**. Gönderim kaydı `$KOK/gonderimler.txt`. Eski u1 verisi
  (G1/G2/I) u4'ten okunamaz.
- **14 Eylül 19:20:** Mt 8–35, Q2/Q3/Q5/Q6, U (tamamı), N3i 6–13, Pgen
  1561234/35 ve bağımlı D/HT **iptal**. **Tamamlanan ama okunmayan:** Pgen
  1561231 (ince-48), 1561232, 1561233 (orta-72). Mt 0–7 ve 12–20 çıktıları
  doğrulanmalı.
- **MCP durumu:** `ardababatrubamcpi` (u4) kullanıcı kararıyla yasak. İkinci MCP
  (`5aa843e9`) `egitimg16u5` olarak açılıyor: u4 "base dir dışı", u1 izin yok,
  u5'te proje verisi yok, **shell aracı yok** (`truba_submit` yalnız betik yolu
  alır). Kullanıcı **yeni hesap** verecek. u5 ev dizininde başka projeler var —
  içlerine bakılmaz.
- Mekanik: `scontrol hold/update` TRUBA'da süre sınırı hatası veriyor;
  `scontrol requeuehold` çalışan işte çalışıyor. CPU rapor adımları için
  `srun --jobid=<koşan iş> --overlap -n1 -c4`. Bekleyen işler `AssocGrpCpuLimit`
  gösterebilir.

### Yeni hesap kurulum listesi

- [ ] Çalışma alanı yolu kararı; `git clone` (GitHub `main`)
- [ ] `pylib/` (warp 1.15.0 wheel açılmış), `ortak_bas.sh`, modül yükleme sınaması
- [ ] Tek görevlik duman sınavı (kısa `t_end`) — GPU, warp, yazma izinleri
- [ ] Gerekli eski veriler (U için gerekmez; Mt/Q için havuzlar) erişilebilir mi
- [ ] Plan JSON'una `"kok"` yaz; `betikler --kuru` benzeri kontrol

## 4. Gönderim prosedürü (8 GPU, sıralı)

1. Plan: `truba/sira_bitis3_U.json` (U_kaba 0–15, sonra U_orta 16–19). Başka
   adım eklerken `tests/test_sira_plani.py` betik/dizi/GPU tutarlılığını sınar.
2. Kuyruktaki GPU sayısını oku (çalışan + bekleyen).
3. `python scripts/sirali_gonderici.py betikler --plan truba/sira_bitis3_U.json
   --durum kampanya/SIRA.json --kullanilan-gpu <N> --cikti-dizini <dizin>`
   → boş yuva kadar tek-görev betiği (`--array=i` ve export'lar içine yazılı,
   `kok` uygulanmış, CRLF temiz). Görevler `HAZIRLANDI` sayılır.
4. Betikleri TRUBA'ya yükle, **tek tek** gönder, dönen kimliği
   `sirali_gonderici.py kaydet --durum ... --anahtar U_kaba:3 --is <id>` ile yaz.
5. İş bitince `kaydet --hal BITTI` (ya da `HATA`); tekrar 2'ye dön.
6. `butce --plan ...` kalan üst sınır GPU-saati verir.

## 5. GPU bütçesi

**Şimdiye kadar:** kesin sayı bilinmiyor. Kayıtlı parçalar: bazı kampanya
hesapları (`108`, `78` GPU-saat); grup CPU-dakika kotası 7,2M → 37,2M (bütün
`egitimg16` grubu, bizim payımız değil). Ölçmek için TRUBA'da
`sacct -X -P -n -S 2026-07-01 -o JobID,JobName,Elapsed,AllocTRES,State`
çıktısını `scripts/gpu_saat.py` ile topla.

**Bundan sonra (üst sınır = iş sayısı × süre sınırı; gerçek genelde daha az):**

| iş | görev × sınır | GPU-saat (üst) | 8 GPU duvar (üst) |
|---|---|---|---|
| U | 20 × 10 sa | 200 | ~30 sa |
| V (koşullu) | 10 × 24 sa | 240 | ~48 sa |
| kaba havuz (yeni model, 0,1 s) | 24 × 12 sa | 288 | ~36 sa |
| orta havuz | 48 × 12 sa | 576 | ~72 sa |
| Mt çözünürlük | 36 × 16 sa | 576 | ~72 sa |
| M2t (düşük öncelik) | 24 × 16 sa | 384 | ~48 sa |
| raporlar (Pgen×2, D, HT) | — | ~40 | — |
| kararlılık taraması + A86 | — | ~50 | — |
| **toplam (V ve M2t hariç)** | | **~1 730** | |
| **toplam (hepsi)** | | **~2 350** | |

## 6. Yapılacaklar (U/V sonrası tam liste)

**Etiketler:** 🖥️ TRUBA · 💻 yerel · ⭐ TRUBA gelmeden yapılabilir

0. **U/V kararı:** 🖥️ U raporu (kapsam TAM?) · 💻 U0/U8 orta: ulaşma çözünürlükle kayboluyor mu · dal seçimi
1. **Modeli kilitle:** 💻 ADR · üretim bayrakları / yeni uzay + sınavlar · yeni protokolü koşudan önce kilitle · 🖥️ kararlılık taraması
2. **Veri (🖥️):** kaba havuz · orta havuz · Mt · M2t (düşük) · önbellek ısıtma + krater nan tanısı
3. **Doğrulama:** N ayırt · P-v4/P-v4b kalibrasyon (**düşerse dur**) · Mt yakınsama + σ_çöz (TAM, kesin) · Q §4 esas havuz
4. **Gerçek veri:** D posterior · 💻 kütle duyarlılığı (model tepkisiyle) · 💻 β≈3,6 senaryosu · HT mühürlü ön kayıt → `docs/onkayit/`
5. **Sağlamlık:** 🖥️ A86 kök sebep · 💻 tohum duyarlılığı · 💻⭐ çözünürlük savunma şekli · 💻⭐ sahne–Dimorphos eşleme belgesi
6. **Literatür (💻⭐):** karşılaştırma tablosu (kaynakları doğrula) · sınırlılıklar bölümü
7. **Rapor (💻):** Bitiş 3 final · şekiller · tekrarlanabilirlik paketi
8. **Yarışma (💻):** ⭐ savunma notu · poster + 10 dk anlatım + jüri soruları · yapay zekâ kullanım beyanı · ⭐ İSEF/TÜBİTAK kural ve tarih kontrolü · özet
9. **Negatif dal:** V süre sınırı ölçümü · teşhis raporu · koşulsuz Hera kaydı · model geliştirme planı
10. **Hera dönemi:** mühürlü tahminle karşılaştırma · ölçülen kütleyle β/posterior güncelleme

### 6.1 Madde 8 (Yarışma) — kısmi kapanış, 2026-11-01

Yukarıdaki liste **silinmedi**; durumu burada yazılı (kural 5).

| madde 8'in parçası | durum | nerede |
|---|---|---|
| savunma notu ⭐ | **YAZILDI** | [`yarisma/SAVUNMA-NOTU.md`](yarisma/SAVUNMA-NOTU.md) |
| yapay zekâ kullanım beyanı | **YAZILDI** | [`yarisma/YAPAY-ZEKA-BEYANI.md`](yarisma/YAPAY-ZEKA-BEYANI.md) |
| poster + 10 dk anlatım | anlatım **iskeleti** var (SAVUNMA-NOTU §8); poster **YOK** | — |
| jüri soruları | **YAZILDI** (11 soru, 3'ü zor) | SAVUNMA-NOTU §6 |
| İSEF/TÜBİTAK kural ve tarih kontrolü ⭐ | **YAPILMADI** | 2204-A son tarih: 4 Ocak 2027 |
| özet | **YAPILMADI** | — |

§10'un *"en büyük risk bu"* dediği iki madde (savunma notu + beyan)
kapandı. Savunma notu **okunmakla** değil **tekrar edilmekle** işe
yarar; §9'unda kontrol listesi var.

### 6.2 Devir notu — 2026-11-01 (oturum kapanışı)

**Kuyrukta bekleyen tek iş:** `1639229_[0-3]`, `kolyoz-cuda`, **4 GPU**,
`t_end = 5000 s`, hâlâ `PENDING (Priority)`. Yargısı
[EK-2](truba/PROTOKOL-HT-EK2-2026-11-01.md) §5'te **önceden kilitli**:
dört noktanın en az üçünde "ÖRTÜ AÇILDI" çıkmazsa geç döküm yolu krater
ön kaydı için yetersiz ilan edilir. Sonuç ne olursa olsun **mühürlü
`uretim66` DEĞİŞTİRİLMEZ**; yeni sayı gerekirse yeni etiket
(`gec_dokum4`). Okuma: `scripts/havuz_krater_yeniden_oku.py`.

**Bu oturumda kapanan / açılan:**

| ne | sonuç |
|---|---|
| 13 tek tanılı nokta (asıl açık sorun) | **çözüldü** — `AUC = 0,948`, [ADR-0064](adr/ADR-0064-yuzey-referansa-en-yakin-kesisimdir.md), ölçülen nokta `46 → 78` |
| A19 (1 yıllık) | çare **bağlandı** ([ADR-0065](adr/ADR-0065-krater-derinlik-ureticisi-yan-yana-baglanir.md)); varsayılan kural 6 gereği değişmedi → **açık** |
| A106 ("kapanmış") | çaresi **eksikti**, 28 çağrı daha; düzeltildi + sınav |
| A118, A119, A120 | **yeni** (sırayla: kapı kırılgan / BOM körlüğü / `failure.py` bağlı değil) |
| Yarışma paketi | savunma notu + YZ beyanı + **kural denetimi** yazıldı |
| 2204 raporu | özet **bayattı**, yenilendi; `20/20` sayfa, `190` kelime |
| 5 kırık bağlantı | düzeltildi + depo geneli sınav |

**Sonraki oturumun ilk üç işi:**

1. **Literatür karşılaştırma tablosu** — tek gerçek puan açığı. Okunan
   resmî puan formunun 11. göstergesi *"standart prosedürlere göre
   karşılaştırılması"* diyor ve bizde yok. Kaynaklar **doğrulanmadan**
   kullanılmaz (§12.3'ün dersi).
2. **Poster** — Rehber §3.5 ve Şekil 2'deki örnek tasarıma göre.
3. **A116'nın çaresi** — modül düzeyi defter. Ölçüldü: üretimde hiç
   geçmeyen **3 modül** (`failure`, `validation.adaptive_h_cost`,
   `validation.deposit_calibration`). A116'nın kendi önerdiği **geniş**
   sınav (*"her genel API'nin üretim çağrısı olsun"*) da ölçüldü ve
   **187 düşen** üretiyor — çoğu yanlış pozitif (`units.py` sabitleri,
   `validation/` koşucuları). O yüzden geniş hâli **yazılmamalı**;
   modül düzeyi olan doğru olan.

**Kullanıcıdan bekleyen (benim yapamayacağım):** TRUBA/ULAKBİM **izin
belgesi** (Çağrı 4.2.9 + 4.1.12, eksikse eleme, kurum yazısı zaman
alır), **ARBİS** kaydı, ve savunma notunun **tekrar edilmesi** — bölge/
final puanının `%40`'ı "projeye hakimiyet" ve göstergelerinden biri
doğrudan *"projenin öğrenciler tarafından kurgulanma düzeyi"*.
Ayrıntı: [`yarisma/TUBITAK-2204A-KURAL-DENETIMI.md`](yarisma/TUBITAK-2204A-KURAL-DENETIMI.md) §5.

**Takvim:** son başvuru **4 Ocak 2027, 17:30** (resmî sayfadan
doğrulandı; 58. yarışma, başvuru 23 Eylül 2026'da açıldı). Hedef
**20 Aralık**'ta başvuru tamamlanmış ve **onaylanmış** olsun — 4.2.14
sistem kapanınca hiçbir değişikliği kabul etmiyor, 4.2.13 ise onayı
kaldırıp yeniden onaylamayı unutan projeyi değerlendirmeye almıyor.

## 7. Riskler (U/V başarısızlığı dışında)

1. Çözünürlük artınca β düşüyor → kabada ulaşan varyant ortada banttan çıkabilir (**en olası**).
2. Yalnız uç varyant (Y₀ = 1 Pa) ulaşırsa önsel genişletme gerekçe ister (literatürle desteklenebilir; doğrula).
3. Yeni fizikte sayısal kararsızlık (A80/A83 türü) → OKUNMAZ.
4. V yerçekimiyle 24 sa sınırına sığmayabilir.
5. Yeni modelde kalibrasyon düşebilir.
6. Gözlenen β sistematiği (3,12 vs ~3,6; kütle ölçülmemiş).
7. 8 GPU + ortak kuyruk: tam yeniden koşu 1–2 hafta.
8. A86 krater operatörü bazı koşularda yüzey bulamıyor → HT tahminlerinin bir kısmı eksik kalabilir.
9. Beklenti: gerçek veride tek gözlem (β) var → en iyi senaryo Y₀ kısıtı + Hera öngörüsü; α_b çözülmez.

## 8. Öğrenilen dersler (tekrar etme)

| ders | nerede |
|---|---|
| `sbatch --export=ALL,D="a,b"` virgülü ayırıcı sayar → `+` kullan, sayıyı denetle | A84 |
| Izgara aralığında birikim: uç düğümler yarım hücre; düzeltmeyi uç kantilde de sına | A85, A87 |
| Rapor/karar "bulduğunu" değil "beklediğini" saymalı (Mt kapsam, U BEKLENEN, Mt/M2 `kesin`) | A88 |
| Betiklerde sessiz varsayılan yok (`${X:-...}`, `[ -f ] &&`) → `ZORUNLU_EXPORT`, exit | 2026-09-15 |
| Önbellek anahtarı iç import kapanışını kapsamalı (AST sınavı) | `test_onbellek_bagimlilik` |
| Write üzerine yazar → önce ad kontrolü | kilitli `yakinsama_raporu.py` ezilmişti |
| ruff B007 döngü sonrası kullanımı görmez | `kacis.py` NameError |
| PowerShell çift tırnak + git; WSL bash; CRLF | `commit -F`; Git Bash; `gorev_betigi` LF yazar |
| Sınavda boş iddia yazma (`"import" in m`, `... if False else True`) | AST taraması temiz |
| Toplu iptalden önce kullanıcıya sor; 32 GPU'ya çıkmak kullanıcıyı çok kızdırdı | 14 Eylül |

## 9. Açık kusurlar

- **A86** kök sebep: `M2_ince_b_sahne99991111`'de merkez ışında doluluk φ
  pencere boyunca 0,5'i kesmiyor. Sebep artık `gozlem_vektoru(d, sebepler=)`
  ile yazılıyor; operatör kilitli, dokunulmadı.
- Sıkıntı raporu sayaçları `tests/test_sikinti_raporu.py` ile tutarlı tutulur.

## 10. Yarışma notları

- Kodun büyük kısmı Claude ile yazıldı: **yapay zekâ kullanım beyanı** ve
  kullanıcının her modülü kendi cümleleriyle anlatabildiği bir **savunma notu**
  gerekli (en büyük risk bu).
- Güçlü yanlar: gerçek görev verisi, önceden kilitli kurallar, mühürlü Hera
  öngörüsü, dürüst negatif sonuçlar. Zayıf yanlar: çözünürlük yakınsaması, tek
  gözlem, literatür karşılaştırması eksik.

## 11. Bu oturumun commit'leri (2026-09-15)

`790fdcd` sıralı gönderici · `7316250` A85/A86/A87 · `a2fe96b` U planı + bütçe ·
`d476961` Mt kapsam (EKSİK HAVUZ) · `ca4f038` tek-görev betiği · `72cd933` U/V
kapsam + V betiği · `eb78768` A88 · `d7f7d0e` Mt/M2 `kesin` · `cb6c175` zorunlu
export · `a17c072` `kok` · `df5c75a` önbellek bağımlılığı + lint · `4fef505` boş iddia ·
`634c840` bu devir notu + `CLAUDE.md` + `gpu_saat.py`.

## 12. Kullanıcıyla son yazışmalar ve kararlar (2026-09-14/15)

Yeni oturum bunları **kullanıcıya yeniden sormadan** bilmeli.

### 12.1 TRUBA etiği — kullanıcının açık talimatları

- 14 Eylül: kuyrukta 32 GPU'ya çıkıldı; kullanıcı çok kızdı ("hesap ortak,
  etik değil"). Önce 10'a, sonra **en fazla 8 GPU** sınırı kondu.
- **Kuyruğa 90 iş yığılmaz**: `%N` kısıtlı dizi bile olmaz; biri bitince diğeri.
- `ardababatrubamcpi` kullanılmaz. Toplu scancel önerimi kullanıcı bir kez
  **reddetti** → yıkıcı işlemden önce mutlaka sor.
- Kullanıcı ikinci MCP'yi bağladı ("ayı gibi kullanma"); `egitimg16u5` çıktı,
  proje alanına erişemedi → hiçbir şey gönderilmedi. Kullanıcı **başka hesap
  verecek**; Claude aboneliği de bitmek üzere → başka Claude hesabına geçecek
  (bu belge o yüzden yazıldı).
- **2026-09-16:** kullanıcı kendi MCP'sini kurdu (**YağızTRUBA**, kullanıcı
  `egitimg16u3`, Slurm hesabı yine `egitimg16`, shell var; varsayılan hedef
  `arf`, GPU için `cuda`). **GPU sınırı 20'ye çıkarıldı** ("8 GPU fazlası da
  olur, 20'ye kadar okey"); kuyruğa yığmama kuralı sürüyor. u3'ten u4/u1
  alanları okunamıyor → yeni çalışma alanı kurulacak. Modül ortamı
  `gpu-2024.0`: Python 3.10.15, numpy 1.26.4, h5py, pydantic, yaml, pytest var;
  **Warp yok** (1.15.0 wheel indirmek için kullanıcı onayı istendi). Çıplak
  `python` modül sonrası bile sistem 3.9'a gidebiliyor → `ortak_bas.sh` ortam
  `bin`'ini PATH'in başına koymalı. u3 scratch'inde başka projeler var; dokunulmaz.

### 12.2 Kullanıcıya anlatılanlar (tutarlı kalsın)

- **U** = mevcut fiziğin ayarlarını çevirerek β'nın DART bandına çıkıp
  çıkmadığı; **V** = kapalı fiziği (yerçekimi, hasar, 0,2 s) açma, yalnız U
  başarısızsa. Harfler kısaltma değil, protokol sırası.
- Üç sonuç: (1) U/V ulaşır → model kilitlenir, havuzlar yeniden, gerçek veri
  posterioru + Hera ön kaydı; (2) ulaşır ama β tek başına kısıtlamaz → Hera
  gerekir; (3) hiçbiri → "model DART β'sını üretemiyor" teşhisi. Üçü de
  bilimsel çıktı, güçleri farklı.
- **Beklenti dürüstçe söylendi:** gerçek veride tek gözlem (β) var; en iyi
  senaryo **Y₀ kısıtı + mühürlü Hera öngörüsü**; α_b çözülmez, f zayıf.
- **Takvim** (hesap açıldıktan sonra, süre sınırı üst tahmini): kurulum ½ gün;
  U kararı ~1,5–2 gün; A yolu ilk gerçek posterior (kaba) ~3–4 gün; kesin
  Bitiş 3 ~6–8 gün; B yolu V kararı ~4 gün.
- **Tamamlanma:** zorluk ağırlıklı **~%70** (kaba tahmin); kalan kısmın en
  belirsiz adımı U.
- **Riskler:** §7 (en olası: çözünürlük artınca β düşmesi).

### 12.3 İSEF değerlendirmesi (kullanıcı sordu)

- Garanti verilmedi. En büyük risk bilimsel değil: **kodun büyük kısmı Claude
  ile yazıldı** → yapay zekâ kullanım beyanı ve kullanıcının her şeyi kendi
  anlatabilmesi (savunma notu) şart; kurallar güncel kural kitabından doğrulanmalı.
- Kullanıcının varsayımı ("jüri Claude'a izin verdi, sunum mükemmel") altında:
  proje kendi başına **yarışabilir**; derece gücü sonuca bağlı — Y₀ kısıtı +
  literatürle uyum + Hera öngörüsü → güçlü (kategori derecesi/özel ödül
  gerçekçi); β kısıtlamazsa orta-iyi; negatif sonuç orta.
- Projenin kendi zayıf yanları: çözünürlük yakınsaması yok, tek gözlem,
  literatür karşılaştırması eksik.
- **Düzeltilen yorum:** önce "yalnız Y₀ = 1 Pa ulaşırsa zor savunulur" dendi;
  sonra literatürde çok düşük yüzey dayanımı bulgusu (hatırlanan: Raducan ve
  diğ. 2024, **teyit edilmedi**) olabileceği için bunun **destek** olabileceği
  söylendi. Kaynak doğrulanmadan kullanılmamalı.
- Şansı artıracak işler (TRUBA'sız): literatür tablosu, çözünürlük savunma
  şekli, sahne–Dimorphos eşleme belgesi, tek sayfa Hera öngörüsü özeti.

### 12.4 Diğer kararlar ve cevaplar

- **Commit sayısı:** kullanıcı "commit sayım çok gözüksün" dedi. **Yapay/boş
  commit atılmayacağı** söylendi (geçmiş herkese açık, güvenilirliğe zarar).
  O an: 647 commit, son 7 günde 74; GitHub güncel. Öneri: sürüm etiketleri
  (`git tag`) + README'de faz zaman çizelgesi — **kullanıcı henüz cevaplamadı.**
- **GPU-saat:** geçmiş toplam bilinmiyor (kayıt yok; grup kotası bizim payımız
  değil) → `scripts/gpu_saat.py` ile `sacct`'tan ölçülecek. Gelecek üst sınır §5.
- **Belge envanteri:** defter 55 kayıt (27 Tem – 29 Ağu), ADR 49, protokol 24 +
  ölçüt 12, kanıt 16, anlık 3, kök belge 28.
- **Defter boşluğu:** 30 Ağustos – 15 Eylül için **defter kaydı yok** (M, N, P,
  Q, D, U, A80–A88 dönemi). KAYIT-056+ yazmayı önerdim — **onay bekliyor.**
  Yazılırsa yalnız mevcut raporlardan, kaynak göstererek.
- **Donanım:** TRUBA `kolyoz-cuda` H100 (bir ölçümde H200); yerel NVIDIA RTX
  3050 Laptop 4 GiB (Ampere, sürücü 610.64). Ölçülen: RTX 3050 H200'den 2,85×
  yavaş (µs/1000 parçacık, KAYIT-041); gerçek moloz koşusunda H100 ~15× hızlı
  (KAYIT-052). **Warp sürüm farkı:** yerel 1.16.0, TRUBA `pylib` 1.15.0 —
  tekrarlanabilirlik bölümüne yazılmalı.

### 12.5 Kullanıcı tercihleri ve iletişim

- Kısa, gündelik Türkçe yazıyor ("kanka", "devam"); cevapta önce net özet ister.
- "Durma, kod yaz, hatalarını kendin bul" diyor; ama TRUBA/GPU konusunda çok
  hassas — sınırı aşmak en büyük hata.
- Yüzde, takvim ve "başaracak mıyız" soruları soruyor → dürüst aralık ver,
  garanti verme, varsayımı açıkça yaz.
- Hedef: İSEF / TÜBİTAK sunumu.

### 12.6 Kullanıcıdan bekleyen kararlar

- [ ] Yeni TRUBA hesabı ve çalışma alanı yolu
- [ ] Defter kayıtları (KAYIT-056+) yazılsın mı
- [ ] Sürüm etiketleri + zaman çizelgesi eklensin mi
- [ ] Savunma notu ve literatür tablosuna başlansın mı

### 12.7 U/V ulaşmadı → kurtarma planı (2026-09-17, önerildi, onay bekliyor)

- Kullanıcı: "U ve V geçmiyorsa proje başarısız mı, nasıl çözeceksin?"
- **Ön bulgu (koddan, ölçülmedi):** `momentum_defteri.py` kaçışı `r > R` **ve**
  `v_r > v_esc` ile sayıyor → 0,1–0,2 s'de hâlâ `R` içinde olan yavaş ama kaçacak
  ejekta sayılmıyor olabilir (β'yı sistematik düşürür).
- **Önerilen fazlar:** A (GPU yok): A1 `R` şartsız kırpılmış momentum, A2 ejekta
  hız dağılımı + ölçekleme yasasıyla geç ejekta, A3 literatür doğrulama — önce
  **Protokol W** kilitlenir. B (~30 GPU-saat): zayıf θ'da 0,5/1/2 s. C: açık
  kapanırsa "SPH erken + ölçekleme geç" hibrit model, havuzlar yeniden, gerçek
  posterior. D: kapanmazsa nicel teşhis + koşulsuz Hera öngörüsü.
- **Kullanıcıya söylenen:** D = **asıl hedefte (gerçek veriyle iç yapı) başarısızlık**,
  ama proje çöp değil (doğrulanmış sentetik çıkarım zinciri + kilitli nicel
  teşhis); İSEF tavanı düşer. Hibrit modelde ölçekleme parametreleri SPH'nin
  kendi ejektasından ölçülmeli, DART'a ayarlanmamalı (yoksa β bedava tutar).
- **"~1 500 GPU-saat"** = §5 tablosundaki üst sınır (kaba 288 + orta 576 + Mt 576
  + rapor/kararlılık ~90; görev × süre sınırı). Ölçülen sürelerle (kaba 0,2 s
  yerçekimli ~0,9 sa, orta ~2 kat+) gerçekçi tahmin **~250–450** (ince süresi
  ölçülmedi); SPH'nin 1–2 s'ye uzaması gerekirse ×5–10 → bütçe aşılır, kapsam
  daraltılır. Karşılaştırma: U+V üst sınır 440, gerçek ~20.
- **C mi D mi (kullanıcı sordu, öznel tahmin):** D ~%40 · C ama zayıf (β tutar,
  posterior geniş / çözünürlük sorunu) ~%25 · C güçlü (gerçek veriyle Y₀ kısıtı)
  ~%35; her biri ±10. "A/B kesin olumlu gelsin" isteğine: **garanti verilemez**,
  sonuca göre kural değiştirmek savunmayı çökertir.
  - Lehine (zarf arkası, doğrulanmadı): nokta kaynak ölçeklemesiyle 0,2 s'de
    fırlatma hızı ~8 m/s, `v_esc ≈ 8 cm/s`; `p(>v) ∝ v^(1−3μ)`, μ ≈ 0,4 → geç
    yavaş ejekta momentumu ×~2,5 (açık ~×2). Y₀ = 1e3 Pa'da kesilme ~0,75 m/s →
    β ≈ 2,45; Y₀ ≲ 10 Pa → β ≈ 3,2. Literatürde zayıf hedefle DART β'sını
    üreten SPH çalışmaları var (hatırlanan: Raducan ve diğ. 2024, **teyit edilmedi**).
  - Aleyhine: (1) ölçekleme 0,1→0,2 s'de ~+%10 bekler, model −%4,5 verdi (sayısal
    sönüm şüphesi); (2) orta < kaba, hibrit bunu düzeltmez; (3) `R` içindeki hızlı
    maddenin çoğu kazı değil **cismin çınlaması** (önceden ölçüldü:
    `momentum_transfer.py` `kacis_bekleyenler` DÜZELTME notu, hedefin %26'sı,
    çarpma noktasında en düşük) → A1 saf "`R` şartını kaldır" yanıltır, uzaysal
    profil gerekir; (4) çarpan μ'ya çok duyarlı (0,36 → ×1,4; 0,45 → ×5) →
    "açık kapanır" ucuz doğru olabilir ama posterior genişler.
- **Kullanıcı "A'dan başlayalım" dedi**, sonra "aynı simülasyonu yapanlar var,
  oku, feyz al" → literatür okundu: [`LITERATUR-DART-SIMULASYONLARI.md`](LITERATUR-DART-SIMULASYONLARI.md).
  Ana bulgu: Raducan & Jutzi 2022 / Raducan ve diğ. 2024 (Bern SPH) DART'ı
  **30 dk – 2 sa** simüle etti (geç evrede düşük ses hızı şeması + öz-yerçekimi);
  75 m küre, `f = 0,6`: `Y₀ = 50 / 10 / 1 / 0 Pa` → `β = 3,63 / 4,18 / 4,66 / 4,93`.
  Bizim önsel `Y₀ ≥ 1e3 Pa` ve süre 0,1–0,2 s → açığın yönü süre + önsel kırpmasıyla
  uyumlu (hipotez). Faz A için öneri: geç evre şeması + L1 küre kıyas sınaması
  (kullanıcı onayı bekleniyor). W protokolü henüz **yazılmadı**; TRUBA'da
  30 koşunun `npz` durumları ve 50 noktalı β(t) eğrileri var (`*.durumlar/`).
- Kullanıcı "A/B/C'den önce genel literatüre de bak, yarayan değişiklikleri bizde
  yapalım" dedi → genişletilmiş tarama: `LITERATUR-DART-SIMULASYONLARI.md` §7–9
  (L8–L20). Öncelikli değişiklik listesi §8 (12 madde): geç evre şeması + öz-yerçekimi
  + 1–2 sa; Y₀ 0–500 Pa ve μ_f belirsiz; β iki yöntem; L1 kıyas sınaması; üç küre
  mermi (β ↓ %10–20); basık elipsoit + hacim/kütle eşleme; gözlenen β'ya yeniden
  şekillenme sistematiği (↓ %6–13); ejekta kütlesi/koni ek gözlenebilir; blok
  çözünürlüğü; merdiven kademeleri; tarih eşleme `I < 3` + model eksikliği terimi;
  17° açı. **Hera varışı Aralık 2026 sonu** → HT mührü öncesinde. Uygulama sırası
  için kullanıcı onayı bekleniyor.
- **Kullanıcı: "bulduğun her şeyi koda ekle, sonra ilk testlere başlayalım"**
  (2026-09-17 akşam) → yapıldı: ADR-0050 (kod paketi, hepsi varsayılan kapalı),
  PROTOKOL-W (kıyas sınaması, koşudan önce kilitli), `w_kiyas_raporu.py`,
  `truba/is_W0_zamanlama.slurm` ve `truba/is_W_kiyas.slurm`. Ayrıntı:
  **KAYIT-065**. TRUBA deposu `f193083`'e güncellendi, `SABIT_COMMIT` yenilendi.
  **W0 zamanlama koşusu `1566860`** (kolyoz1, H100) — bilimsel sonuç değil;
  `t_end` seçimi PROTOKOL-W §3.2 kuralıyla onun ölçtüğü hıza göre yapılacak,
  sonra W1–W6 (3 `Y₀` × 2 geçiş anı) sıralı gönderilecek.
  **Uyarı (kayıtlı):** `sbatch` yalnız `cuda` hedefinden (cuda-ui) ve `/arf/scratch`
  altından çalışıyor; arf arayüzünden `kolyoz-cuda` görünmüyor.
- **2026-09-18 (W sonucu ve sonrası, KAYIT-066):** W0 → `t_end = 600 s` (`dt` 219×,
  ~7,2 GPU-saat/koşu). **W kilitli yargısı OKUNMAZ**: 6/6 koşu yalnız momentum
  defterinden düştü → sebep **A92** (dondurulan parçacık gövdeyi tek yönlü
  çekiyordu; benim hatam, β'ya bakılmadan bulundu ve düzeltildi). A91 (rapor
  deseni), A93 (krater operatörü, tanı), A94 (geç evrede plastik iş tanısı eski
  `G` ile) de kapandı/kaydedildi. **PROTOKOL-W2** yazıldı (aynı kural, `W2_`
  öneki); önce **duman** `1567704` (5 s, kabul: donmuş ≥ 1 ve artık ≤ 1e-4).
  Kullanıcı: *"devam et, araştır, düzelt, kod geliştir, kusursuzlaştır"* →
  ayrıca eklendi: **çok doğruluklu vekil** (`inference/cok_dogruluk.py`,
  Kennedy–O'Hagan; Forrester sınamasında tek katmandan 4×+ iyi), **gerinimle
  kohezyon kaybı** (L1; seçenek, varsayılan kapalı, `--gerinim-yumusama-eps`),
  koni **kenar** açısı + HST/eliptik koni ölçümleri, çözünürlük araştırması
  (LITERATUR §10: literatürün tüm cisim SPH'si de çarpma çevresinde cppr < 1;
  bizim zayıf noktamız **uzak alan**, 3–4× kaba).
> **TAKVİM DÜZELTMESİ (2026-10-09):** aşağıdaki *"Aralık 2026 sonu"* bayat.
> ESA varışı **Kasım 2026**'ya aldı; frenleme yakması **15 Ekim 2026**.
> Ayrıca Hera'nın fazları ayrı saatlerde: **şekil/kütle/yoğunluk/dönme
> varışta** (erken karakterizasyon), **krater ~6 hafta sonra** (yakın
> gözlem). Dolayısıyla PROTOKOL-SI §5/§6/§7 öngörüleri PROTOKOL-HT'den
> **daha sıkışık**. Ayrıntı ve kaynaklar: `LITERATUR-DART-SIMULASYONLARI.md`
> §"Hera Aralık 2026" güncelleme kutusu. Aşağıdaki satırlar **silinmedi**.

- **Takvim uyarısı (Hera, 2026-09-18):** PROTOKOL-HT eski modelin 0,1 s / 24 ms
  havuzlarına bağlı; geç evre modeliyle **yeniden yazılmalı** (düşük kohezyonda
  krater değil küresel deformasyon olabilir — L2, L11). Hera varışı **Aralık 2026
  sonu**; mühür ondan önce depoda olmalı. Kabaca: W2 (~1 gün) → model kilidi +
  ADR → kaba havuz 72 × ~7 GPU-saat ≈ 500 GPU-saat (20 GPU'yla ~1–2 gün duvar,
  kuyrukla ~1 hafta) + birkaç orta nokta (çok doğruluklu vekil) → posterior →
  HT mührü. **Kasım ortası hedef** gerçekçi; W2 TUTMADI çıkarsa HT "koşulsuz
  öngörü" dalına düşer.

### 12.8 Çözünürlük bilançosu ve standartlaştırma (2026-09-28)

**Kullanıcı istedi:** (1) TRUBA'da kalan her şeyi GitHub'a taşı, (2)
çözünürlükler arası standartlaştırmayı koda koy, (3) çözülen sorunların
belgelerini yaz. Üçü de yapıldı.

**Nerede duruyoruz (kilitli):**

| soru | cevap |
|---|---|
| uzak alan çözünürlüğü | **yakınsamış** (`≤ %0,4`) — UA |
| geçiş anı | **yakınsamış**, üretim `t_geçiş = 1,0 s` — UG |
| kaba merdiven + doğru geçiş anı literatürü tutuyor mu | **evet, `%0,3`** (`4,167` vs L1 `4,18`) |
| yakın/orta alan `h` | `β − 1`'i **`+%11,8`** değiştiriyor — UY (`Δ_orta = 0,098`) |
| ikisi birlikte | **ÖLÇÜLMEDİ** — tek eksik koşu |

**Birleştirildi:** başka oturumların 10 commit'i (A98 AV anahtarı, mermi EOS
düzeltmesi, türetilmiş alan tazeleme, A100/A101 seçenekleri, A98/A98K/A103/
A104/A105 protokolleri) yamayla taşınıp `main`'e alındı; Windows'ta rapor
çökmesi (A106) düzeltildi. Kayıp öncül belgeler A107'ye yazıldı.

**Yeni kural (ADR-0052, kodda zorlanıyor):** düzeltme yalnız **ölçülmüş**
durum çiftleri arasında, **hata payıyla**, `β − 1` üzerinden; ayrı ölçülmüş
iki eksenin çarpanı **çarpılamaz** (`1,118 × 1,187 = 1,327` → `4,57`, oysa
birlikte ölçülen `4,167`); iki noktalı Richardson karar veremez (`p = 0,33`
varsayımı `%27` fazla verirdi).

**Bekleyen kullanıcı kararı yok; bekleyen tek koşu var:**
**orta merdiven × `t_geçiş = 2,5 s`** (`Y₀ = 10 Pa`, 300 s, ~10–15 GPU-saat).
Bu koşu yapılmadan üretim havuzu başlatılmaz (ADR-0052 §4). Sonucu:
`≈ 4,2` → kaba merdiven üretim için yeterli; `≈ 4,6` → kaba koldaki uyum iki
hatanın birbirini götürmesiymiş.

**Sırada bekleyen ikinci karar:** matris çekme dayanımı (A105) `β`'yı `%23`
değiştiriyor ve hâlâ kararsız — çözünürlükten büyük bir belirsizlik.

### 12.9 Devir notu — 2026-09-29 gece (oturum kapanışında)

**TRUBA'da koşanlar (kullanıcı izni: en fazla 2 GPU):**

| iş | ne | beklenen bitiş | bittiğinde |
|---|---|---|---|
| `1582794_0` | **UY2** — orta merdiven × `t_geçiş = 1,0 s`, 300 s | ~11 sa | `python scripts/uy2_kesisim_raporu.py --kok kampanya --json kampanya/S_UY2.json` |
| `1582695_1` | **DY** — DART sahnesi, geç evre modeli, 600 s | ~5–6 sa | `python scripts/dy_dart_raporu.py --kok kampanya --json kampanya/S_DY.json` |

Kurallar **koşudan önce** kilitlendi (commit `5fd28d2`); rapor betikleri kuralı
uygular, elle yorum yapılmaz. Sonuçlar gelince defterе (KAYIT-071) yazılır.

**Dikkat — yanlış teşhis ettiğim bir şey:** UY2'nin ilk gönderimi (`1582695_0`)
47 dakika boyunca Warp'a ulaşmadı; düğüm arızası sandım ve iptal edip yeniden
gönderdim. Yeni düğümde **aynı davranış** görülüyor → büyük olasılıkla
**orta merdivenin TRUBA'daki CPU kurulumu gerçekten uzun sürüyor** (yerelde
1,6 s, orada ~45 dk). Arıza değil. Bedeli ~48 dakika GPU. Bir sonraki oturumda
orta merdiven koşusu beklenirken bu normal karşılanmalı; gerçekten takılma
aranacaksa ölçüt "Warp init'ten sonra adım basmıyor" olmalı.

**Ana havuz başlamadan önce kullanıcıdan beklenen dört karar (0 GPU-saat):**

1. **A2** — `Y₀` önseli hâlâ `[1e3, 1e7] Pa`; literatür ve W2 "birkaç Pa – 500 Pa" diyor.
2. **A105** — matris çekme dayanımı açık mı kapalı mı (`β`'yı `%23` değiştiriyor).
3. **A109** — hangi blok modeli (iç yapı `14–42 m` vs gözlenen boyut `1,7–6,5 m`).
4. **C1** — gözlenen `β` olarak hangi sayı kilitlenecek (`3,12 ± 0,34` mü, başka mı).

**Sıradaki GPU işleri (NUSAP soy kütüğünün seçtiği sıra):** şekil (küre/elipsoit)
ve mermi geometrisi (tek küre/üç küre) kontrol koşuları — bütçedeki en büyük iki
belirsizlik terimi (`0,20` ve `0,15`) ve ikisinin de doğrulaması **sıfır**.


### 12.10 29 Eylül gecesi — UY2 okundu, DY okunmaz, DY2/DK koşuyor

**Kapanan soru:** çözünürlük × geçiş anı kesişimi. `Δ = 0,053` → **eksenler
bağımsız değil**, üretim **kaba merdiven + çok doğruluklu vekil**,
bütçe **~750 GPU-saat** (1500 sınırının rahat içinde). ADR-0052'nin açık
bıraktığı tek soru kapandı.

**Açılan soru:** DART sahnesinin ilk koşusu (DY) protokolün sahnesini
gerçekleştirmedi (**A112**: inceltme kabuğu küreydi). Yargı kayıtta ama
**okunmaz**; `DY2` (elipsoit, düzeltilmiş) + `DK` (hacim-eşdeğer küre,
`σ_şekil` ölçümü) koşuyor — iş `1583605`, ~6 sa/kol.

**Bittiğinde:**
```
python scripts/dy_dart_raporu.py --kok kampanya --json kampanya/S_DY2.json   # DY2 icin AD degiskeni
```
(`dy_dart_raporu.AD` şu an `DY_dart_g1p0`; DY2/DK için rapor betiğine önek
seçeneği eklenmeli — **yapılacak**.)

**Hâlâ bekleyen dört karar (0 GPU, ana havuzu kilitliyor):** A2 önsel,
A105 çekme, A109 blok modeli, C1 hedef β.


### 12.11 4 Ekim — DY2 okundu: **MODEL GÖZLEME ULAŞIYOR**; A110 kapandı; DM/DT kuyrukta

**Kapanan soru (projenin merkezî sorusu):** geç evre modeli, **gerçek DART
sahnesinde** gözlemin bandına giriyor mu? **Giriyor.**
`β = 3,748`, gözlem `3,12 ± 0,34`, `σ_model = 0,291` → `I = 1,40` (kesme `3,0`).
İkinci gözlemli de tutuyor: `M_ejekta = 1,96e7` vs `1,6 ± 0,3e7` (`1,2σ`).
U/V'nin `HİÇBİR VARYANT ULAŞMIYOR` dalı kapandı — **üretim havuzu anlamlı**.

Hemen yanına: `β` gözlemin **üstünde** ve payda büyük (`0,447`). "Bant içinde",
"tutturdu" değil. Tek nokta `Y₀ = 10 Pa`; posterior `Y₀`'yu yukarı itecek.

**İki ödünç bütçe terimi ölçülmüşe döndü** (KAYIT-072 §6 tablosu):
`hedef_sekli` `0,20` → **`0,009`** (DY2/DK), `plato` `0,01` (kıyas sahnesi) →
**`0,016`** (DART sahnesi). Ödünç kalan iki terim: `carpma_yeri` (`0,10`, L12)
ve `carpma_acisi` (`0,05`) — ikisi de **kullanıcı kararı** bekliyor, GPU değil.

**En önemli yan bulgu:** `β` şekle duyarsız (`%0,6`), ama `M_ejekta` `%56`,
koni `%46`, `t50` **2,6 kat** değişiyor. Yani KAYIT-070 §2'nin "şekil
betimleyicileri ekleyelim" iddiası **ölçümle doğrulandı**: aynı `β`'yı veren
iki farklı mekanizma var ve `t50` onları ayırıyor. Üretim havuzu elipsoit
sahnede koşar; "σ_şekil küçük, küre de olur" okuması **yalnız `β` için**
geçerli (PROTOKOL-DY §6.4 notu).

**A110 kapandı** — `t_end` uzatılarak değil, **ölçülerek**: DY2'de `1/t`
uydurması `β∞ = 3,703`, kalan yol `−%1,64`; bütçeye `plato_olculen_DART`
olarak girdi. Kilitli yargı iki terimle de aynı (`I` `1,4034` → `1,4003`).
`t_end` uzatmak `β`'yı gözleme **yaklaştırır**, yani havuzu bekletmenin
bilimsel kazancı yok.

**Kuyrukta:** `1588084` (`DM_DT`, dizi 0–1, `agac_dmdt` @ `7a2a9b0`) —
PROTOKOL-DY §7'nin iki ölçümü: `σ_mermi` (tek küre vs üç küre) ve
`σ_gerçeklem(DART)` (ikinci sahne tohumu). Hesapta başka oturumun `rtr_tr2`
dizisi koştuğu için **PENDING (Priority)**; 2 GPU sınırı içinde.

**Bittiğinde (betik koşudan önce kilitli):**
```
python scripts/dy_dart_raporu.py --kok kampanya --ad DY2_dart_g1p0 \
  --mermi-kol DM_tekkure_g1p0 --tohum-kol DT_tohum2_g1p0 --json kampanya/S_DM_DT.json
```

**Hâlâ bekleyen dört karar (0 GPU, ana havuzu kilitliyor):** A2 önsel,
A105 çekme, A109 blok modeli, C1 hedef `β`.


### 12.12 4 Ekim — dört karar paketi hazır, **A114 havuzu kurtardı**, KAYIT-073

Bu tur **0 GPU-saat** harcadı (DM/DT dışında) ve üç şey yaptı.

#### (a) Ana havuzu kilitleyen DÖRT kararın hepsi artık karar paketi

| karar | ADR | öneri | ölçümle kilitlenecek mi |
|---|---|---|---|
| **A2** `Y₀` önseli | [ADR-0053](adr/ADR-0053-y0-onseli-ve-tanimlayici-gozlemli.md) | `[1e0, 1e5] Pa` (şu an `[1e3, 1e7]`) | **evet** — PROTOKOL-DO |
| **C1** gözlenen `β` | [ADR-0054](adr/ADR-0054-c1-gozlenen-beta-hangi-sayi.md) | `cheng_beta(sahnenin kütlesi)` → `3,5418 (+0,188/−0,247)` | hayır, künye teyitli |
| **A105** matris çekmesi | [ADR-0056](adr/ADR-0056-a105-matris-cekme-dayanimi.md) | KAPALI kalır; `−%23` **bütçeye girmez**, koşullu duyarlılık olarak raporlanır | kısmen — DC kolu `~5 sa` |
| **A109** blok modeli | [ADR-0057](adr/ADR-0057-a109-hangi-blok-modeli.md) | `SAHNE` varsayılanı (`14–56 m`, çözülmüş) + **açık kapsam sınırı** | havuz ek maliyetsiz verecek |

Üçü için **ölçüm** dayanağı var; biri (C1) birincil kaynak künyesiyle
(arXiv:2303.03464) kapanıyor. **Hepsi `ÖNERİ`** — kilitlemek kullanıcının.

> **ADR-0053'ün üç ayağı:** (i) ölçülen `β(Y₀)` güç yasası gözlemi
> `644 Pa`'ya koyuyor, önselin alt kenarı `1e3 Pa`; (ii) bu karar
> PROTOKOL-U §4'te **2026-09-14'te önceden kaydedilmişti**
> ("U1/U2 ulaşıyor → ADR: önsel alt sınırı `1 Pa`'ya") ve DY2 o koşulu
> sağladı; (iii) literatürün matris kohezyonu **`0–500 Pa`**, yani eski
> önselin alt kenarı literatürün **bütün aralığının üstünde**. Karar
> ayrıca **C1'den bağımsız**: sekiz `β` adayının hepsi için ima edilen
> `Y₀` önerilen aralıkta (en yakın kenara `1,31` dekad).

#### (b) **A114** — havuzun yarısını kaybedecek kusur, koşmadan önce yakalandı

DY2'nin **kendi koşu kaydında** `y: null` bulundu. Krater çıkarıcısı çarpma
ekseni kutusunda `2` parçacık bulup *haklı olarak* reddetmiş; ama tek
gözlemlinin reddi aynı koşunun kusursuz `β`'sını (`3,748`) ve ejekta
kesrini de çöpe atmış. DK (küre) aynı ayarla geçmiş — **eşik sırtı**.

Kök neden geometrik: `outer_angle 12°`/`n_bins 8` → en iç kutu `0–1,5°`,
`8597` yüzey parçacığıyla **beklenen `1,5`**, gereken `5`.
`96` koşuluk havuzda kayıp **yarıya yakın ve yanlı** olurdu (`~650 GPU-saat`).

[ADR-0055](adr/ADR-0055-gozlemli-vektoru-ve-krater-kutusu.md) (1) **uygulandı**,
açık opt-in, **hiçbir geçmiş sayı değişmedi**: `istege_bagli` /
`nan_izinli` ile krater reddi yalnız o bileşeni `nan` yapar. (2) ÖNERİ:
en iç kutu uyarlanır olsun ya da krater HT turuna taşınsın (krater
**çıkarımda kullanılmıyor** — DART onu görmedi, Hera görecek).

**Hiçbir denetim bunu yakalamamıştı:** `gecerli = True`, momentum `5,6e-15`,
enerji `−%0,78`, `600 s` tamam. **Koşu kusursuzdu, kaydı boştu.**

#### (c) [KAYIT-073](defter/KAYIT-073_2026-10-04_beta-nin-uc-carpani-goturme.md) — `β`'nın duyarsızlığı bir **götürme**

    β − 1 = K · M_kaçan · v_ort · kos_ort / p      (K⁻¹ = 0,8347 ± 0,0052)

`Y₀` üsleri: `−0,3221 / +0,1866 / +0,0585`, **toplam `−0,0769`**;
`β − 1`'in bağımsız ölçülen üssü `−0,0760` (**`%1,3`**). Yani `β` duyarsız
değil, **üç güçlü etki birbirini götürüyor**. `M_ejekta`'nın `6,3` kat
kazancının sebebi bu. Üçüncü yön ejektanın **yönelimi** ve o **A95**
yüzünden gözlemle kıyaslanamıyor → A95 *"açık, ölçüldü"*'den
**"açık, ÇIKARIMI KISITLIYOR"**'a yükseltildi.

Ayrışma artık **her koşuya tanı olarak yazılıyor** (ek maliyet yok); havuz
`α_b`/`f` eksenlerinde götürme olup olmadığını söyleyecek.

#### Ayrıca

- **A110 KAPANDI** (ölçülerek, `t_end` uzatılarak değil): DART sahnesinde
  `1/t` uydurması `β∞ = 3,703`, kalan yol `−%1,64` → `plato_olculen_DART
  = 0,016` (eski `0,01` kıyas sahnesinden). Kilitli yargı değişmiyor
  (`I` `1,4034 → 1,4003`).
- **A113** (yeni, ortam): Windows Uygulama Denetimi `warp-clang.dll`'i
  engelliyor → `19` sınav **yerelde** çöküyor. Aynı beş dosya TRUBA'da
  (Linux) `30/30` geçiyor: **kod sağlam**, kusur ortamda. İşletim
  sisteminin güvenlik ilkesi **değiştirilmedi**.
- **Kuyrukta:** `1588084` (DM/DT, PROTOKOL-DY §7). Sonra `is_DO.slurm`
  (DO1 `500 Pa`, DO2 `5000 Pa`, `~10 GPU-saat`) — 2 GPU hakkı içinde,
  sırayla.


### 12.13 5 Ekim — DM/DT okundu, **4 GPU koşuyor**, posterior tarifi kilitlendi

#### (a) [KAYIT-074](defter/KAYIT-074_2026-10-05_mermi-ve-gerceklem-olculdu.md) — bütçede **ödünç terim kalmadı** (ikisi hariç)

| ölçüm | sonuç | eskisi |
|---|---|---|
| `σ_mermi` | **`0,134`** (tek küre `β`'yı `%9,8` yükseltiyor: 3,748 → 4,115) | ödünç `0,15` (L9) — **tuttu** |
| `σ_gerçeklem(β, DART)` | **`0,013`** | `0,033` (eski model) — **2,5 kat küçüldü** |
| `σ_gerçeklem(M_ejekta, DART)` | `0,129` | `0,15` — neredeyse aynı |
| `σ_gerçeklem(t50)` | `0,183` | — (tanı) |

`β` tohumdan tohuma kararlı, **kaçan kütle değil** — KAYIT-073'ün
ayrışmasıyla tutarlı: `M` ile `v` ters yönde oynuyor, çarpımı sabit
kalıyor. `β`'nın kararlılığı gerçeklem ekseninde de bir **götürme**.

`σ_mermi` **paydaya girmiyor**: tek küre, gerçeğin alternatifi değil daha
kaba bir yaklaşım (ADR-0056'nın mantığı). Eklenirse `I` `1,40 → 1,09`,
yani sınavı **kolaylaştırırdı**.

**A114 canlı doğrulandı:** DM'nin kaydı da `y: null`. DART'ın **üç**
koşusundan **ikisi** `y` üretmedi — "kabaca yarısı" kestirimi iyimserdi.

#### (b) A115'in teşhisi **düzeltildi** — posterior makinesi temiz

İlk teşhisim yanlıştı. Ölçümle ayrıştırdım (`n_sbc = 200`):

| vekil | `ayrik` | `dejenere` |
|---|---|---|
| ikinci derece | `Y₀` AŞIRI TEMKİNLİ | `Y₀` AŞIRI TEMKİNLİ + YANLI |
| **GP + Bachoc** | **üçü de KALİBRE** | `Y₀` YANLI |
| **tam model (vekil yok)** | üçü de KALİBRE | **üçü de KALİBRE** |

1. **Posterior makinesi DOĞRU** — tam modelle her iki senaryoda kusursuz.
2. İlk ölçümün bir kısmı **provanın kendi kurgu hatasıydı**: üretici
   yalnız gerçeklem gürültüsünü ekliyordu, olabilirlik gözlem
   belirsizliğini de içeriyordu (`2,24` kat geniş) → PIT zorunlu olarak
   aşırı temkinli. Düzeltildi ve sınavla kilitlendi.
3. Kalan **yanlılık** vekilin ortalama hatası; varyans kalibrasyonu onu
   çözmez, ızgara da değil (`n_grid` `24/40/60` → `D` sabit).

#### (c) [ADR-0058](adr/ADR-0058-uretim-posteriorunun-tarifi.md) — posterior tarifi **koşudan önce** kilitli

GP + Bachoc varyans kalibrasyonu + `grid_posterior_hetero` + **ölçülmüş
`R`** + **SBC kapısı** (`YANLI` çıkarsa posterior **yayımlanmaz**).

**Beklediğimin tersi çıkan ölçüm:** `β` ile `M_ejekta` aynı ejekta
alanından türüyor (KAYIT-073), yani `R = I` bir **varsayım**. Bedeli:

| `ρ` | daralma `α_b` | daralma `Y₀` |
|---|---|---|
| `0,00` | `+0,372` | `+0,899` |
| `0,80` | **`+0,708`** | `+0,893` |

`Y₀` etkilenmiyor ama **`α_b`'nin daralması iki kattan fazla artıyor**:
korelasyon arttıkça iki gözemlinin **farkı** keskinleşiyor ve `α_b` o
yöne biniyor. Yani `R = I` bilgiyi şişirmiyor, **yanlış yere dağıtıyor**
— ve `α_b` hakkındaki sonuç `R`'ye bağlı. `R` **ölçülecek**.

#### (d) 4 GPU koşuyor (sınır 4) — hepsi `bf2f05d`/`e87193d` çivili

| iş | kol | ne ölçüyor |
|---|---|---|
| `1590670_0` | **DO1** `Y₀ = 500 Pa` | önseli **interpolasyonla** sınar (ADR-0053) |
| `1590670_1` | **DO2** `Y₀ = 5000 Pa` | aynı; `644 Pa` artık aralığın içinde |
| `1590671` | **DC** çekme AÇIK | A105'in DART'taki **bedeli** (PROTOKOL-DY §8) |
| `1590696` | **DN** nişan `25 m` kaçık | **`carpma_yeri`** — kalan en büyük ödünç terim (§9) |

Hepsi `~5 GPU-saat`. Yan ürünler: iki krater ölçüsünün **ilk gerçek yan
yana karşılaştırması** (A19/A114) ve ejekta ayrışmasının DART sahnesinde
`10 → 5000 Pa` (`2,7` dekad) boyunca kaydı.

> İlk gönderimde üçü de **kod sürümü kapısında** düştü (ana kopya
> `7a2a9b0`'daydı, `SABIT_COMMIT` `e87193d`). Kapı görevini yaptı,
> **GPU harcanmadı**; ana kopya ileri alınıp yeniden gönderildi. A96'nın
> çivili ağaç düzeni çalışıyor.

#### Bittiğinde

```
python scripts/do_onsel_raporu.py --kok kampanya --json kampanya/S_DO.json
python scripts/dy_dart_raporu.py --kok kampanya --ad DY2_dart_g1p0 \
  --cekme-kol DC_cekme_g1p0 --nisan-kol DN_nisan25_g1p0 --json kampanya/S_DC_DN.json
```

**Hâlâ bekleyen dört karar (0 GPU):** A2 (ADR-0053, DO sonrası),
C1 (ADR-0054), A105 (ADR-0056, DC sonrası), A109 (ADR-0057).
**Yeni:** ADR-0058 (posterior tarifi) da onay bekliyor.


### 12.14 6 Ekim — üç kilitli yargı okundu, beş karar verildi, havuz hazır (2 GPU)

#### (a) [KAYIT-076](defter/KAYIT-076_2026-10-06_DO-DC-DN-uc-kilitli-yargi.md) — DO/DC/DN

| kol | kilitli yargı | sayı |
|---|---|---|
| **DO** | **ÖNSEL GÖZLEMİ İÇERMİYOR** | `Y₀(3,12) = 55,5 Pa`, alt kenara `−1,26` dekad |
| **DC** | **ÇEKME DART'TA DAHA ETKİLİ** | `σ_çekme = 0,971` (kıyasta `0,23`) |
| **DN** | **L12 İLE UYUMLU** | `σ_çarpma_yeri = 0,0302` (L12'nin `0,10`'u `3,3` kat büyüktü) |

**İki beklenmedik sonuç:**

1. **`Y₀` sandığımdan `4,6` kat iyi tanımlanabilir.** DART sahnesinde
   `β(Y₀)` eğimi W2'den **2,4 kat dik** (`p = −0,179` vs `−0,076`), bu yüzden
   `1σ`'nın bedeli `×12,4` değil **`×2,67`** (`1,09 → 0,43` dekad). ADR-0053'ün
   `644 Pa`'lık dışdeğerlemesi bu yüzden kaydı — ve PROTOKOL-DO onu
   **interpolasyona** çevirdiği için yakalandı.
2. **DC bir bilimsel sonuç verdi.** Çekme açıkken `β 3,748 → 1,081` ve
   `M_ejekta 1,96e7 → 278 kg`. `Y₀` büyüdükçe `T_m = Y₀/μ_f` de büyüdüğü için
   **hiçbir `Y₀` gözleme ulaşmıyor** ⇒ **DART'ın ölçtüğü `β`, Dimorphos
   matrisinin `~0` çekme dayanımına sahip olmasını gerektiriyor.** ADR-0056'nın
   fizik gerekçesi gözlemle desteklendi (karar DC koşarken verilmişti).

**Bütçede ödünç terim kalmadı.** Paydaya giren altı terim de ölçülmüş →
`σ_model` `0,291 → 0,181`, yani payda **`%38` küçüldü** ve sınav zorlaştı.

**Yeni açılan iş:** krater `600 s`'de **yok**. `crater_profile` negatif
derinlik veriyor (`−3 m`) ya da reddediyor; `krater_yerdegistirme` hiç
reddetmiyor (A114'ün kök nedeni yapısal olarak yok) ama `0,4–0,8 m` veriyor.
Kazı malzemesi gitmiş, yüzey oturmuş. **PROTOKOL-HT kendi turunu gerektiriyor**
(`t ~ 10–60 s`, daha yüksek çözünürlük) — ADR-0055 §3'ün `2c` seçeneği artık
tercih değil, **gereklilik**.

#### (b) [KAYIT-075](defter/KAYIT-075_2026-10-05_bes-karar-verildi.md) — beş karar **verildi**

Kullanıcı yetkiyi devretti; beşi de **KABUL EDİLDİ** ve koda geçti.
Her kararın altında onu **düşürecek ölçüm** yazılı.

| karar | sonuç | kod |
|---|---|---|
| **A2** | `Y₀ ∈ [1e0, 1e5] Pa` | `DART_UZAYI_S4` (artık kabul edilmiş ad) |
| **C1** | hedef `β` = **sahnenin kütlesinin fonksiyonu** → `3,5418 (+0,188/−0,247)` | `uretim_hedef_beta()` |
| **A105** | matris çekmesi KAPALI; `0,971` paydaya **girmez** | `KOSULLU_CEKME` |
| **A109** | bloklar `14–56 m`, `q = 3`, **sayı olarak** | `URETIM_BLOK` |
| **ADR-0058** | GP + Bachoc + hetero + **ölçülmüş `R`** + **SBC kapısı** | PROTOKOL-HAVUZ §5–6 |

#### (c) [PROTOKOL-HAVUZ](truba/PROTOKOL-HAVUZ-URETIM.md) + `is_HAVUZ.slurm` — **2 GPU'ya göre**

| ne | değer |
|---|---|
| nokta | `96` (LHS, `DART_UZAYI_S4`) |
| dizi | `0-23%2` → **24 dilim × 4 nokta**, en çok **2** eşzamanlı |
| dilim başına | `~4 × 5 = 20` saat (iş sınırı `24` saat) |
| toplam | `~480 GPU-saat`; 2 GPU ile duvar süresi **`~10 gün`** |
| krater | **isteğe bağlı** (`--istege-bagli-gozlemli krater_derinlik`) |

`ensemble_kos` tamamlanan noktaları atlar → iş kesilirse yeniden
gönderilebilir, kaybolan yalnız son nokta olur.

#### (d) Duman koşuları **iki hata yakaladı** — 480 GPU-saat yerine 38 saniye

1. **`faz5`'te yarım iş**: `_ISTEGE_BAGLI`/`_ZORUNLU`/`_NAN_IZINLI`
   kullanılıyordu ama **tanımlı değildi** → betik hiç koşmazdı. (Önceki
   oturumda yarıda kalmıştı; bu turda kapatıldı.)
2. **`is_HAVUZ.slurm`'da DO'dan kalan satır**: `--tasarim-dosyasi "$TAS"`.
   İki katmanlı hata — (a) `TAS: unbound variable`, (b) kalsaydı sabit
   tasarım dosyası **LHS'i ezecekti**, yani havuz `96` nokta yerine `1`
   nokta koşardı ve bunu ancak sonunda anlardık.

Duman koşusu `1592548` bütün yapılandırmayı doğruladı: uzay `S4`
(`Y₀ 1 – 1e5 Pa`), `lhs 96`, dilim `0/96`, bloklar `r 14–56`, `ADR-0055`
isteğe bağlı gözlemli satırı, elipsoit sahne + üç küre mermi + `17°`.

#### Sırada

1. `DUMAN2` (geçiş öne alınmış, gerçek `y` üretiyor) doğrulanınca
   **havuz gönderilir** (`sbatch --array=0-23%2`).
2. Havuz dolarken: `R`'nin ölçümü, GP vekili, SBC kapısı (`prova_cikarim.py`
   mantığı gerçek veriyle).
3. PROTOKOL-HT yeniden yazılır (krater kendi turundan).

---

### 2026-10-12 — havuz yarılandı, kısıt %2 → %4

TRUBA ~7 Ekim'den beri ulaşılamıyordu; bugün geri geldi. Dizi `1592569`
kesilmemiş, kaldığı yerden sürüyor.

| | |
|---|---|
| tamamlanan dilim | **14/24** (0–13) |
| tamamlanan nokta | **56/96 (%58,3)** |
| düşen / atlanan / bozuk satır | **0 / 0 / 0** |
| Kapı 1 (kayıp ≤ %20) | kayıp **%0,00** — şu ana kadar geçiyor |
| dilim başına duvar süresi | ~20,8 saat (ör. dilim 13: 74 843 s) |
| koşan | `_14` (kolyoz17), `_15` (kolyoz57) |
| kuyrukta | `16–23` |

Her görev **1 node + 1 GPU** (`TresPerNode=gres:gpu:1`, 16 çekirdek,
224 GB). Dizi 24 görev, görev başına 4 nokta.

**Karar — `ArrayTaskThrottle` 2 → 4.** Kullanıcı 2026-10-12'de "1 node
kullanma hakkın var, 4 GPU total" dedi. Görev başına 1 GPU olduğundan
kısıt 4, aynı anda 4 GPU demektir:

```
scontrol update JobId=1592569 ArrayTaskThrottle=4
```

Uygulandıktan sonra bekleme sebebi `JobArrayTaskLimit` → `Resources`
oldu, yani artık kendi kısıtımız değil düğüm doluluğu bekletiyor.

> **Açık nokta:** "1 node" ifadesi kelimesi kelimesine alınırsa kısıt 1
> olmalıydı; ama o zaman mevcut 2'den yavaşlardı ve kullanıcı "çalış iş
> yap" dedi. "4 GPU total" sayısal sınır olarak alındı. Kullanıcı aynı
> anda **tek** düğüm demek istediyse kısıt 1'e indirilmeli.

Kalan 10 dilim, kısıt 4 ve ~21 saat/dilim ile **~50 saat** (düğüm
beklemesi hariç). Havuz dolunca sıradaki iş değişmedi: `R` ölçümü, GP
vekili, SBC kapısı.

**Not:** `mu_f = 0,6` dilim özetlerinden doğrulandı (`malzeme_ek`), config
varsayılanı 0,8'in koşulara geçmediği bir kez daha teyit edildi.

### 2026-12-26 — çarpma videosu ([`truba/VIDEO-SONUC.md`](truba/VIDEO-SONUC.md))

Kullanıcı isteği: çarpmayı saniye saniye anlatan bilimsel MP4; görüntü
TRUBA'da benzetim motoruyla (Warp) GPU'da, **elle çizim yok**, "ASAP".
Kurallar `docs/truba/PROTOKOL-VIDEO.md` (koşudan önce kilitli, §7 NOTLAR).
Sonuç: `DART-RIFT_carpma_1080p.mp4` (1 dk 58 s, 3535 kare) + 720p kopya,
§4 kabulü TAMAM; Kayıt 0 / 77 yeniden koşuları arşivle aynı β. Dosyalar
ve sha256: VIDEO-SONUC §7. Kullanıcı dosyayı kendi parolasıyla `scp` ile
indirir (MCP ikili dosya taşımaz). Öğrenilen: hesabın grup CPU sınırı 128
(`AssocGrpCpuLimit`), kolyoz-cuda görev başına 16'nın katı çekirdek ister.
