#!/bin/bash
#SBATCH -A egitimg16
#SBATCH -p kolyoz-cuda
#SBATCH -J VRENDER
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --time=03:00:00
#SBATCH --exclude=kolyoz19,kolyoz9,kolyoz39
#SBATCH -o /arf/scratch/egitimg16u1/driftclaude/ciktilar/VRENDER_%A_%a.out
#SBATCH -e /arf/scratch/egitimg16u1/driftclaude/ciktilar/VRENDER_%A_%a.err

# VIDEO 2/3 -- benzetim karelerinden GPU isin izleme + kurgu + libx264.
# Her dizi gorevi bir PARCA (bir ya da birkac sahne) uretir; parcalar
# `video_kurgu.py birlestir` ile (-c copy) tek MP4'e eklenir.
#   gonderim:  sbatch --array=0-2 --export=ALL,AGAC=<agac> is_VIDEO_RENDER.slurm
#   onizleme:  ... --export=ALL,AGAC=<agac>,ONIZLEME=40,OLCEK=0.5  (PNG yazar)
# Goruntuler benzetimin kendi kareleridir; kural: PROTOKOL-VIDEO.md §4.
# ZORUNLU_EXPORT: AGAC

set -uo pipefail
KOK=/arf/scratch/egitimg16u1/driftclaude
mkdir -p "$KOK/ciktilar" "$KOK/video/render"
module load apps/truba-ai/gpu-2024.0
if [ -z "${AGAC:-}" ]; then echo "HATA: AGAC verilmedi"; exit 2; fi
if [ -n "$(git -C "$AGAC" status --porcelain --untracked-files=no)" ]; then
  echo "HATA: AGAC kirli"; exit 92; fi
AGAC_COMMIT=$(git -C "$AGAC" rev-parse HEAD)
export PYTHONPATH="$KOK/pylib:$AGAC/src"
export WARP_CACHE_PATH="$KOK/.warp_cache_render$SLURM_ARRAY_TASK_ID"
source "$KOK/ortak_bas.sh"
if ! python -c 'import sys, warp as wp; wp.config.log_level = wp.LOG_WARNING; wp.init(); sys.exit(0 if wp.is_cuda_available() else 1)'; then
  echo "TESISAT SINAVI DUSTU: Warp CUDA baslatamadi (host $(hostname))"; exit 91; fi
cd "$AGAC"

i=$SLURM_ARRAY_TASK_ID
PARCALAR=("S0,S1" "S2,S3" "S4" "S5" "S6" "S7" "S8" "S9")
if [ "$i" -ge "${#PARCALAR[@]}" ]; then echo "HATA: gorev $i tanimsiz"; exit 3; fi
A="$KOK/video/anlik"
CD="$A/ab1.035593_Y159.731_f0.050000"
K0="$A/ab1.026106_Y28.2969_f0.476135"
K77="$A/ab1.097576_Y3.41552_f0.329048"
DURUM=$(ls "$KOK"/video/VIDEO_CD_kip.durumlar/nokta_*.npz 2>/dev/null | head -1)
EK=()
[ -f "$KOK/video/VIDEO_CD_kip.jsonl" ] && EK+=(--jsonl "$KOK/video/VIDEO_CD_kip.jsonl")
[ -n "$DURUM" ] && EK+=(--durum "$DURUM")
if [ "${PARCALAR[$i]}" = "S8" ]; then
  EK+=(--karsi "$K0" "$K77" --karsi-jsonl "$KOK/video/VIDEO_kayit00.jsonl" "$KOK/video/VIDEO_kayit77.jsonl")
fi
if [ -n "${ONIZLEME:-}" ]; then
  CIKTI="$KOK/video/render/onizleme_${SLURM_ARRAY_JOB_ID}_$i"
  EK+=(--onizleme "$ONIZLEME" --olcek "${OLCEK:-0.5}" --spp "${SPP:-4}" --ao "${AO:-4}")
else
  CIKTI="$KOK/video/render/parca_$i.mp4"
  EK+=(--spp "${SPP:-32}" --ao "${AO:-16}")
fi
echo "VRENDER/$i sahne=${PARCALAR[$i]} kod: $AGAC_COMMIT cikti: $CIKTI"
python scripts/video_kurgu.py ciz --anlik "$CD" --ad CD_kip --sahne "${PARCALAR[$i]}" \
    --cikti "$CIKTI" "${EK[@]}"
rc=$?
echo "VRENDER/$i rc=$rc"
exit $rc
