#!/bin/bash
#SBATCH -A egitimg16
#SBATCH -p kolyoz-cuda
#SBATCH -J VIDEO
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:1
#SBATCH --time=14:00:00
#SBATCH --array=0-2
#SBATCH --exclude=kolyoz19,kolyoz9,kolyoz39
#SBATCH -o /arf/scratch/egitimg16u1/driftclaude/ciktilar/VIDEO_%A_%a.out
#SBATCH -e /arf/scratch/egitimg16u1/driftclaude/ciktilar/VIDEO_%A_%a.err

set -uo pipefail
KOK=/arf/scratch/egitimg16u1/driftclaude
mkdir -p "$KOK/ciktilar" "$KOK/video"
module load apps/truba-ai/gpu-2024.0

# PROTOKOL-VIDEO (docs/truba/PROTOKOL-VIDEO.md) -- video icin ara an kareleri.
#   - sahne ve fizik HAVUZ ile BIREBIR AYNI (is_HAVUZ.slurm ORTAK satiri);
#     tek fark: LHS yerine ACIK tasarim (tek nokta) + `--video-anlik`.
#   - gozlemci yalniz OKUR (A80); kosu kimligi HAVUZ'la ayni kurala tabi.
#   - 0: duzeltilmis modelin (CD) en olasi ic yapisi (KAYIT-100)
#     1: arsivdeki 0 numarali kosu   (beta 3,82356; KAYIT/rapor Tablo 6)
#     2: arsivdeki 77 numarali kosu  (beta 3,98839)
#     1 ve 2 ARSIVIN YENIDEN KOSUSUDUR: beta arsivle karsilastirilir
#     (video karelerinin arsivdeki benzetimi gosterdiginin sinavi).
# ZORUNLU_EXPORT: AGAC
if [ -z "${AGAC:-}" ]; then echo "HATA: AGAC verilmedi"; exit 2; fi
AGAC_COMMIT=$(git -C "$AGAC" rev-parse HEAD)
if [ -n "$(git -C "$AGAC" status --porcelain --untracked-files=no)" ]; then
  echo "HATA: AGAC kirli"; exit 92; fi
if [ "$(tr -d '[:space:]' < "$KOK/video/SABIT_COMMIT")" != "$AGAC_COMMIT" ]; then
  echo "HATA: AGAC / video/SABIT_COMMIT uyusmuyor"; exit 92; fi
export PYTHONPATH="$KOK/pylib:$AGAC/src"
export WARP_CACHE_PATH="$KOK/.warp_cache_video$SLURM_ARRAY_TASK_ID"
if [ ! -d "$WARP_CACHE_PATH" ] && [ -d "$KOK/.warp_cache_havuz$SLURM_ARRAY_TASK_ID" ]; then
  cp -r "$KOK/.warp_cache_havuz$SLURM_ARRAY_TASK_ID" "$WARP_CACHE_PATH" || true
fi
source "$KOK/ortak_bas.sh"
# 2026-12-26 (1734606_0 ve _2): kolyoz39'daki bir H200 nvidia-smi'de
# GORUNDU ama Warp CUDA'yi BASLATAMADI ("no CUDA-capable device"); ensemble
# noktayi DUSEN sayip rc=0 dondu. Warp'in kendisiyle sina.
if ! python -c 'import sys, warp as wp; wp.config.quiet = True; wp.init(); sys.exit(0 if wp.is_cuda_available() else 1)'; then
  echo "TESISAT SINAVI DUSTU: Warp CUDA baslatamadi (host $(hostname))"; exit 91; fi
cd "$AGAC"

i=$SLURM_ARRAY_TASK_ID
ADLAR=(CD_kip kayit00 kayit77)
TETA=("[1.035593220338983, 159.7312280060254, 0.05]"
      "[1.0261058622031025, 28.296864406724072, 0.47613463318029636]"
      "[1.097576227914972, 3.4155157752847027, 0.32904771986410125]")
if [ "$i" -ge 3 ]; then echo "HATA: gorev $i tanimsiz"; exit 3; fi
AD=VIDEO_${ADLAR[$i]}
TAS="$KOK/video/${AD}_tasarim.json"
echo "{\"theta\": [${TETA[$i]}]}" > "$TAS.$SLURM_JOB_ID.tmp" && mv -f "$TAS.$SLURM_JOB_ID.tmp" "$TAS"

# HAVUZ ile ayni (is_HAVUZ.slurm), --n-lhs/--dilim yerine --tasarim-dosyasi
ORTAK="--akma-kipi ara --matris-cekme-yok --malzeme-kaynagi geometri \
--mermi-h-kipi kendi --mermi-eos aluminyum --ilk-dt-duzelt --komsu-arama bvh \
--dayanim-kesme --yogunluk-tabani --onsel-disi-izin --yercekimi \
--gec-evre-t 1.0 --gec-evre-A 1.0e5 --dondurma-k 3.0 --dondurma-her 200 \
--impuls-log --beta-km --azami-adim 40000000 --adim-bildir 20000 \
--model-sinifi M1 --mermi-kutlesi 579.4 --mermi-hizi 6144.9 \
--mermi-yogunlugu 1000.0 --carpma-acisi 17.0 --mu-f 0.6 --mermi-uc-kure \
--hedef-yari-eksenler 88.5 87.0 58.0 --yigin-yogunlugu 2306.1 \
--spacing 7.0 --kademeler kaba \
--uzay-s4 --tasarim-dosyasi $TAS \
--blok-rmin 14.0 --blok-rmax 56.0 \
--istege-bagli-gozlemli krater_derinlik"

echo "VIDEO/$i $AD theta=${TETA[$i]} kod: $AGAC_COMMIT"
# shellcheck disable=SC2086
python scripts/faz5_ensemble_merdiven.py --device cuda:0 \
    --t-end 600 --root-seed 20260906 --sahne-tohum 20260906 \
    $ORTAK \
    --video-anlik "$KOK/video/anlik" --video-plan saniye \
    --out "$KOK/video/${AD}.jsonl"
rc=$?
echo "VIDEO/$i ($AD) rc=$rc"
# DUSEN nokta sessiz gecmez (kural 8): ensemble rc=0 donse de ozet sayar.
if [ "$rc" -eq 0 ] && ! python -c "import json,sys; o=json.load(open('$KOK/video/${AD}.ozet.json')); sys.exit(0 if o['n_dusen'] == 0 and o['n_tamam'] == 1 else 1)"; then
  echo "VIDEO/$i ($AD): nokta DUSTU ya da tamamlanmadi (ozet.json)"; exit 95; fi
exit $rc
