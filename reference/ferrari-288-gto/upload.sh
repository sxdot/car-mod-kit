#!/usr/bin/env bash
# Upload both Ferrari 288 GTO ZIPs to gtmods.site as car mods, uploaded by sxdot, version 1.0, one picture each.
# First, once, in a terminal (the person, not an agent):  python3 -I ~/Projects/car-mod-kit/gtmods_upload.py login
# Then: tools/upload.sh            (add --dry-run to see what would be sent)
set -euo pipefail
R=/home/dylan/Projects/Ferrari-288-GTO; D=$R/dist; P=$D/website-previews
UP="python3 -I /home/dylan/Projects/car-mod-kit/gtmods_upload.py upload --expect-user sxdot --category cars --version 1.0"
LICENSE="You can do whatever the hell you want with this mod"
ABOUT="Ferrari 288 GTO (1984): 400 PS twin-turbo V8, mid-engine, five-speed manual. Its own body and Speedline-style rims; the pop-up headlamps are shut by day and raised for evening and night races, with lamp glows placed on the real lamps (head, tail, brake)."
$UP --game gt3r --zip "$D/Ferrari_288_GTO_1984_GT3R.zip" --picture "$P/ferrari-288-gto-gt3r-day-front.png" \
  --name "Ferrari 288 GTO 1984" --slug ferrari-288-gto --license "$LICENSE" \
  --description "$ABOUT Sold at the Ferrari dealer the mod adds. Install the ferrari_288_gto folder." \
  --changelog "First release." "$@"
$UP --game gt4r --zip "$D/Ferrari_288_GTO_1984_GT4R.zip" --picture "$P/ferrari-288-gto-gt4r-night-front.png" \
  --name "Ferrari 288 GTO 1984" --slug ferrari-288-gto --license "$LICENSE" \
  --description "$ABOUT Enable both folders: ferrari_288_gto (the car) and ferrari_288_gto_wheels (its rims)." \
  --changelog "First release." "$@"
