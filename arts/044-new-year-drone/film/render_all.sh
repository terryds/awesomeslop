#!/bin/bash
# The full render: every frame of the film at 1080x1920, 30 fps, into frames/f_%05d.jpg.
# Safe to run again at any time: finished frames are skipped, a second copy refuses to start (render.lock).
# Progress: render.log. Exit code 0 only when every frame exists.
#   render_all.sh                    everything that is missing
#   render_all.sh --frames 1,300     only these frames (add --force to redo existing ones)
# The sound is realmix.wav (realmix.py: real recordings from ../044-sound on the picture's clock). music.py is retired
# and only lends realmix.py a few helpers; music.wav is NOT the film's sound. Final mux:
#   ffmpeg -framerate 30 -i frames/f_%05d.jpg -i realmix.wav -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p \
#          -c:a aac -b:a 192k -shortest -movflags +faststart out.mp4
cd /home/exedev/scratch/044-work || exit 1
[ -s realmix.wav ] || .venv/bin/python realmix.py > /dev/null
exec .venv/bin/python render_all.py "$@"
