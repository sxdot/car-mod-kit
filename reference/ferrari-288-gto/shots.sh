#!/usr/bin/env bash
# In-game pictures, one run at a time at the lowest priority: tools/shots.sh <tag>
# Daylight: GT3R's car viewer, GT4R at Tsukuba. Night (pop-ups raised): Route 5 in both games, GT4R braking too.
# Copies the current mod folders into private test data dirs first. Uses the F40 project's builds of both games.
set -euo pipefail
R=/home/dylan/Projects/Ferrari-288-GTO; T=${1:?tag}; O=$R/previews; B=/home/dylan/Projects/F40-LBWorks/work
ISO3="/home/dylan/Games/Gran Turismo 3 - A-Spec (USA) (v1.10)/Gran Turismo 3 - A-Spec (USA) (v1.10).iso"
ISO4="/home/dylan/Downloads/Compressed/Gran Turismo 4 (USA, Canada) (v1.01).iso"
CAR=ferrari_288_gto_84; mkdir -p $O
for gm in gt3r gt4r; do
  mkdir -p $R/work/test-$gm/mods; rm -rf $R/work/test-$gm/mods/ferrari_288_gto*; cp -a $R/$gm/. $R/work/test-$gm/mods/
done
printf '[game]\ndisc = %s\n' "$ISO4" > $R/work/test-gt4r/config.ini
printf '[game]\ndisc = %s\n' "$ISO3" > $R/work/test-gt3r/config.ini
export SDL_AUDIODRIVER=dummy
low() { nice -n 19 ionice -c 3 timeout 180 "$@"; }
# the showroom viewer without its UI, on magenta (keyed out below)
gt3v() { GT3R_DATA_DIR=$R/work/test-gt3r GT3R_VIEWER="find=mod:$CAR,clean=1,key=1,yaw=$1,pitch=${3:-0.14},zoom=${4:-0.62},spin=0" GT3R_VIEWER_PAINT=0 GT3R_SHOT_FRAME=90 \
  low $B/build-gt3r/gt3r "$ISO3" --screen cars --shot $O/$T-gt3r-$2.png > $R/work/$T-gt3r-$2.log 2>&1 || echo "gt3r $2 failed"; }
gt4() { GT4R_DATA_DIR=$R/work/test-gt4r GT4R_RACE="course=$1,car=$CAR,cars=1,paint=0,view=chase,start=none,hud=0,eye=$2" \
  low $B/build-gt4r/gt4r "$ISO4" --screen race ${4:+--keys $4} --shot-frame ${5:-120} --shot $O/$T-gt4r-$3.png > $R/work/$T-gt4r-$3.log 2>&1 || echo "gt4r $3 failed"; }
gt3v 3.75 studio-front
gt3v 0.65 studio-rear
gt3v 4.71 studio-side 0.03 0.62
# GT3R races, the orbit camera: Trial Mountain by day, Route 5 by night (pop-ups raised)
gt3o() { GT3R_DATA_DIR=$R/work/test-gt3r GT3R_RACE="course=$1,car=$CAR,cam=4,oyaw=$2,opitch=${4:-0.12},odist=${5:-5.5},hud=0,paint=0" GT3R_SHOT_FRAME=200 \
  low $B/build-gt3r/gt3r "$ISO3" --screen race --shot $O/$T-gt3r-$3.png > $R/work/$T-gt3r-$3.log 2>&1 || echo "gt3r $3 failed"; }
gt3o trialmt 5.74 day-front
gt3o trialmt 2.6 day-rear
gt3o route5 2.6 night-front
gt3o route5 3.6 night-side
# GT4R, Tsukuba's start by day
gt4 tsukuba -153.6:11.3:-178.2:-156.6:10.75:-175.4 day-front
gt4 tsukuba -161.6:11.3:-172.4:-158.2:10.75:-175.4 day-rear
# GT4R, Route 5 by night: the car at (-237.9, 0.1, -1.2) facing -X
gt4 route5 -243.6:1.1:-3.6:-237.9:0.5:-1.2 night-front
gt4 route5 -243.0:0.9:-1.2:-237.9:0.55:-1.2 night-headon
gt4 route5 -232.0:1.3:0.8:-237.9:0.6:-1.2 night-brake "wait60,brake=1" 200
grep -hiE "ferrari|288|lamps\]|error|fail|warn" $R/work/$T-*.log | sort | uniq -c | head -30
# the studio shots: magenta keyed out, cropped round the car
python3 -I - "$O" "$T" <<'PY'
import sys, numpy as np
from PIL import Image
o, t = sys.argv[1:]
for n in ('front', 'rear', 'side'):
    a = np.array(Image.open(f'{o}/{t}-gt3r-studio-{n}.png').convert('RGBA')).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    key = (r > 180) & (b > 180) & (g < 90)
    fringe = (r - g > 60) & (b - g > 60) & ~key          # edge texels blended with the magenta
    glass = (r - g > 20) & (b - g > 20) & (abs(r - b) < 70) & ~key & ~fringe  # the magenta seen through the windows
    a[..., 3] = np.where(key, 0, 255)
    a[fringe, 0] = a[fringe, 1]; a[fringe, 2] = a[fringe, 1]; a[fringe, 3] = 160
    gv = (a[..., 1] * 0.8 + 12).astype(np.int16)
    for c in range(3): a[..., c] = np.where(glass, gv + (3 if c == 2 else 0), a[..., c])
    ys, xs = np.where(a[..., 3] > 0); m = 16
    out = Image.fromarray(a.clip(0, 255).astype(np.uint8)).crop((xs.min() - m, ys.min() - m, xs.max() + m, ys.max() + m))
    out.save(f'{o}/{t}-gt3r-studio-{n}-cutout.png')
PY
