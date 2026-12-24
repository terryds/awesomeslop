#!/bin/bash
# rj.sh jobsfile outdir percent samples [options]: render a list of pictures (blend.py jobs=) and denoise their light layers; one blender at a time
cd "$(dirname "$0")"
BL=${BLENDER:-/home/exedev/tools/blender-4.5.18-linux-x64/blender}
J=$1; D=$2; P=$3; S=$4; O=${5:-haze,layers}
while pgrep -x blender > /dev/null; do sleep 2; done
mkdir -p $D
N=$(basename $J .txt)
for try in 1 2 3 4; do                                   # a run that is killed (memory) starts again where it stopped
  missing=0; for n in $(awk '!/^#/ && NF {print $1}' $J); do [ -s $D/$n.exr ] || missing=1; done
  [ $missing = 0 ] && break
  $BL -b -P blend.py -- $D/x.exr $P $S sit $O,jobs=$J >> $D/$N.log 2>&1
done
$BL -b -P layers.py -- $D $(awk '!/^#/ && NF {print $1}' $J) > $D/$N.den.log 2>&1
echo "done $J $(date +%T) $(grep -ac Traceback $D/$N.log) errors" >> out/progress.log
