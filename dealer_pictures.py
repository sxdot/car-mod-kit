#!/usr/bin/env python3
"""Dealer and maker pictures for a finished car mod made by hand (not from a car.toml).

Makes the dealer picture, the thumbnail and the name artwork of each car, and the icon, background (GT3R) and logo
of a maker the mod adds. carkit renders them (carkit.py pictures: Cycles, 4 threads; on Linux at the lowest
priority). The install step fills in only what is missing, so pictures a mod already has are kept.

    python3 -I dealer_pictures.py render  <project> [mod ...]   render every car of the project (work/dealer-pictures/<label>/)
    python3 -I dealer_pictures.py install <project> [mod ...]   add the missing pictures to gt3r/ and gt4r/, rebuild the
                                                                project's ZIPs, and refresh copies installed in the games
                                                                that matched the project
    python3 -I dealer_pictures.py sheet   <project>             one contact sheet of every car's pictures
                                                                (work/dealer-pictures/sheet.png)

Name mod folders after the project to do only those. On Windows use `py -3 -I` for `python3 -I`.
[pictures] settings for a car (yaw, paint, floor, backdrop) can go in work/dealer-pictures/<label>.toml.
"""
import filecmp, json, os, re, shutil, subprocess, sys, zipfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
CARKIT = KIT / 'carkit' / 'carkit.py'
for _f in (sys.stdout, sys.stderr):
    _f.reconfigure(errors='replace')


def game_mods(game):
    """Each game's own mods folder (the games' README: Settings, saves, replays, mods and screenshots live in ...)."""
    app = {'gt3r': 'GT3Revisited', 'gt4r': 'GT4Revisited'}[game]
    if os.name == 'nt':
        base = Path(os.environ.get('APPDATA', Path.home() / 'AppData/Roaming'))
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library/Application Support'
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    return base / app / app / 'mods'


def parse(path):
    """An ini as {section: {key: value}} (the first value of a key wins, ; comments dropped)."""
    d, sec = {}, None
    for line in Path(path).read_text(encoding='utf-8', errors='replace').splitlines():
        m = re.match(r'\s*\[(.+?)\]', line)
        if m:
            sec = m.group(1).strip(); d.setdefault(sec, {}); continue
        m = re.match(r'\s*([^;=\s][^=]*?)\s*=\s*([^;\n]*)', line)
        if m and sec is not None:
            d[sec].setdefault(m.group(1), m.group(2).strip())
    return d


def ini_get(path, sec, key):
    return parse(path).get(sec, {}).get(key, '')


def ini_add(path, sec, key, value):
    """Add `key = value` to a section unless the key is there; the section is made at the end when missing."""
    if ini_get(path, sec, key):
        return
    lines = Path(path).read_text(encoding='utf-8').splitlines(keepends=True)
    for i, line in enumerate(lines):
        if re.match(rf'^\[{re.escape(sec)}\]', line):
            lines.insert(i + 1, f'{key} = {value}\n'); break
    else:
        if lines and not lines[-1].endswith('\n'):
            lines[-1] += '\n'
        lines.append(f'\n[{sec}]\n{key} = {value}\n')
    Path(path).write_text(''.join(lines), encoding='utf-8')
    print(f'    {Path(path).name}: [{sec}] {key} = {value}')


def label_of(ini):
    return ini_get(ini, 'car', 'label') or Path(ini).stem


def tyre(s):
    """225/50R15 -> radius, width, rim radius as the games size the rim (radius less 3/4 of the sidewall)."""
    w, a, d = map(float, re.match(r'(\d+)/(\d+)Z?R(\d+)', s).groups()); side = w * a / 100 / 1000
    r = d * 0.0254 / 2 + side
    return r, w / 1000, r - 0.75 * side


def render(P, D, want):
    D.mkdir(parents=True, exist_ok=True)
    for ini in sorted(P.glob('gt3r/*/cars/*.ini')):   # every car, by its GT3R file (both games have the same cars)
        M = ini.parent.parent
        if not want(M.name):
            continue
        label = label_of(ini); R = D / label; (R / 'work').mkdir(parents=True, exist_ok=True)
        c = parse(ini); car, body, tires, model = c['car'], c['body'], c.get('tires', {}), c['model']
        rim = None
        for w in sorted(M.glob('wheels/*.ini')):
            if (ini_get(w, 'wheel', 'label') or w.stem) == model.get('wheel'):
                rim = M / ini_get(w, 'wheel', 'model')
        maker_ini = next(iter(sorted(M.glob('makers/*.ini'))), None)
        print(f'== {label}: body {model.get("file")}, rim {rim.name if rim else "none, plain tyres"}'
              + (f', maker {maker_ini.stem}' if maker_ini else ''), flush=True)
        # the car.toml and conversion.json carkit's picture step reads (hubs and tyres from the car file)
        front = tyre(tires.get('front') or tires['size']); rear = tyre(tires.get('rear') or tires['size'])
        wb = float(body['wheelbase_mm']) / 1000; low = float(model.get('lower_mm', 0) or 0) / 1000
        hubs, tr, tw, rr = {}, {}, {}, {}
        for k, z, t, track in (('fl', wb / 2, front, body['front_track_mm']), ('fr', wb / 2, front, body['front_track_mm']),
                               ('rl', -wb / 2, rear, body['rear_track_mm']), ('rr', -wb / 2, rear, body['rear_track_mm'])):
            x = float(track) / 2000 * (1 if k[1] == 'l' else -1)
            hubs[k] = [x, t[0] + low, z]; tr[k], tw[k], rr[k] = t[0], t[1], t[2]
        files = {'day': str(M / model.get('file', model.get('menu', model.get('race'))))}
        if rim:
            files['rim'] = str(rim)
        (R / 'work/conversion.json').write_text(json.dumps(dict(files=files, hubs_gltf=hubs, tyre_radius_m=tr, tyre_width_m=tw,
                                                                rim_radius_m=rr if rim else None), indent=1), encoding='utf-8')
        q = json.dumps
        first = next(iter(c.get('paints', {}).items()), ('Paint', '#B0B4B8'))
        toml = ['[project]', f'mod = {q(M.name)}', f'label = {q(car["label"])}', 'model = "car"',
                f'title = {q(car["name"])}', '', '[car]', f'name = {q(car["name"])}', '', '[paints]', f'{q(first[0])} = {q(first[1])}', '']
        if maker_ini:
            mk = parse(maker_ini)['maker']
            toml += ['[maker]', f'key = {q(maker_ini.stem)}', f'name = {q(mk["name"])}', '']
        extra = D / f'{label}.toml'
        if extra.exists():
            toml.append(extra.read_text(encoding='utf-8'))
        (R / 'car.toml').write_text('\n'.join(toml), encoding='utf-8')
        r = subprocess.run([sys.executable, '-I', str(CARKIT), 'pictures', str(R)], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        print('\n'.join('  ' + l for l in (r.stdout + r.stderr).splitlines()), flush=True)
        if r.returncode:
            sys.exit(f'dealer_pictures: carkit pictures failed for {label}')


def sheet(D):
    from PIL import Image, ImageDraw
    rows = []
    for j in sorted(D.glob('*/work/pictures/pictures.json')):
        W = j.parent; pics = json.loads(j.read_text(encoding='utf-8')); tiles = []
        for g in ('gt3r', 'gt4r'):
            for k, n in pics[g].items():
                if k == 'picture' and g == 'gt4r':
                    continue  # the same as GT3R's
                im = Image.open(W / g / n).convert('RGBA')
                if im.width < 200:
                    im = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
                if im.height > 224:
                    im = im.resize((im.width * 224 // im.height, 224))
                tiles.append((f'{g} {k}', im))
        rows.append((W.parent.parent.name, tiles))
    if not rows:
        sys.exit('dealer_pictures: nothing rendered yet: render first')
    H = sum(max(t.height for _, t in ts) + 40 for _, ts in rows) + 10
    S = Image.new('RGBA', (1800, H), (100, 100, 100, 255)); d = ImageDraw.Draw(S); y = 10
    for name, ts in rows:
        d.text((10, y), name, fill='yellow'); x = 10
        for n, t in ts:
            d.text((x, y + 12), n, fill='white'); S.alpha_composite(t, (x, y + 26)); x += t.width + 12
        y += max(t.height for _, t in ts) + 40
    S.convert('RGB').save(D / 'sheet.png'); print(D / 'sheet.png')


def same_tree(a, b):
    c = filecmp.dircmp(a, b)
    if c.left_only or c.right_only or c.diff_files or c.funny_files:
        return False
    _, mismatch, errors = filecmp.cmpfiles(a, b, c.common_files, shallow=False)
    return not mismatch and not errors and all(same_tree(Path(a, s), Path(b, s)) for s in c.common_dirs)


def install(P, D, want):
    # copies in the games that are the project's folders as they are now: refreshed afterwards
    refresh = []
    for game in ('gt3r', 'gt4r'):
        G = game_mods(game)
        for M in sorted(p for p in (P / game).glob('*') if p.is_dir()):
            if want(M.name) and (G / M.name).is_dir() and same_tree(M, G / M.name):
                refresh.append((M, G))
    for game in ('gt3r', 'gt4r'):
        for ini in sorted(P.glob(f'{game}/*/cars/*.ini')):
            M = ini.parent.parent
            if not want(M.name):
                continue
            label = label_of(ini); S = D / label / 'work/pictures' / game
            pj = D / label / 'work/pictures/pictures.json'
            if not pj.is_file():
                sys.exit(f'no pictures for {label}: render first')
            print(f'== {game} {label}')
            (M / 'images').mkdir(exist_ok=True)
            names = json.loads(pj.read_text(encoding='utf-8'))[game]
            for k in ('picture', 'thumb', 'logo'):
                if not ini_get(ini, 'dealer', k):
                    shutil.copy2(S / names[k], M / 'images' / names[k]); ini_add(ini, 'dealer', k, f'images/{names[k]}')
            for mi in sorted(M.glob('makers/*.ini')):
                for k in ('icon', 'logo', 'background'):
                    if k == 'background' and game == 'gt4r':
                        continue  # GT4R shows its country's background
                    f = S / f'{mi.stem}_{k}.png'
                    if f.is_file() and not ini_get(mi, 'maker', k):
                        shutil.copy2(f, M / 'images' / f.name); ini_add(mi, 'maker', k, f'images/{f.name}')
    # the ZIPs, rebuilt from the folders they hold
    for z in sorted(list(P.glob('dist/*.zip')) + list(P.glob('*.zip'))):
        game = 'gt3r' if 'gt3r' in z.name.lower() else 'gt4r'
        with zipfile.ZipFile(z) as zf:
            tops = sorted({n.split('/')[0] for n in zf.namelist() if n.split('/')[0]})
        if not any(want(t) for t in tops):
            continue
        tmp = z.with_suffix('.zip.new')
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zf:
            for t in tops:
                for f in sorted((P / game / t).rglob('*')):
                    if f.is_file():
                        zf.write(f, f.relative_to(P / game).as_posix())
        tmp.replace(z)
        print(f'zip: {z.name} ({" ".join(tops)})')
    for M, G in refresh:
        shutil.rmtree(G / M.name); shutil.copytree(M, G / M.name); print(f'installed: {G / M.name}')


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ('render', 'install', 'sheet'):
        sys.exit(__doc__)
    cmd, P, mods = sys.argv[1], Path(sys.argv[2]).expanduser().resolve(), set(sys.argv[3:])
    want = lambda m: not mods or m in mods
    D = P / 'work/dealer-pictures'
    {'render': lambda: render(P, D, want), 'install': lambda: install(P, D, want), 'sheet': lambda: sheet(D)}[cmd]()


if __name__ == '__main__':
    main()
