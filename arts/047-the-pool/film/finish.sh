#!/bin/bash
# finish.sh: from the rendered frames (final/f00000.png ..., made by full_render.sh) to the finished reel.
# Takes 30-60 minutes: run it in the background and poll the log, e.g.
#     nohup bash finish.sh > finish.log 2>&1 &        ends with FINISH-DONE or FINISH-FAILED
# Steps (each skips what is already done, so it can be started again):
#   1 sound     mix.py on the picture's clock (pool.py), level raised by GAIN (default 3.0: about -16.6 LUFS)
#   2 pictures  camera pass (comp.py) + code panel (reel.py) for every frame -> reel/f00000.jpg (1080x1920)
#   3 encode    the-pool-ig.mp4: 1080x1920, 30 fps, H.264 high yuv420p, AAC 256k 48 kHz, +faststart, under 85 MB
#   4 preview   the-pool-preview.mp4 under 18 MB (1080x1920, else 720x1280)
#   5 stills    cover.jpg, sheet.jpg, open-0.0.jpg, open-0.5.jpg, open-1.5.jpg
#   6 verify    duration, frame count, first = last frame, brightness curve, loudness and peak
# Settings: GAIN=3.0  CRF=22 (17 gives 172 MB, 21 gives 94 MB, 22 is the best that fits)  COVER_T=8.6  REDO=1 (throw the reel pictures away first, after a change to comp.py/reel.py)
# Test on a few frames:  FRAMES="150 540 900" bash finish.sh   -> everything goes to finish-test/, nothing to out/.
# Needs a python3 with numpy and Pillow (PY=path), ffmpeg, and the recordings cut into wav/ (see mix.py). The films land in out/.
W=$(cd "$(dirname "$0")" && pwd); S=$W
PY=${PY:-python3}
GAIN=${GAIN:-3.0}; CRF=${CRF:-22}; COVER_T=${COVER_T:-8.6}
cd $W || exit 1
fail(){ echo "FINISH-FAILED: $*"; exit 1; }
say(){ echo "$(date '+%H:%M:%S') $*"; }
if [ -n "$FRAMES" ]; then O=$W/finish-test; R=$W/finish-test/reel; else O=$W/out; R=$W/reel; fi
mkdir -p $O $R $S/out
[ -n "$REDO" ] && rm -f $R/*.jpg
N=$($PY frames.py total); END=$($PY -c "import pool; print(pool.END)")
VF="scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
COL="-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"

say "1 sound (gain $GAIN)"
$PY $S/mix.py $S/out/mix-final.wav $GAIN | head -2 || fail "mix.py"
[ -s $S/out/mix-final.wav ] || fail "no sound file"

say "2 pictures"
if [ -z "$FRAMES" ]; then $PY frames.py check final || fail "rendered frames are missing: run full_render.sh"; fi
$PY finish.py reel $R $FRAMES || fail "pictures"

if [ -n "$FRAMES" ]; then                       # the test: the named frames one after the other, with the start of the sound
  ls $R/*.jpg | sed "s/.*/file '&'\nduration 0.5/" > $O/list.txt
  ffmpeg -loglevel error -y -f concat -safe 0 -i $O/list.txt -i $S/out/mix-final.wav -vf "$VF" -r 30 -c:v libx264 -profile:v high -preset medium -crf $CRF $COL \
     -c:a aac -b:a 256k -ar 48000 -shortest -movflags +faststart $O/test.mp4 || fail "test encode"
  ffprobe -v error -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,sample_rate,bit_rate,nb_frames -of compact $O/test.mp4
  i=$(ls $R/*.jpg | head -1); cp $i $O/still.jpg
  say "FINISH-DONE (test: $O)"; exit 0
fi

say "3 encode"
enc(){   # enc CRF OUT
  ffmpeg -loglevel error -y -framerate 30 -start_number 0 -i $R/f%05d.jpg -i $S/out/mix-final.wav -frames:v $N -vf "$VF" -r 30 \
     -c:v libx264 -profile:v high -level 4.2 -preset medium -crf $1 $COL -c:a aac -b:a 256k -ar 48000 -t $END -movflags +faststart $2
}
T=$O/.ig-part.mp4
for c in $CRF $((CRF + 2)) $((CRF + 4)) $((CRF + 6)); do
  enc $c $T || fail "encode"
  mb=$(( $(stat -c %s $T) / 1000000 )); say "crf $c: $mb MB"
  [ $mb -lt 85 ] && break
done
[ $mb -lt 85 ] || fail "still over 85 MB"
nf=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of csv=p=0 $T)
[ "$nf" = "$N" ] || fail "the video has $nf frames, not $N"
mv $T $O/the-pool-ig.mp4

say "4 preview"
prev(){  # prev WIDTH:HEIGHT VIDEO_KBIT
  ffmpeg -loglevel error -y -i $O/the-pool-ig.mp4 -vf "scale=$1:flags=lanczos" -c:v libx264 -profile:v high -level 4.2 -preset slow -b:v ${2}k -maxrate $(( $2 * 3 / 2 ))k -bufsize $(( $2 * 3 ))k \
     -pass 1 -passlogfile $O/.p2 -an -f mp4 /dev/null && \
  ffmpeg -loglevel error -y -i $O/the-pool-ig.mp4 -vf "scale=$1:flags=lanczos" -c:v libx264 -profile:v high -level 4.2 -preset slow -b:v ${2}k -maxrate $(( $2 * 3 / 2 ))k -bufsize $(( $2 * 3 ))k \
     -pass 2 -passlogfile $O/.p2 $COL -c:a aac -b:a 160k -ar 48000 -movflags +faststart $O/.preview-part.mp4
}
kb=$($PY -c "print(int(17.0 * 8000 / $END - 170))")        # what 17 MB leaves for the picture
prev 1080:1920 $kb || fail "preview"
if [ $(stat -c %s $O/.preview-part.mp4) -ge 18000000 ]; then prev 720:1280 $((kb - 150)) || fail "preview 720"; fi
[ $(stat -c %s $O/.preview-part.mp4) -lt 18000000 ] || fail "preview over 18 MB"
mv $O/.preview-part.mp4 $O/the-pool-preview.mp4; rm -f $O/.p2*

say "5 stills"
$PY finish.py still $R $COVER_T $O/cover.jpg
$PY finish.py sheet $R $O/sheet.jpg
for t in 0.0 0.5 1.5; do $PY finish.py still $R $t $O/open-$t.jpg; done

say "6 verify"
for f in the-pool-ig.mp4 the-pool-preview.mp4; do
  echo "$f: $(stat -c %s $O/$f) bytes"
  ffprobe -v error -show_entries format=duration -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,sample_rate,nb_frames,bit_rate -of compact $O/$f
done
$PY finish.py check $R
ffmpeg -hide_banner -nostats -i $O/the-pool-ig.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^ +(I|LRA|Peak):" | tail -3
$PY $S/verify.py $S/out/mix-final.wav $S/out/spec-final.png 2>/dev/null | grep -E "length|seam|row o"
ls -la $O
say "FINISH-DONE"
