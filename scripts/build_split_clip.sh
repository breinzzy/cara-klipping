#!/bin/bash
# Contoh generik: bangun klip split vertikal 1080x1920 dari satu file sumber.
# Facecam di atas (1080x615), gameplay di bawah (1080x1305).
# Sesuaikan crop dengan posisi facecam yang TERUKUR di frame sumber lo.
set -e

SRC="${1:?pakai: build_split_clip.sh sumber.mp4}"
OUT="${2:-clip_split.mp4}"

# Crop facecam di sumber: lebar:tinggi:x:y (contoh: facecam kiri, y 300-448)
FACE_CROP="260:148:0:300"
# Crop gameplay: mulai sesudah facecam supaya tidak kepotong.
# Lebar 596 dari 1280 = zoom 1,8x. Geser x per segmen kalau aksi pindah.
GAME_CROP="596:720:340:0"

# Segmen: "mulai durasi" dalam detik ke file sumber.
# Susun jadi arc pendek, total di bawah 60 detik untuk Shorts.
SEGMENTS=(
  "7 7"
  "40 9"
  "124 9"
  "176 11"
)

TMPDIR_BUILD="$(mktemp -d)"
i=0
for s in "${SEGMENTS[@]}"; do
  set -- $s
  ffmpeg -y -v error -ss "$1" -t "$2" -i "$SRC" -filter_complex \
    "[0:v]split=2[game][face];\
[game]crop=${GAME_CROP},scale=1080:1305,setsar=1[gb];\
[face]crop=${FACE_CROP},scale=1080:615,setsar=1[fc];\
[fc][gb]vstack,setsar=1,fps=30[vout]" \
    -map "[vout]" -map 0:a -r 30 -c:v libx264 -preset veryfast -crf 21 \
    -c:a aac -b:a 128k -movflags +faststart "$TMPDIR_BUILD/seg_$i.mp4"
  echo "file '$TMPDIR_BUILD/seg_$i.mp4'" >> "$TMPDIR_BUILD/concat.txt"
  i=$((i+1))
done

ffmpeg -y -v error -f concat -safe 0 -i "$TMPDIR_BUILD/concat.txt" -c copy "$OUT"
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=width,height,codec_name \
  -of default=noprint_wrappers=1 "$OUT"
echo "DONE $OUT"
