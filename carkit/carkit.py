#!/usr/bin/env python3
"""carkit: make a GT3 Revisited + GT4 Revisited car mod from a 3D model, driven by one car.toml.

    python3 -I carkit.py init     <project dir> --source <model file> [--name "Maker Model 1999"]
    python3 -I carkit.py inspect  <project dir>     # import, list parts/materials, render four views
    python3 -I carkit.py prepare  <project dir>     # body, night body, rim glb (Blender)
    python3 -I carkit.py lamps    <project dir>     # measure the lamp parts, suggest [[lamps.*]] blocks
    python3 -I carkit.py pictures <project dir>     # dealer picture, thumbnails, car logo, maker icon/background/logo
    python3 -I carkit.py package  <project dir>     # mod folders for both games, README, mod.ini, ZIPs
    python3 -I carkit.py check    <project dir>     # gt3tool / gt4tool modcar
    python3 -I carkit.py all      <project dir>     # prepare, pictures, package, check

Heavy steps run at the lowest priority with 4 threads, one at a time. See carkit/README.md.
"""
import argparse, json, os, re, shutil, struct, subprocess, sys, tomllib, zipfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
BLENDER = os.environ.get('BLENDER', 'blender')
LOW = ['nice', '-n', '19', 'ionice', '-c', '3']
RESERVED = {'project', 'source', 'materials', 'night', 'lamps', 'maker', 'wheel', 'credits', 'pictures', 'tools', 'gt3r', 'gt4r', 'model', 'dealer'}
SECTION_ORDER = ['car', 'body', 'powertrain', 'drivetrain', 'tires', 'sound', 'arcade', 'opponent', 'reference']


def die(msg):
    sys.exit(f'carkit: {msg}')


# ------------------------------------------------------------------------------------------------ spec
def load(project):
    R = Path(project).expanduser().resolve()
    f = R / 'car.toml'
    if not f.exists():
        die(f'{f} not found (carkit.py init first)')
    s = tomllib.loads(f.read_text())
    p = s.setdefault('project', {})
    p['dir'] = str(R)
    for k in ('mod', 'label', 'model', 'title'):
        if not p.get(k):
            die(f'[project] {k} is missing')
    s.setdefault('source', {})
    (R / 'work').mkdir(exist_ok=True)
    (R / 'work/spec.json').write_text(json.dumps(s, indent=1))
    return R, s


def blender(R, script, timeout=3600):
    cmd = LOW + ['timeout', str(timeout), BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-t', '4', '--python', str(KIT / 'blender' / script),
                 '--', str(R / 'work/spec.json')]
    log = R / 'work' / (Path(script).stem + '.log')
    print('carkit: running', script, '(log:', log, ')', flush=True)
    with open(log, 'w') as lf:
        rc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT).returncode
    tail = log.read_text(errors='replace').splitlines()
    for line in tail:
        if line.startswith('carkit') or 'Error' in line or 'Traceback' in line:
            print('  ' + line)
    if rc != 0:
        print('\n'.join(tail[-25:]))
        die(f'{script} failed ({rc}); see {log}')


# ------------------------------------------------------------------------------------------------ init
TEMPLATE = '''# carkit project file. Every path is relative to this folder. Fill in the <...> and run the steps in order:
#   carkit.py inspect . -> look at work/inspection.json and work/inspect/views.png, set [source] and [[materials]]
#   carkit.py prepare . -> check work/conversion.json (problems = [], sizes right, every material's role right)
#   carkit.py lamps .   -> paste the suggested [[lamps.*]] blocks below and adjust
#   carkit.py pictures . ; carkit.py package . ; carkit.py check .

[project]
title = "{title}"            # the mod's name (mod.ini, ZIP names)
mod = "{mod}"                # mod folder name
label = "{label}"            # the car's label in the games
model = "{model}"            # file stem of the glb files

[source]
file = "{source}"
up = "z"                     # the up axis in Blender after import (glTF/FBX: z)
front = "<+y|-y|+x|-x>"      # where the nose points in Blender after import: see work/inspect/views.png
wheelbase_m = 0.0            # the real car's wheelbase: the model is scaled by it
max_texture = 2048
bake_paint_ao = 2048         # bake shading into untextured paint (0 = off)

[source.parts]               # Python regexes on the source objects' names (case ignored)
tyres = "tire|tyre"          # the tyres: they place the four hubs
wheels = "wheel|rim|brake_disc|caliper"   # everything in the wheels: removed from the body
rim = "rim"                  # the rim's parts (the front-left one becomes the mod's rim)
delete = ""                  # anything else to drop (shadow planes, interiors you don't want...)

# Material rules, first match wins, matched against "object/material" ("rim/material" for the rim).
# The new name decides the role: paint/body = paint, glass/window = glass, chrome/metal = shiny, brake/tail = rear
# lamps, head/lamp/light = self-lit, anything else plain. Optional: color = "#rrggbb", alpha = "mask" | "texture" |
# "opaque" | 0.4, metallic, roughness, texture = "textures/x.png".
[[materials]]
match = "<regex>"
name = "paint_body"

[[materials]]
match = ".*"
name = "trim_misc"

# [night]                    # pop-up headlamps: parts rotated about a hinge for the night body (glTF frame:
# [[night.rotate]]           #   x, y up, z forward; axis x|y|z; degrees)
# objects = "headlight_pod"
# hinge = [0.0, 0.6, 1.8]
# axis = "x"
# degrees = -60

[wheel]
label = "{model}_rim"
brand = "<brand>"

[maker]
key = "<maker_key>"          # file name of makers/<key>.ini, and [car] maker
name = "<Maker>"
region = "<jp|us|gr|fr|it|uk|bel|aus>"   # GT3R
country = "<JP|US|GB|DE|FR|IT|AU|KR|BE|NL|SE|ES>"   # GT4R
description = "<Maker> cars from <city, country>."
gt3r = true                  # bring makers/<key>.ini in the GT3R mod (GT3 has no dealer for it)
gt4r = false                 # ... and in the GT4R mod
# logo = "references/maker_logo.png"   # optional artwork for the maker icon and logo (else drawn from the name)

[pictures]
# paint = "#B3121A"          # the colour in the pictures (default: the first [paints] colour)
yaw = 35                     # degrees round from straight ahead
samples = 24

[credits]
author = "sxdot (conversion); model by <author>"
licence = "<the model's licence>"
readme = """<Car> - GT3R / GT4R conversion
Converted and uploaded by sxdot (https://gtmods.site).

Credits: the 3D model is by <author> (<source, licence>).
<Maker> and <model> are trademarks of their owners; this is a fan-made mod, not affiliated with or endorsed by them.
"""
description = "<one line for mod.ini>"

# ---- the car file: these sections are written as they are into cars/<label>.ini ([model], [lamps], [dealer]
# picture/thumb/logo are added). [gt3r.<section>] / [gt4r.<section>] override per game.
[car]
name = "<Model>"
maker = "<Maker>"
year = 0
price = 0
fit_body = "no"

[gt3r.car]
category = "production"      # production | race | rally
donor = "<gt3 label>"        # gt3tool car <iso> all
[gt4r.car]
category = "normal"          # normal | racing | tuning | concept
donor = "<gt4 label>"        # gt4tool cardb <iso> list

[body]
weight_kg = 0
front_weight_pct = 50
length_mm = 0
width_mm = 0
height_mm = 0
wheelbase_mm = 0
front_track_mm = 0
rear_track_mm = 0

[powertrain]
curve = "1000:100 7000:200"
max_rpm = 7000

[drivetrain]
drive = "FR"
gears = "3.0 2.0 1.4 1.0 0.8"
final_drive = 4.0

[tires]
front = "225/45R17"
rear = "225/45R17"

[paints]
"<Colour name>" = "#B3121A"

[dealer]
for_sale = "yes"
'''


def cmd_init(a):
    R = Path(a.project).expanduser().resolve()
    for d in ('references', 'work', 'textures', 'previews', 'dist'):
        (R / d).mkdir(parents=True, exist_ok=True)
    src = Path(a.source).expanduser().resolve()
    if not src.exists():
        die(f'{src} not found')
    try:
        rel = src.relative_to(R)
    except ValueError:  # downloads are untrusted data: keep a copy inside the project
        dst = R / 'references' / src.name
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
        rel = dst.relative_to(R)
    if (R / 'car.toml').exists() and not a.force:
        die(f'{R / "car.toml"} exists (--force to overwrite)')
    title = a.name or R.name.replace('-', ' ')
    base = re.sub(r'[^a-z0-9]+', '_', title.lower()).strip('_')
    model = re.sub(r'_(19|20)\d\d$', '', base)
    (R / 'car.toml').write_text(TEMPLATE.format(title=title, mod=model, label=base[:24], model=model[:20], source=rel))
    print(R / 'car.toml', 'written; next: carkit.py inspect', R)


# ------------------------------------------------------------------------------------------------ inspect
def cmd_inspect(a):
    R, s = load(a.project)
    if not s['source'].get('file'):
        die('[source] file is missing')
    blender(R, 'inspect_model.py')
    from PIL import Image, ImageDraw
    I = R / 'work/inspect'; names = ['top', 'from_minus_y', 'from_plus_y', 'from_plus_x']
    ims = [Image.open(I / f'{n}.png').convert('RGB') for n in names]
    sheet = Image.new('RGB', (960, 1000), 'white'); d = ImageDraw.Draw(sheet)
    labels = ['top (looking down, +Y up the page, +X right)', 'seen from -Y (camera at -Y)', 'seen from +Y (camera at +Y)', 'seen from +X (camera at +X)']
    for i, (im, t) in enumerate(zip(ims, labels)):
        x, y = (i % 2) * 480, (i // 2) * 500
        sheet.paste(im, (x, y + 20)); d.text((x + 6, y + 4), t, fill='black')
    sheet.save(I / 'views.png')
    info = json.loads((R / 'work/inspection.json').read_text())
    print(f"carkit inspect: {len(info['objects'])} objects, {len(info['materials'])} materials, size {[round(x, 3) for x in info['size']]}")
    print('  look at', I / 'views.png', 'and', R / 'work/inspection.json')
    if info.get('asset'):
        print('  glTF asset:', json.dumps(info['asset'])[:400])


# ------------------------------------------------------------------------------------------------ prepare
def cmd_prepare(a):
    R, s = load(a.project)
    src = s['source']
    for k in ('front', 'wheelbase_m'):
        if not src.get(k) or str(src[k]).startswith('<'):
            die(f'[source] {k} is not set')
    if not (R / 'work/imported.blend').exists():
        die('run inspect first (work/imported.blend)')
    blender(R, 'prepare_body.py')
    c = json.loads((R / 'work/conversion.json').read_text())
    print(f"carkit prepare: {c['tris']} triangles, rim {c['rim_tris']}; length {c['length_m']} m, width {c['width_m']} m, "
          f"height {c['height_m']} m; tracks {c['track_front_m']} / {c['track_rear_m']} m; tyre radius {c['tyre_radius_m']['fl']} m")
    print('  materials and roles:')
    for m, r in c['materials'].items():
        print(f'    {m:28s} {r}')
    for p in c['problems']:
        print('  PROBLEM:', p)
    body = s.get('body', {})
    for key, got in (('length_mm', c['length_m']), ('width_mm', c['width_m']), ('height_mm', c['height_m'])):
        want = body.get(key)
        if want and abs(got * 1000 - want) / want > 0.04:
            print(f'  CHECK: the model is {got * 1000:.0f} mm against [body] {key} = {want} (>4% off: wrong wheelbase, or the regexes?)')


# ------------------------------------------------------------------------------------------------ lamps
def glb_parts(path, want):
    import numpy as np
    d = path.read_bytes(); L = struct.unpack('<I', d[12:16])[0]; j = json.loads(d[20:20 + L]); B = d[20 + L + 8:]

    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a['componentType']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        x = np.frombuffer(B, dt, a['count'] * n, off)
        return x.reshape(-1, n) if n > 1 else x
    out = []
    for m in j['meshes']:
        for p in m['primitives']:
            name = j['materials'][p['material']]['name'] if 'material' in p else ''
            if not want(name):
                continue
            P = acc(p['attributes']['POSITION']).astype(float); I = acc(p['indices']).reshape(-1, 3)
            key = {}; canon = np.array([key.setdefault(tuple(np.round(v, 4)), k) for k, v in enumerate(P)])
            par = list(range(len(P)))

            def f(x):
                while par[x] != x:
                    par[x] = par[par[x]]; x = par[x]
                return x
            for a_, b_, c_ in canon[I]:
                par[f(b_)] = f(a_); par[f(c_)] = f(a_)
            groups = {}
            for t in canon[I]:
                groups.setdefault(f(t[0]), []).append(t)
            for g in groups.values():
                tri = P[np.array(g)]
                cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                area = 0.5 * np.linalg.norm(cr, axis=1).sum()
                nrm = cr.sum(0); nrm = nrm / (np.linalg.norm(nrm) or 1)
                vs = P[np.unique(np.array(g))]
                out.append(dict(material=name, area=area, centre=(vs.min(0) + vs.max(0)) / 2, lo=vs.min(0), hi=vs.max(0), normal=nrm))
    return out


def cmd_lamps(a):
    R, s = load(a.project)
    c = json.loads((R / 'work/conversion.json').read_text())
    f = R / 'work' / (c['files']['night'] or c['files']['day'])
    rolefor = lambda n: 'brake' if ('brake' in n.lower() or 'tail' in n.lower()) else 'head' if any(w in n.lower() for w in ('head', 'lamp', 'light')) else None
    parts = [p for p in glb_parts(f, lambda n: rolefor(n) is not None) if p['area'] > 2e-4]
    print(f'carkit lamps: lamp pieces on {f.name} (glTF frame: x, y up, z forward; x > 0 = the car\'s left)')
    for p in sorted(parts, key=lambda p: -p['area'])[:40]:
        lo, hi = p['lo'], p['hi']
        print(f"  {p['material']:22s} area {p['area']:.4f}  x {lo[0]:+.3f}..{hi[0]:+.3f}  y {lo[1]:.3f}..{hi[1]:.3f}  z {lo[2]:+.3f}..{hi[2]:+.3f}")
    print('\nSuggested blocks (left side only; mirror = true adds the right). Check each against the pieces above,\n'
          'drop indicators and reversing lamps, and keep at most a few per kind:\n')
    for kind in ('head', 'brake'):
        ps = [p for p in parts if rolefor(p['material']) == kind and p['centre'][0] > 0.05]
        ps = sorted(ps, key=lambda p: -p['area'])[:4]
        for p in ps:
            x, y, z = p['centre']; fz = 1 if kind == 'head' else -1
            look = 'color = [1, 0.96, 0.88]\npower = 12\nscale = 0.6' if kind == 'head' else 'color = [1, 0.03, 0.01]\npower = 4\nscale = 0.55'
            for k2 in (('tail', 'brake') if kind == 'brake' else ('head',)):
                extra = '\nscale = 0.7\nfade = true' if k2 == 'brake' else ''
                lk = look if k2 != 'brake' else look.replace('scale = 0.55', '').rstrip()
                print(f'[[lamps.{k2}]]\nat = [[{x:.3f}, {y:.3f}, {z:.3f}]]\nfaces = [0, 0, {fz}]\n{lk}{extra}\n')


def lamp_line(blocks):
    out = []
    for b in blocks:
        if 'raw' in b:
            out.append(b['raw']); continue
        fx, fy, fz = b.get('faces', [0, 0, 1]); t = b.get('test', 0.04)
        look = f" color {' '.join(str(v) for v in b['color'])} power {b['power']} scale {b['scale']}" + (' fade 1' if b.get('fade') else '')
        for x, y, z in b['at']:
            for sx in ((1, -1) if b.get('mirror', True) and abs(x) > 1e-3 else (1,)):
                X = sx * x
                out.append(f'{X:.3f} {y:.3f} {z:.3f} faces {sx * fx:g} {fy:g} {fz:g} test {X + sx * fx * t:.3f} {y + fy * t:.3f} {z + fz * t:.3f}{look}')
    return ', '.join(out)


# ------------------------------------------------------------------------------------------------ pictures
GT_SIZES = {
    'gt3r': dict(picture=(640, 448), thumb=(51, 27), logo=(256, 80), maker_icon=(51, 27), maker_logo=(475, 190), maker_background=(640, 448)),
    'gt4r': dict(picture=(640, 448), thumb=(128, 84), logo=(256, 80), maker_icon=(128, 84), maker_logo=(378, 135)),
}


def font(size):
    from PIL import ImageFont
    for f in (os.environ.get('CARKIT_FONT', ''), '/usr/share/fonts/noto/NotoSans-Bold.ttf', '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if f and Path(f).exists():
            return ImageFont.truetype(f, size)
    try:
        path = subprocess.run(['fc-match', '-f', '%{file}', 'sans:bold'], capture_output=True, text=True).stdout.strip()
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default(size)


def text_art(text, w, h, colour=(240, 240, 240, 255), shadow=True):
    """The text as large as fits in w x h, centred, on transparent."""
    from PIL import Image, ImageDraw
    big = Image.new('RGBA', (w * 4, h * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
    size = h * 4
    while size > 8:
        f = font(size); bb = d.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= w * 4 * 0.92 and bb[3] - bb[1] <= h * 4 * 0.78:
            break
        size = int(size * 0.92)
    x = (w * 4 - (bb[2] - bb[0])) / 2 - bb[0]; y = (h * 4 - (bb[3] - bb[1])) / 2 - bb[1]
    if shadow:
        d.text((x + size * 0.04, y + size * 0.05), text, font=f, fill=(0, 0, 0, 160))
    d.text((x, y), text, font=f, fill=colour)
    return big.resize((w, h), Image.LANCZOS)


def fit(im, w, h, fill=(0, 0, 0, 0), pad=0.0):
    from PIL import Image
    im = im.convert('RGBA')
    box = im.getchannel('A').point(lambda v: 255 if v > 128 else 0).getbbox()  # the car, not its faint shadow
    if box:
        im = im.crop(box)
    bw, bh = w * (1 - pad), h * (1 - pad)
    f = min(bw / im.width, bh / im.height)
    im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
    out = Image.new('RGBA', (w, h), fill)
    out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    return out


def cmd_pictures(a):
    R, s = load(a.project)
    from PIL import Image, ImageEnhance, ImageFilter, ImageDraw
    import numpy as np
    if not (R / 'work/conversion.json').exists():
        die('run prepare first')
    if not a.no_render:
        blender(R, 'render_pictures.py')
    W = R / 'work/pictures'
    studio = Image.open(W / 'raw_studio.png').convert('RGBA')
    cut = Image.open(W / 'raw_cutout.png').convert('RGBA')
    side = Image.open(W / 'raw_side.png').convert('RGB')
    car_name = s.get('car', {}).get('name', s['project']['title'])
    mk = s.get('maker', {})
    logo_src = Image.open(R / mk['logo']).convert('RGBA') if mk.get('logo') else None
    out = {}
    for game, Z in GT_SIZES.items():
        G = W / game; G.mkdir(exist_ok=True)
        lab, key = s['project']['label'], mk.get('key', 'maker')
        studio.convert('RGB').resize(Z['picture'], Image.LANCZOS).save(G / f'{lab}.png')
        # the thumbnail: the cut-out car, tight; GT3R's strip buttons are drawn on black
        th = fit(cut, Z['thumb'][0] * 4, Z['thumb'][1] * 4, (0, 0, 0, 255) if game == 'gt3r' else (0, 0, 0, 0), pad=0.04)
        th.resize(Z['thumb'], Image.LANCZOS).save(G / f'{lab}_thumb.png')
        text_art(car_name, *Z['logo']).save(G / f'{lab}_logo.png')
        files = dict(picture=f'{lab}.png', thumb=f'{lab}_thumb.png', logo=f'{lab}_logo.png')
        if mk:
            iw, ih = Z['maker_icon']
            icon = fit(logo_src, iw * 4, ih * 4, pad=0.12).resize((iw, ih), Image.LANCZOS) if logo_src else text_art(mk.get('name', key), iw, ih)
            icon.save(G / f'{key}_icon.png')
            lw, lh = Z['maker_logo']
            (fit(logo_src, lw, lh, pad=0.06) if logo_src else text_art(mk.get('name', key), lw, lh)).save(G / f'{key}_logo.png')
            files.update(maker_icon=f'{key}_icon.png', maker_logo=f'{key}_logo.png')
            if 'maker_background' in Z:
                bw, bh = Z['maker_background']
                bg = side.resize((bw, bh), Image.LANCZOS)
                bg = ImageEnhance.Color(bg).enhance(0.55); bg = ImageEnhance.Brightness(bg).enhance(0.55)
                bg = bg.filter(ImageFilter.GaussianBlur(1.2)).convert('RGBA')
                yy, xx = np.mgrid[0:bh, 0:bw]
                v = 1 - 0.55 * np.clip(((xx - bw / 2) / (bw / 2)) ** 2 + ((yy - bh / 2) / (bh / 2)) ** 2, 0, 1)
                arr = np.array(bg).astype(np.float32); arr[..., :3] *= v[..., None]
                bg = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
                mark = (fit(logo_src, int(bw * 0.4), int(bh * 0.18)) if logo_src else text_art(mk.get('name', key), int(bw * 0.4), int(bh * 0.14)))
                a_ = np.array(mark); a_[..., 3] = (a_[..., 3] * 0.8).astype(np.uint8)
                bg.alpha_composite(Image.fromarray(a_), (int(bw * 0.05), int(bh * 0.06)))
                bg.convert('RGB').save(G / f'{key}_background.png')
                files['maker_background'] = f'{key}_background.png'
        out[game] = files
    (W / 'pictures.json').write_text(json.dumps(out, indent=1))
    # one sheet to look at everything
    tiles = [(f'{g}/{f}', Image.open(W / g / f).convert('RGBA')) for g, fs in out.items() for f in fs.values()]
    sheet = Image.new('RGBA', (1300, 40 + sum(min(t.height, 460) + 30 for _, t in tiles[::2]) + 460), (120, 120, 120, 255))
    d = ImageDraw.Draw(sheet); x = y = 10; rowh = 0
    for i, (n, t) in enumerate(tiles):
        t2 = t if t.height <= 460 else t.resize((t.width * 460 // t.height, 460))
        if t2.width < 160 and t2.height < 100:
            t2 = t2.resize((t2.width * 3, t2.height * 3), Image.NEAREST)
        if x + t2.width > 1290:
            x, y, rowh = 10, y + rowh + 30, 0
        d.text((x, y), n, fill='white'); sheet.alpha_composite(t2, (x, y + 14))
        x += t2.width + 20; rowh = max(rowh, t2.height + 14)
    sheet = sheet.crop((0, 0, 1300, y + rowh + 30))
    sheet.convert('RGB').save(W / 'sheet.png')
    print('carkit pictures: written to', W, '- look at', W / 'sheet.png')


# ------------------------------------------------------------------------------------------------ package
def ini_value(v):
    if isinstance(v, bool):
        return 'yes' if v else 'no'
    if isinstance(v, list):
        return ' '.join(str(x) for x in v)
    return str(v)


def ini(sections):
    out = []
    for name, kv in sections:
        out.append(f'[{name}]')
        for k, v in kv.items():
            if k.startswith('_comment'):
                out += [f'; {line}' for line in str(v).splitlines()]
            else:
                out.append(f'{k} = {ini_value(v)}')
        out.append('')
    return '\n'.join(out)


def cmd_package(a):
    R, s = load(a.project)
    P = s['project']; W = R / 'work'
    c = json.loads((W / 'conversion.json').read_text())
    pics = json.loads((W / 'pictures/pictures.json').read_text()) if (W / 'pictures/pictures.json').exists() else {}
    if not pics:
        print('carkit package: no pictures yet (carkit.py pictures): packaging without them')
    mk, wh, cr = s.get('maker', {}), s.get('wheel', {}), s.get('credits', {})
    lamps = s.get('lamps', {})
    shutil.rmtree(R / 'dist', ignore_errors=True); (R / 'dist').mkdir()
    zips = []
    for game in ('gt3r', 'gt4r'):
        G = R / game
        shutil.rmtree(G, ignore_errors=True)
        p = G / P['mod']; wp = p if game == 'gt3r' else G / (P['mod'] + '_wheels')
        for d in (p / 'models', p / 'cars', wp / 'models', wp / 'wheels'):
            d.mkdir(parents=True, exist_ok=True)
        f = c['files']
        shutil.copy2(W / f['day'], p / 'models' / f['day'])
        if f.get('night'):
            shutil.copy2(W / f['night'], p / 'models' / f['night'])
        model = {'file': f'models/{f["day"]}'}
        if f.get('night'):
            model.update(eve=f'models/{f["night"]}', night=f'models/{f["night"]}')
        if f.get('rim'):
            shutil.copy2(W / f['rim'], wp / 'models' / f['rim'])
            model['wheel'] = wh.get('label', P['model'] + '_rim')
            (wp / 'wheels' / f'{model["wheel"]}.ini').write_text(ini([('wheel', dict(label=model['wheel'], brand=wh.get('brand', 'Custom'),
                                                                                         model=f'models/{f["rim"]}', for_sale='no'))]))
        model.update(s.get('model', {}))
        # the car file
        secs = []
        names = [n for n in SECTION_ORDER if n in s] + [n for n in s if n not in RESERVED and n not in SECTION_ORDER and n != 'paints']
        for n in names:
            kv = dict(s[n]); kv.update(s.get(game, {}).get(n, {}))
            if n == 'car':
                kv = {'label': P['label'], **kv}
                if mk.get('key'):
                    kv.setdefault('maker', mk.get('name', mk['key']))
            secs.append((n, kv))
        for n, kv in s.get(game, {}).items():  # sections only one game has ([opponent], [arcade]...)
            if n not in names and isinstance(kv, dict):
                secs.append((n, kv))
        secs.append(('model', model))
        if lamps:
            secs.append(('lamps', {k: lamp_line(v) for k, v in lamps.items() if v}))
        if s.get('paints'):
            secs.append(('paints', s['paints']))
        dealer = dict(s.get('dealer', {})); dealer.update(s.get(game, {}).get('dealer', {}))
        gp = pics.get(game, {})
        if gp:
            (p / 'images').mkdir(exist_ok=True)
            for k in ('picture', 'thumb', 'logo'):
                if k in gp:
                    shutil.copy2(W / 'pictures' / game / gp[k], p / 'images' / gp[k]); dealer.setdefault(k, f'images/{gp[k]}')
        secs.append(('dealer', dealer))
        (p / 'cars' / f'{P["label"]}.ini').write_text(f'; {P["title"]}: made with car-mod-kit (carkit)\n' + ini(secs))
        # the maker
        if mk.get(game):
            (p / 'makers').mkdir(exist_ok=True)
            m = dict(name=mk.get('name', mk['key']))
            if game == 'gt3r':
                m['region'] = mk['region']
            else:
                m['country'] = mk.get('country') or mk['region']
            m['description'] = mk.get('description', '')
            for k in ('icon', 'background', 'logo'):
                n = gp.get(f'maker_{k}')
                if n:
                    (p / 'images').mkdir(exist_ok=True); shutil.copy2(W / 'pictures' / game / n, p / 'images' / n); m[k] = f'images/{n}'
            (p / 'makers' / f'{mk["key"]}.ini').write_text(ini([('maker', m)]))
        readme = cr.get('readme', P['title'])
        if game == 'gt4r' and wp != p:
            readme += f'\nGT4R needs BOTH {p.name} and {wp.name} enabled.\n'
        # GT3R keeps the rim in the car's own folder (wp == p): only one mod.ini, named for the car
        for q, nm in ((p, P['title']),) + (((wp, P['title'] + ' rims'),) if wp != p else ()):
            q.joinpath('mod.ini').write_text(ini([('mod', dict(name=nm, version=cr.get('version', '1.0'), author=cr.get('author', 'sxdot'),
                                                               description=cr.get('description', P['title']), priority=10))]))
            q.joinpath('README.txt').write_text(readme)
            for f in cr.get('files', []):   # [credits] files: e.g. a model site's own readme that must travel with it
                shutil.copy2(R / f, q / Path(f).name)
        if wp != p and not any((wp / 'models').iterdir()):
            shutil.rmtree(wp)
        z = R / 'dist' / f'{re.sub(r"[^A-Za-z0-9]+", "_", P["title"]).strip("_")}_{game.upper()}.zip'
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
            for path in sorted(G.rglob('*')):
                if path.is_file():
                    zf.write(path, path.relative_to(G))
        zips.append(z)
        print(f'carkit package: {z} ({z.stat().st_size // 1024} KiB)')
    (R / 'README.txt').write_text(cr.get('readme', P['title']))
    prev = R / 'previews'
    if prev.exists() and any(prev.glob('final-*.png')):
        w = R / 'dist/website-previews'; w.mkdir(exist_ok=True)
        for f in prev.glob('final-*.png'):
            shutil.copy2(f, w / f'{P["mod"].replace("_", "-")}-{f.name[6:]}')


# ------------------------------------------------------------------------------------------------ check
def cmd_check(a):
    R, s = load(a.project)
    t = s.get('tools', {})
    # this machine's: the newest upstream nightly of each game, unpacked in test-builds/upstream-nightlies/<game>/ with a
    # `current` link to it (gh release download nightly -R matt-pulsipher/GT3-revisited / GT4-revisited)
    home = Path.home() / 'Projects/test-builds/upstream-nightlies'
    gt3tool = Path(t.get('gt3tool', home / 'gt3r/current/bin/gt3tool')).expanduser()
    gt4tool = Path(t.get('gt4tool', home / 'gt4r/current/bin/gt4tool')).expanduser()
    iso3 = Path(t.get('iso3', os.environ.get('GT3_ISO', Path.home() / 'Games/Gran Turismo 3 - A-Spec (USA) (v1.10)/Gran Turismo 3 - A-Spec (USA) (v1.10).iso'))).expanduser()
    iso4 = Path(t.get('iso4', os.environ.get('GT4_ISO', Path.home() / 'Downloads/Compressed/Gran Turismo 4 (USA, Canada) (v1.01).iso'))).expanduser()
    ok = True
    for tool, iso, arg in ((gt3tool, iso3, R / 'gt3r' / s['project']['mod']), (gt4tool, iso4, R / 'gt4r')):
        if not tool.exists() or not iso.exists() or not arg.exists():
            print(f'carkit check: skipped {tool.name}: missing {", ".join(str(x) for x in (tool, iso, arg) if not x.exists())}'); ok = False; continue
        print(f'carkit check: {tool.name} modcar', flush=True)
        r = subprocess.run(LOW + ['timeout', '600', str(tool), 'modcar', str(iso), str(arg)], capture_output=True, text=True)
        txt = r.stdout + r.stderr
        (R / 'work' / f'check-{tool.name}.log').write_text(txt)
        print('\n'.join('  ' + l for l in txt.splitlines()[-40:]))
        if r.returncode != 0 or re.search(r'\b(error|fail)', txt, re.I):
            ok = False
    print('carkit check:', 'OK' if ok else 'look at the output above')


def cmd_all(a):
    for f in (cmd_prepare, cmd_pictures, cmd_package, cmd_check):
        f(a)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    i = sp.add_parser('init'); i.add_argument('project'); i.add_argument('--source', required=True); i.add_argument('--name'); i.add_argument('--force', action='store_true')
    for n in ('inspect', 'prepare', 'lamps', 'package', 'check', 'all'):
        sp.add_parser(n).add_argument('project')
    pp = sp.add_parser('pictures'); pp.add_argument('project'); pp.add_argument('--no-render', action='store_true', help='remake the pictures from the last renders')
    a = ap.parse_args()
    if a.cmd == 'all':
        a.no_render = False
    globals()['cmd_' + a.cmd](a)


if __name__ == '__main__':
    main()
