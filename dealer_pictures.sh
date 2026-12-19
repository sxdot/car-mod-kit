#!/usr/bin/env bash
# Dealer and maker pictures for a finished car mod made by hand (not from a car.toml): the dealer picture, the
# thumbnail and the name artwork of each car, and the icon, background (GT3R) and logo of a maker the mod adds.
# carkit renders them (carkit.py pictures, Cycles, 4 threads, lowest priority); this script fills in only what is
# missing, so pictures a mod already has are kept.
#
# Name mod folders after the project to do only those: dealer_pictures.sh render <project> <mod> ...
#
#   dealer_pictures.sh render  <project>   render every car of the project (work/dealer-pictures/<label>/)
#   dealer_pictures.sh install <project>   add the missing pictures to gt3r/ and gt4r/, rebuild the project's ZIPs,
#                                          and refresh copies installed in the games that matched the project
#   dealer_pictures.sh sheet   <project>   one contact sheet of every car's pictures (work/dealer-pictures/sheet.png)
#
# [pictures] settings for a car (yaw, paint, floor, backdrop) can go in work/dealer-pictures/<label>.toml.
set -euo pipefail
KIT=$(cd "$(dirname "$0")" && pwd)
CARKIT="$KIT/carkit/carkit.py"
cmd=${1:?render | install | sheet}; P=$(cd "${2:?project folder}" && pwd)
MODS=("${@:3}")   # mod folders to do (all of the project's when none are named)
want() { [ ${#MODS[@]} -eq 0 ] || [[ " ${MODS[*]} " == *" $1 "* ]]; }
D=$P/work/dealer-pictures
GAMES=(~/.local/share/GT3Revisited/GT3Revisited/mods ~/.local/share/GT4Revisited/GT4Revisited/mods)

# ini value: ini_get <file> <section> <key>
ini_get() { awk -v s="[$2]" -v k="$3" '
  /^[ \t]*\[/ { sec = $0; gsub(/[ \t]/, "", sec) }
  sec == s && $0 ~ "^[ \t]*" k "[ \t]*=" { sub(/^[^=]*=[ \t]*/, ""); sub(/[ \t]*;.*$/, ""); print; exit }' "$1"; }
# add "key = value" to a section unless the key is there; the section is made at the end when missing
ini_add() { local f=$1 s=$2 k=$3 v=$4
  [ -n "$(ini_get "$f" "$s" "$k")" ] && return 0
  if grep -q "^\[$s\]" "$f"; then sed -i "/^\[$s\]/a $k = $v" "$f"; else printf '\n[%s]\n%s = %s\n' "$s" "$k" "$v" >> "$f"; fi
  echo "    $(basename "$f"): [$s] $k = $v"; }

cars() { ls "$P"/gt3r/*/cars/*.ini; }   # every car of the project, by its GT3R file (both games have the same cars)

render() {
  mkdir -p "$D"
  for ini in $(cars); do
    local mod; mod=$(basename "$(dirname "$(dirname "$ini")")"); local M=$P/gt3r/$mod
    want "$mod" || continue
    local label; label=$(ini_get "$ini" car label); label=${label:-$(basename "$ini" .ini)}
    local R=$D/$label; mkdir -p "$R/work"
    local wheel; wheel=$(ini_get "$ini" model wheel); local rim=
    for w in "$M"/wheels/*.ini; do
      [ -e "$w" ] || continue
      local wl; wl=$(ini_get "$w" wheel label); [ "${wl:-$(basename "$w" .ini)}" = "$wheel" ] && rim=$M/$(ini_get "$w" wheel model)
    done
    local maker_ini; maker_ini=$(ls "$M"/makers/*.ini 2>/dev/null | head -1 || true)
    echo "== $label: body $(ini_get "$ini" model file), rim ${rim:-none, plain tyres}${maker_ini:+, maker $(basename "$maker_ini" .ini)}"
    # the car.toml and conversion.json carkit's picture step reads (hubs and tyres from the car file)
    python3 -I - "$ini" "$M" "$R" "$rim" "${maker_ini}" "$D/$label.toml" <<'PY'
import json, re, sys, pathlib
ini, M, R, rim, maker_ini, extra = sys.argv[1:]
def parse(path):
    d, sec = {}, None
    for line in open(path, encoding='utf-8'):
        m = re.match(r'\s*\[(.+?)\]', line)
        if m: sec = m.group(1); d.setdefault(sec, {}); continue
        m = re.match(r'\s*([^;=\s][^=]*?)\s*=\s*([^;\n]*)', line)
        if m and sec: d[sec][m.group(1)] = m.group(2).strip()
    return d
c = parse(ini); car, body, tires, model = c['car'], c['body'], c.get('tires', {}), c['model']
def tyre(s):  # 225/50R15 -> radius, width, rim radius as the games size the rim (radius less 3/4 of the sidewall)
    w, a, d = map(float, re.match(r'(\d+)/(\d+)R(\d+)', s).groups()); side = w * a / 100 / 1000
    r = d * 0.0254 / 2 + side
    return r, w / 1000, r - 0.75 * side
front = tyre(tires.get('front') or tires['size']); rear = tyre(tires.get('rear') or tires['size'])
wb = float(body['wheelbase_mm']) / 1000; low = float(model.get('lower_mm', 0) or 0) / 1000
hubs, tr, tw, rr = {}, {}, {}, {}
for k, z, t, track in (('fl', wb / 2, front, body['front_track_mm']), ('fr', wb / 2, front, body['front_track_mm']),
                       ('rl', -wb / 2, rear, body['rear_track_mm']), ('rr', -wb / 2, rear, body['rear_track_mm'])):
    x = float(track) / 2000 * (1 if k[1] == 'l' else -1)
    hubs[k] = [x, t[0] + low, z]; tr[k], tw[k], rr[k] = t[0], t[1], t[2]
files = {'day': str(pathlib.Path(M) / model.get('file', model.get('menu', model.get('race'))))}
if rim: files['rim'] = rim
R = pathlib.Path(R)
(R / 'work/conversion.json').write_text(json.dumps(dict(files=files, hubs_gltf=hubs, tyre_radius_m=tr, tyre_width_m=tw,
                                                        rim_radius_m=rr if rim else None), indent=1))
q = json.dumps
paints = c.get('paints', {})
first = next(iter(paints.items()), ('Paint', '#B0B4B8'))
toml = [f'[project]', f'mod = {q(pathlib.Path(M).name)}', f'label = {q(car["label"])}', 'model = "car"',
        f'title = {q(car["name"])}', '', '[car]', f'name = {q(car["name"])}', '', '[paints]', f'{q(first[0])} = {q(first[1])}', '']
if maker_ini:
    mk = parse(maker_ini)['maker']
    toml += ['[maker]', f'key = {q(pathlib.Path(maker_ini).stem)}', f'name = {q(mk["name"])}', '']
if pathlib.Path(extra).exists():
    toml.append(pathlib.Path(extra).read_text())
(R / 'car.toml').write_text('\n'.join(toml))
PY
    python3 -I "$CARKIT" pictures "$R" | sed 's/^/  /'
  done
}

sheet() {
  python3 -I - "$D" <<'PY'
import sys, json, pathlib
from PIL import Image, ImageDraw
D = pathlib.Path(sys.argv[1]); rows = []
for j in sorted(D.glob('*/work/pictures/pictures.json')):
    W = j.parent; pics = json.loads(j.read_text()); tiles = []
    for g in ('gt3r', 'gt4r'):
        for k, n in pics[g].items():
            if k == 'picture' and g == 'gt4r': continue  # the same as GT3R's
            im = Image.open(W / g / n).convert('RGBA')
            if im.width < 200: im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
            if im.height > 224: im = im.resize((im.width * 224 // im.height, 224))
            tiles.append((f'{g} {k}', im))
    rows.append((W.parent.parent.name, tiles))
H = sum(max(t.height for _, t in ts) + 40 for _, ts in rows) + 10
S = Image.new('RGBA', (1800, H), (100, 100, 100, 255)); d = ImageDraw.Draw(S); y = 10
for name, ts in rows:
    d.text((10, y), name, fill='yellow'); x = 10
    for n, t in ts:
        d.text((x, y + 12), n, fill='white'); S.alpha_composite(t, (x, y + 26)); x += t.width + 12
    y += max(t.height for _, t in ts) + 40
S.convert('RGB').save(D / 'sheet.png'); print(D / 'sheet.png')
PY
}

install() {
  # copies in the games that are the project's folders as they are now: refreshed afterwards
  local refresh=()
  for game in gt3r gt4r; do
    local G=${GAMES[0]}; [ $game = gt4r ] && G=${GAMES[1]}
    for M in "$P"/$game/*/; do
      M=${M%/}; want "$(basename "$M")" || continue; [ -d "$G/$(basename "$M")" ] && diff -rq "$M" "$G/$(basename "$M")" > /dev/null && refresh+=("$M|$G")
    done
  done
  for game in gt3r gt4r; do
    for ini in "$P"/$game/*/cars/*.ini; do
      local M; M=$(dirname "$(dirname "$ini")"); want "$(basename "$M")" || continue; local label; label=$(ini_get "$ini" car label); label=${label:-$(basename "$ini" .ini)}
      local S=$D/$label/work/pictures/$game
      [ -f "$D/$label/work/pictures/pictures.json" ] || { echo "no pictures for $label: render first"; exit 1; }
      echo "== $game $label"
      mkdir -p "$M/images"
      for k in picture thumb logo; do
        local n; n=$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]][sys.argv[3]])" "$D/$label/work/pictures/pictures.json" $game $k)
        if [ -z "$(ini_get "$ini" dealer $k)" ]; then cp "$S/$n" "$M/images/$n"; ini_add "$ini" dealer $k "images/$n"; fi
      done
      for mi in "$M"/makers/*.ini; do
        [ -e "$mi" ] || continue
        local key; key=$(basename "$mi" .ini)
        for k in icon logo background; do
          [ $k = background ] && [ $game = gt4r ] && continue  # GT4R shows its country's background
          [ -f "$S/${key}_$k.png" ] || continue
          if [ -z "$(ini_get "$mi" maker $k)" ]; then cp "$S/${key}_$k.png" "$M/images/${key}_$k.png"; ini_add "$mi" maker $k "images/${key}_$k.png"; fi
        done
      done
    done
  done
  # the ZIPs, rebuilt from the folders they hold
  for z in "$P"/dist/*.zip "$P"/*.zip; do
    [ -e "$z" ] || continue
    local game=gt4r; [[ ${z,,} == *gt3r* ]] && game=gt3r
    local tops; tops=$(unzip -Z1 "$z" | cut -d/ -f1 | sort -u)
    local hit=; for t in $tops; do want "$t" && hit=1; done; [ -n "$hit" ] || continue
    rm "$z"; (cd "$P/$game" && zip -qrX "$z" $tops)
    echo "zip: $(basename "$z") ($tops)"
  done
  for r in "${refresh[@]}"; do
    local M=${r%%|*} G=${r#*|}; rm -rf "${G:?}/$(basename "$M")"; cp -a "$M" "$G/"; echo "installed: $G/$(basename "$M")"
  done
}

case $cmd in render) render ;; install) install ;; sheet) sheet ;; *) echo "unknown: $cmd"; exit 2 ;; esac
