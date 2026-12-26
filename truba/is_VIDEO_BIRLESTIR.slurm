#!/bin/bash
#SBATCH -A egitimg16
#SBATCH -p kolyoz-cuda
#SBATCH -J VBIRLES
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --cpus-per-task=16
#SBATCH --gres=gpu:1
#SBATCH --time=00:40:00
#SBATCH --exclude=kolyoz19,kolyoz9,kolyoz39
#SBATCH -o /arf/scratch/egitimg16u1/driftclaude/ciktilar/VBIRLES_%j.out
#SBATCH -e /arf/scratch/egitimg16u1/driftclaude/ciktilar/VBIRLES_%j.err

# VIDEO 3/3 -- render parcalarini (is_VIDEO_RENDER, 4 gorev) tek MP4'e
# ekler (-c copy), 720p paylasim kopyasi uretir ve PROTOKOL-VIDEO §4 kabul
# denetimini video/render/VIDEO_KONTROL.txt'ye yazar (beklenen sayilir:
# 3 kosu x 1135 kare, 3 JSONL satiri, 4 parca; eksik olan "EKSIK" yazilir).
#   gonderim: sbatch --dependency=afterok:<render_dizi_id> \
#               --export=ALL,AGAC=<agac> is_VIDEO_BIRLESTIR.slurm
# GPU kullanilmaz; kuyruk (kolyoz-cuda) ve ortak_bas.sh GPU'lu dugum ister.
# ZORUNLU_EXPORT: AGAC

set -uo pipefail
KOK=/arf/scratch/egitimg16u1/driftclaude
mkdir -p "$KOK/ciktilar" "$KOK/video/render"
module load apps/truba-ai/gpu-2024.0
if [ -z "${AGAC:-}" ]; then echo "HATA: AGAC verilmedi"; exit 2; fi
if [ -n "$(git -C "$AGAC" status --porcelain --untracked-files=no)" ]; then
  echo "HATA: AGAC kirli"; exit 92; fi
export PYTHONPATH="$KOK/pylib:$AGAC/src"
source "$KOK/ortak_bas.sh"
cd "$AGAC"

R="$KOK/video/render"
FF="$(dirname "$(command -v python)")/ffmpeg"
FP="$(dirname "$(command -v python)")/ffprobe"
PARCALAR=("$R/parca_0.mp4" "$R/parca_1.mp4" "$R/parca_2.mp4" "$R/parca_3.mp4")
SON="$R/DART-RIFT_carpma_1080p.mp4"
PAYLAS="$R/DART-RIFT_carpma_720p.mp4"

eksik=0
for p in "${PARCALAR[@]}"; do
  if [ ! -s "$p" ]; then echo "EKSIK PARCA: $p"; eksik=1; continue; fi
  echo "parca $(basename "$p"): $("$FP" -v error -select_streams v:0 -count_frames \
    -show_entries stream=width,height,r_frame_rate,pix_fmt,profile,nb_read_frames -of csv=p=0 "$p")"
done
if [ "$eksik" -ne 0 ]; then echo "VBIRLES: parca eksik, birlestirilmedi"; exit 96; fi

python scripts/video_kurgu.py birlestir --cikti "$SON" "${PARCALAR[@]}" || exit 97
"$FF" -y -loglevel error -i "$SON" -vf scale=1280:720:flags=lanczos -c:v libx264 \
  -preset slow -crf 23 -pix_fmt yuv420p -profile:v high -movflags +faststart "$PAYLAS" || exit 98

python - "$KOK" "$AGAC" "$SON" "$PAYLAS" <<'EOF'
import json
import subprocess
import sys
from pathlib import Path

kok, agac, son, paylas = (Path(a) for a in sys.argv[1:5])
sys.path.insert(0, str(agac / "scripts"))
from video_kurgu import BETA_ARSIV, M_REF  # noqa: E402

ffprobe = Path(sys.executable).parent / "ffprobe"
kod = subprocess.check_output(["git", "-C", str(agac), "rev-parse", "HEAD"], text=True).strip()
satir = ["VIDEO_KONTROL -- PROTOKOL-VIDEO §4 kabulu (beklenen sayilir)", f"kod: {kod}", ""]
tamam = True
kosular = {"CD_kip": "ab1.035593_Y159.731_f0.050000",
           "kayit00": "ab1.026106_Y28.2969_f0.476135",
           "kayit77": "ab1.097576_Y3.41552_f0.329048"}
for ad, dizin in kosular.items():
    oz = json.loads((kok / "video" / "anlik" / dizin / "ozet.json").read_text())
    kare_tamam = oz["yazilan"] == oz["beklenen"] == 1135 and oz["eksik_simdilik"] == 0
    jl = kok / "video" / f"VIDEO_{ad}.jsonl"
    y = None
    if jl.exists():
        tam = [json.loads(s) for s in jl.read_text().splitlines() if s.strip()]
        tam = [s for s in tam if s.get("y") is not None]
        y = tam[-1]["y"] if tam else None
    tamam &= kare_tamam and y is not None
    s = (f"{ad:8s} kare {oz['yazilan']}/{oz['beklenen']} "
         f"(eksik {oz['eksik_simdilik']}) {'TAMAM' if kare_tamam else 'EKSIK'}")
    if y is None:
        s += "  | JSONL: EKSIK"
    else:
        s += f"  | beta = {y[0]:.6f}  kacan kutle = {y[2] * M_REF:.6g} kg"
        if ad in BETA_ARSIV:
            fark = abs(y[0] - BETA_ARSIV[ad]) / BETA_ARSIV[ad]
            s += (f"  | arsiv {BETA_ARSIV[ad]:.6f}  fark %{100 * fark:.3f} -> "
                  + ("YENIDEN KOSU (<= %1)" if fark <= 0.01 else "YENI KOSU (> %1)"))
    satir.append(s)
satir.append("")
for v in (son, paylas):
    o = subprocess.check_output([str(ffprobe), "-v", "error", "-select_streams", "v:0",
                                 "-count_frames", "-show_entries",
                                 "stream=width,height,nb_read_frames:format=duration,size",
                                 "-of", "default=nw=1", str(v)], text=True)
    satir.append(f"{v.name}: " + " ".join(o.split()))
satir.append("")
satir.append("KABUL: " + ("TAMAM" if tamam else "EKSIK -- videodaki etiketlere bak"))
metin = "\n".join(satir) + "\n"
(son.parent / "VIDEO_KONTROL.txt").write_text(metin, encoding="utf-8")
print(metin)
EOF
rc=$?
sha256sum "$SON" "$PAYLAS"
echo "VBIRLES rc=$rc"
exit $rc
