#!/bin/bash
# The whole film, from nothing to the mp4. Needs python3 with numpy and Pillow, gcc (core.py compiles core.c on first use),
# ffmpeg, and for the sound the recordings listed in ../README.md cut into wav/ (see mix.py).
#   bash encode.sh [python]        about half an hour of rendering on two cores
# Two-pass at 22 Mbit/s: CRF 18 came out near 120 MB.
cd "$(dirname "$0")" || exit 1
PY=${1:-python3}
$PY reel.py full frames 30 || exit 1                              # 915 frames, 1080x1920 JPEGs; existing frames are kept
GAIN=1.95 T_BELL=21.5 $PY mix.py A mix.wav || exit 1
IN="-framerate 30 -i frames/f%04d.jpg"
VF="scale=in_range=full:out_range=tv:out_color_matrix=bt709"
COL="-color_primaries bt709 -color_trc bt709 -colorspace bt709"
ffmpeg -y -hide_banner -loglevel error $IN -an -c:v libx264 -profile:v high -pix_fmt yuv420p -b:v 22000k -preset slow -pass 1 -passlogfile p1080 -vf "$VF" $COL -r 30 -f null /dev/null &&
ffmpeg -y -hide_banner -loglevel error $IN -i mix.wav -c:v libx264 -profile:v high -pix_fmt yuv420p -b:v 22000k -maxrate 40000k -bufsize 60000k -preset slow -pass 2 -passlogfile p1080 -vf "$VF" $COL -r 30 \
  -c:a aac -b:a 256k -ar 48000 -movflags +faststart -t 30.5 first-sunrise-full.mp4
rm -f p1080*
