#!/bin/bash
# full_render.sh: every frame of "the pool" at 30 fps on the approved route (render.py preset "cheap": 720x800,
# 16 samples, denoised, one fixed noise seed: what the motion test used), packed small into final/f00000.png ...
#   bash full_render.sh            the whole film (about 45 s a frame)
#   FRAMES="150 540 900" bash full_render.sh      only these frames (a test)
# Safe to stop and start again: finished, whole frames are skipped. Each frame is written under a temporary
# name and renamed. A Blender that crashes or hangs is started again on small batches. Progress goes to
# stdout and full_render.log as "done/total". Exit 0 only when every frame exists and reads back whole;
# 2 = disk under 700 MB, 1 = gave up after repeated crashes, 3 = already running.
# Needs Blender 5.2 (BLENDER=path, default: blender on the PATH) and a python3 with numpy and Pillow (PY=path).
W=$(cd "$(dirname "$0")" && pwd)
B=${BLENDER:-blender}
PY=${PY:-python3}
OUT=$W/final; TMP=$OUT/tmp; LOG=$W/full_render.log
BIG=${BATCH:-60}; SMALL=5; MAXFAIL=8
cd $W || exit 1
mkdir -p $TMP
exec 9> $TMP/lock; flock -n 9 || { echo "full_render.sh is already running"; exit 3; }
exec > >(tee -a $LOG) 2>&1
say(){ echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
bpid=""
trap '[ -n "$bpid" ] && kill -9 $bpid 2>/dev/null' EXIT
trap 'exit 130' INT TERM
free_mb(){ df -Pm $OUT | awk 'NR==2{print $4}'; }

say "full render starts: $($PY frames.py total) frames in the film, $(free_mb) MB free${FRAMES:+, only frames $FRAMES}"
fails=0; batch=$BIG
while :; do
  [ "$(free_mb)" -lt 700 ] && { say "ERROR disk: only $(free_mb) MB free, need 700. Stopped."; exit 2; }
  while pgrep -x blender > /dev/null; do say "another Blender is running, waiting"; sleep 20; done
  rm -f $TMP/*.exr $TMP/*.exr.tmp $OUT/*.part
  read done total next <<< "$($PY frames.py todo $OUT $batch $FRAMES)"
  [ -n "$next" ] || { say "ERROR frames.py todo failed"; exit 1; }
  [ "$next" -eq 0 ] && break
  say "$done/$total done, next batch: $next frames"
  $B -b --python-exit-code 1 -P render.py -- $TMP/jobs.txt > $TMP/blender.log 2>&1 &
  bpid=$!
  $PY frames.py pack $OUT $bpid $FRAMES; rc=$?
  wait $bpid; brc=$?; bpid=""
  [ $rc -eq 3 ] && { say "Stopped: disk nearly full."; exit 2; }
  read done2 total next2 <<< "$($PY frames.py todo $OUT $batch $FRAMES)"
  got=$((done2 - done))
  if [ $got -lt $next ]; then                       # Blender crashed, hung or wrote a bad frame
    say "Blender stopped early (exit $brc, follower $rc): $got of $next frames. Last lines of its log:"
    grep -vE '^(Fra:|Saved:| Time:|$)' $TMP/blender.log | tail -4
    [ $got -eq 0 ] && fails=$((fails + 1)) || fails=0
    [ $fails -ge $MAXFAIL ] && { say "ERROR $MAXFAIL batches in a row without one frame. Giving up at $done2/$total."; exit 1; }
    batch=$SMALL; sleep 5                           # go on in small batches until one comes through whole
  else
    fails=0; batch=$BIG
  fi
done
rm -f $TMP/*.exr $TMP/*.exr.tmp
if $PY frames.py check $OUT $FRAMES; then
  say "ALL FRAMES DONE $done/$total, $(du -sm $OUT | cut -f1) MB in $OUT"; exit 0
fi
say "ERROR frames are missing after the last pass"; exit 1
