#!/usr/bin/env python3
"""carkit: make a GT3 Revisited + GT4 Revisited car mod from a 3D model, driven by one car.toml.

    python3 -I carkit.py init     <project dir> --source <model file> [--name "Maker Model 1999"]
    python3 -I carkit.py inspect  <project dir>     # import, list parts/materials, render four views
    python3 -I carkit.py prepare  <project dir>     # body, night body, rim glb (Blender)
    python3 -I carkit.py lamps    <project dir>     # measure the lamp parts, suggest [[lamps.*]] blocks
    python3 -I carkit.py curve    <project dir>     # torque curve and top speed from [engine]'s real figures (--write)
    python3 -I carkit.py pictures <project dir>     # dealer picture, thumbnails, car logo, maker icon/background/logo
    python3 -I carkit.py package  <project dir>     # mod folders for both games, README, mod.ini, ZIPs
    python3 -I carkit.py check    <project dir>     # gt3tool / gt4tool modcar
    python3 -I carkit.py all      <project dir>     # prepare, pictures, package, check

Heavy steps run at the lowest priority with 4 threads, one at a time. See carkit/README.md.
"""
import argparse, json, math, os, re, shutil, struct, subprocess, sys, tomllib, zipfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))   # python3 -I leaves the script's folder out
import torquecurve as tc

WINDOWS = os.name == 'nt'
EXE = '.exe' if WINDOWS else ''
for _f in (sys.stdout, sys.stderr):   # a Windows console or pipe may not take every character carkit prints
    _f.reconfigure(errors='replace')


def find_blender():
    """$BLENDER, else blender on the PATH, else (Windows) the newest one installed under Program Files or Steam."""
    if os.environ.get('BLENDER'):
        return os.environ['BLENDER']
    if shutil.which('blender'):
        return shutil.which('blender')
    if WINDOWS:
        found = []
        for root in {os.environ.get('ProgramFiles', r'C:\Program Files'), os.environ.get('ProgramW6432', r'C:\Program Files')}:
            found += Path(root, 'Blender Foundation').glob('Blender*/blender.exe')
        found += Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)'), 'Steam/steamapps/common/Blender').glob('blender.exe')
        if found:
            ver = lambda f: [int(x) for x in re.findall(r'\d+', f.parent.name)] or [0]
            return str(max(found, key=ver))
    return 'blender'


BLENDER = find_blender()
LOW = ['nice', '-n', '19', 'ionice', '-c', '3']   # Linux: lowest CPU and disk priority


def run(cmd, timeout, **kw):
    """Run a tool with a time limit. On Linux at the lowest priority (nice / ionice) under timeout; elsewhere (Windows,
    macOS) at normal priority, with Python's own time limit. A run that takes too long ends with code 124, as timeout's does."""
    if kw.get('text') or kw.get('capture_output'):
        kw.setdefault('encoding', 'utf-8'); kw.setdefault('errors', 'replace')
    cmd = [str(c) for c in cmd]
    if sys.platform.startswith('linux') and shutil.which('nice') and shutil.which('ionice') and shutil.which('timeout'):
        return subprocess.run(LOW + ['timeout', str(timeout)] + cmd, **kw)
    try:
        return subprocess.run(cmd, timeout=timeout, **kw)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
        err = e.stderr.decode('utf-8', 'replace') if isinstance(e.stderr, bytes) else (e.stderr or '')
        return subprocess.CompletedProcess(cmd, 124, out, err + f'\ncarkit: stopped after {timeout} s')
RESERVED = {'project', 'source', 'materials', 'night', 'lamps', 'maker', 'wheel', 'credits', 'pictures', 'tools', 'gt3r', 'gt4r', 'model', 'dealer', 'engine'}
SECTION_ORDER = ['car', 'body', 'powertrain', 'drivetrain', 'tires', 'sound', 'arcade', 'opponent', 'reference']


def die(msg):
    sys.exit(f'carkit: {msg}')


# ------------------------------------------------------------------------------------------------ spec
def load(project):
    R = Path(project).expanduser().resolve()
    f = R / 'car.toml'
    if not f.exists():
        die(f'{f} not found (carkit.py init first)')
    s = tomllib.loads(f.read_text(encoding='utf-8'))
    p = s.setdefault('project', {})
    p['dir'] = str(R)
    for k in ('mod', 'label', 'model', 'title'):
        if not p.get(k):
            die(f'[project] {k} is missing')
    s.setdefault('source', {})
    (R / 'work').mkdir(exist_ok=True)
    (R / 'work/spec.json').write_text(json.dumps(s, indent=1), encoding='utf-8')
    return R, s


def blender(R, script, timeout=3600):
    cmd = [BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-t', '4', '--python', str(KIT / 'blender' / script),
                 '--', str(R / 'work/spec.json')]
    log = R / 'work' / (Path(script).stem + '.log')
    print('carkit: running', script, '(log:', log, ')', flush=True)
    with open(log, 'w', encoding='utf-8') as lf:
        try:
            rc = run(cmd, timeout, stdout=lf, stderr=subprocess.STDOUT).returncode
        except FileNotFoundError:
            die(f'Blender not found ({BLENDER}): install it, or set BLENDER to its blender{EXE}')
    tail = log.read_text(errors='replace', encoding='utf-8').splitlines()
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
#                          (ring = [r, n] halo rings, strip = n LED lines, glow = true markers/DRLs: carkit/README.md)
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
# emblem = "references/maker_emblem.png"   # the maker's badge, cut out (transparent): dealer art in each game's own style
# wordmark = "MAKER"         # GT3R: the lettering beside the emblem (default: the name; false: the emblem alone)
# logo = "references/maker_logo.png"   # or finished artwork, used as it is for the icon and logo (else the name in text)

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
    (R / 'car.toml').write_text(TEMPLATE.format(title=title, mod=model, label=base[:24], model=model[:20], source=rel.as_posix()), encoding='utf-8')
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
    info = json.loads((R / 'work/inspection.json').read_text(encoding='utf-8'))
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
    c = json.loads((R / 'work/conversion.json').read_text(encoding='utf-8'))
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
                out.append(dict(material=name, area=area, centre=(vs.min(0) + vs.max(0)) / 2, lo=vs.min(0), hi=vs.max(0), normal=nrm, pts=vs))
    return out


def lamp_shape(p):
    """A lamp piece's shape seen face on: ('ring', radius) for a hollow round piece (a halo ring), ('strip', ends) for a
    long thin one (an LED bar), else ('spot', None)."""
    import numpy as np
    n = np.array(p['normal'], float)
    if np.linalg.norm(n) < 0.5:  # faces every way (a closed lens): look along the longest-way-out axis instead
        n = np.zeros(3); n[np.argmin(p['hi'] - p['lo'])] = 1
    q = p['pts'] - p['pts'].mean(0); q = q - np.outer(q @ n, n)
    _, sv, vt = np.linalg.svd(q, full_matrices=False)
    ext = [float(np.ptp(q @ vt[k])) for k in (0, 1)]
    if ext[0] < 0.02:
        return 'spot', None
    if ext[1] > 0.02 and ext[0] / ext[1] < 1.3:
        r = (ext[0] + ext[1]) / 4
        if p['area'] < 0.55 * math.pi * r * r:  # far less than a disc of that size: a ring, not a round lens
            return 'ring', (r + math.sqrt(max(r * r - p['area'] / math.pi, 0))) / 2  # the band's middle
    if ext[0] / max(ext[1], 1e-3) > 4:  # a polyline down its length: the mean of five slices, ends at the ends
        t = q @ vt[0]; P = p['pts']; edges = np.linspace(t.min(), t.max(), 6); line = []
        for k in range(5):
            m = (t >= edges[k]) & (t <= edges[k + 1])
            if m.any():
                line.append(P[m].mean(0))
        line[0] = P[np.argmin(t)] * 0.5 + line[0] * 0.5; line[-1] = P[np.argmax(t)] * 0.5 + line[-1] * 0.5
        return 'strip', line
    return 'spot', None


def cmd_lamps(a):
    R, s = load(a.project)
    c = json.loads((R / 'work/conversion.json').read_text(encoding='utf-8'))
    f = R / 'work' / (c['files']['night'] or c['files']['day'])

    def rolefor(n):
        n = n.lower()
        if 'brake' in n or 'tail' in n:
            return 'brake'
        if any(w in n for w in ('drl', 'running', 'daytime', 'marker', 'position')):
            return 'drl'
        return 'head' if any(w in n for w in ('head', 'lamp', 'light')) else None
    parts = [p for p in glb_parts(f, lambda n: rolefor(n) is not None) if p['area'] > 2e-4]
    print(f'carkit lamps: lamp pieces on {f.name} (glTF frame: x, y up, z forward; x > 0 = the car\'s left)')
    for p in sorted(parts, key=lambda p: -p['area'])[:40]:
        lo, hi = p['lo'], p['hi']; sh, v = lamp_shape(p)
        tag = f'  ring r {v:.3f}' if sh == 'ring' else '  strip' if sh == 'strip' else ''
        print(f"  {p['material']:22s} area {p['area']:.4f}  x {lo[0]:+.3f}..{hi[0]:+.3f}  y {lo[1]:.3f}..{hi[1]:.3f}  z {lo[2]:+.3f}..{hi[2]:+.3f}{tag}")
    print('\nSuggested blocks (left side only; mirror = true adds the right). Check each against the pieces above,\n'
          'drop indicators and reversing lamps, and keep at most a few per kind. Round hollow pieces come out as rings,\n'
          'long thin ones as strips; DRL / marker pieces as tail lamps with glow (lit with the lights):\n')
    for kind in ('head', 'drl', 'brake'):
        across = lambda p: p['lo'][0] < -0.05 < 0.05 < p['hi'][0] and lamp_shape(p)[0] == 'strip'  # a full-width light bar
        ps = [p for p in parts if rolefor(p['material']) == kind and (p['centre'][0] > 0.05 or across(p))]
        ps = sorted(ps, key=lambda p: -p['area'])[:4]
        for p in ps:
            x, y, z = p['centre']
            nx, ny, nz = (round(float(v), 1) + 0.0 for v in p["normal"])
            fz = 1 if kind in ('head', 'drl') else -1
            faces = f'[{nx:g}, {ny:g}, {nz:g}]' if abs(nx) + abs(ny) + abs(nz) > 0.5 else f'[0, 0, {fz}]'
            sh, v = lamp_shape(p)
            look = {'head': 'color = [1, 0.96, 0.88]\npower = 12\nscale = 0.6',
                    'drl': 'color = [1, 1, 1]\npower = 4\nscale = 0.4\nglow = true',
                    'brake': 'color = [1, 0.03, 0.01]\npower = 4\nscale = 0.55'}[kind]
            if sh == 'ring':
                n = max(8, min(24, round(2 * math.pi * v / 0.03)))
                where = f'at = [[{x:.3f}, {y:.3f}, {z:.3f}]]\nring = [{v:.3f}, {n}]'
                look = re.sub(r'scale = [\d.]+', 'scale = [0.35, 0.08]', look)
            elif sh == 'strip':
                L = sum(math.dist(v[i], v[i + 1]) for i in range(len(v) - 1)); n = max(3, min(16, round(L / 0.08) + 1))
                where = 'at = [' + ', '.join(f'[{e[0]:.3f}, {e[1]:.3f}, {e[2]:.3f}]' for e in v) + f']\nstrip = {n}'
                if across(p):
                    where += '\nmirror = false'
                look = re.sub(r'scale = [\d.]+', 'scale = 0.4', look)  # one value: a two-value scale hid the glows in GT4R tests
            else:
                where = f'at = [[{x:.3f}, {y:.3f}, {z:.3f}]]'
            for k2 in {'head': ('head',), 'drl': ('tail',), 'brake': ('tail', 'brake')}[kind]:
                lk = look
                if kind == 'brake' and k2 == 'brake':
                    lk = re.sub(r'\nscale = [^\n]+', '', look) + ('\nscale = [0.4, 0.1]' if sh == 'ring' else '\nscale = 0.55' if sh == 'strip' else '\nscale = 0.7') + '\nfade = true'
                print(f'[[lamps.{k2}]]\n{where}\nfaces = {faces}\n{lk}\n')


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def ring_bars(at, faces, r, n):
    """A ring's bars as the game makes them (GT3R car_lamp_list.cpp): (point, way along the ring) for each."""
    f = _unit(faces); u = _cross([0, 1, 0], f)
    u = _unit(u) if math.sqrt(sum(c * c for c in u)) > 1e-3 else [1, 0, 0]
    up = _cross(f, u); out = []
    for j in range(n):
        t = 2 * math.pi * j / n; c, s_ = math.cos(t), math.sin(t)
        out.append(([at[i] + (u[i] * c + up[i] * s_) * r for i in range(3)], [up[i] * c - u[i] * s_ for i in range(3)]))
    return out


def strip_points(pts, n):
    """n points evenly along the polyline pts (ends included), each with the way along it there."""
    segs = [(pts[i], pts[i + 1], math.dist(pts[i], pts[i + 1])) for i in range(len(pts) - 1)]
    total = sum(L for *_, L in segs) or 1.0
    out = []
    for k in range(n):
        d = total * k / (n - 1) if n > 1 else total / 2
        for a, b, L in segs:
            if d <= L + 1e-9 or (a, b, L) == segs[-1]:
                t = min(d / L, 1.0) if L else 0.0
                out.append(([a[i] + (b[i] - a[i]) * t for i in range(3)], _unit([b[i] - a[i] for i in range(3)])))
                break
            d -= L
    return out


def lamp_records(kind, b):
    """One [[lamps.<kind>]] block as the lamps it writes: (text, how many lamps the game reads)."""
    if 'raw' in b:
        return [(b['raw'], b['raw'].count(',') + 1)]
    fx, fy, fz = b.get('faces', [0, 0, 1]); t = b.get('test', 0.04)
    sc = b.get('scale', 1)
    sc = ' '.join(f'{v:g}' for v in sc) if isinstance(sc, list) else f'{sc:g}'
    look = f" color {' '.join(f'{v:g}' for v in b['color'])} power {b['power']} scale {sc}" + (' fade 1' if b.get('fade') else '')
    if b.get('glow'):
        if kind != 'tail':
            die(f'[[lamps.{kind}]] glow = true: only tail lamps take glow (head and brake lamps glow already)')
        look += ' glow 1'
    ring = b.get('ring')
    if ring is not None:
        r, n = (ring, 12) if not isinstance(ring, list) else (ring[0], ring[1] if len(ring) > 1 else 12)
        if not 0 < r <= 2 or not 3 <= n <= 32 or n != int(n):
            die(f'[[lamps.{kind}]] ring = {ring}: a radius above 0, at most 2 m, and 3 to 32 bars')
        n = int(n)
    strip = b.get('strip')
    if strip is not None and ring is not None:
        die(f'[[lamps.{kind}]]: ring and strip in one block')
    if strip is not None and (len(b['at']) < 2 or not 1 <= strip <= 32):
        die(f'[[lamps.{kind}]] strip = {strip}: give 1 to 32 lamps and two or more points in at (the line they follow)')
    wide = math.sqrt(sum(c * c for c in b['across'])) if 'across' in b else 1.0
    out = []
    mirror = b.get('mirror', True)
    # (side, points): a strip is one line, mirrored whole; other blocks mirror each point off the centre line
    groups = ([(sx, b['at']) for sx in ((1, -1) if mirror and any(abs(p[0]) > 1e-3 for p in b['at']) else (1,))] if strip is not None else
              [(sx, [p]) for p in b['at'] for sx in ((1, -1) if mirror and abs(p[0]) > 1e-3 else (1,))])
    for sx, pts in groups:
        F = [sx * fx, fy, fz]
        pts = [[sx * p[0], p[1], p[2]] for p in pts]
        if strip is not None:  # a line of lamps along the points, each lying along the line (LED strips, running lights)
            Fu = _unit(F)  # the line's way, laid in the lamp's face (square to `faces`), as a ring's bars are
            lamps = [(p, [a * wide for a in _unit([along[i] - Fu[i] * sum(along[k] * Fu[k] for k in range(3)) for i in range(3)])])
                     for p, along in strip_points(pts, int(strip))]
        elif ring is not None and b.get('expand'):  # the ring's bars written out: read by builds without `ring`
            lamps = [(q, [a * wide for a in along]) for p in pts for q, along in ring_bars(p, F, r, n)]
        else:
            lamps = [(p, [sx * b['across'][0], b['across'][1], b['across'][2]] if 'across' in b else None) for p in pts]
        for (X, Y, Z), ac in lamps:
            txt = f'{X:.3f} {Y:.3f} {Z:.3f} faces {F[0]:g} {fy:g} {fz:g}'
            if ac:
                txt += f' across {ac[0]:.3f} {ac[1]:.3f} {ac[2]:.3f}'
            txt += f' test {X + F[0] * t:.3f} {Y + fy * t:.3f} {Z + fz * t:.3f}{look}'
            if ring is not None and not b.get('expand'):
                txt += f' ring {r:g} {n}'
            out.append((txt, n if ring is not None and not b.get('expand') else 1))
    return out


def lamp_lines(lamps, label=''):
    """[lamps] from the [[lamps.*]] blocks, each list held to the game's 32 lamps (rings and strips counted out)."""
    out = {}
    for kind, blocks in lamps.items():
        if not blocks:
            continue
        recs = [r for b in blocks for r in lamp_records(kind, b)]
        count = sum(n for _, n in recs)
        if count > 32:
            die(f'{label}[lamps] {kind}: {count} lamps, the game reads at most 32 a list (a ring counts its bars, a strip its lamps)')
        out[kind] = ', '.join(t for t, _ in recs)
    return out


def lamps_need_ring_build(lamps):
    """True when [lamps] uses ring or glow: GT3R ring-lamps (sxdot/GT3-revisited PR #705) or newer reads them."""
    return any(b.get('glow') or (b.get('ring') is not None and not b.get('expand')) or ' ring ' in b.get('raw', '') or ' glow ' in b.get('raw', '')
               for blocks in lamps.values() for b in blocks)


# ------------------------------------------------------------------------------------------------ pictures
GT_SIZES = {
    'gt3r': dict(picture=(640, 448), thumb=(51, 27), logo=(256, 80), maker_icon=(51, 27), maker_logo=(475, 190), maker_background=(640, 448)),
    'gt4r': dict(picture=(640, 448), thumb=(128, 84), logo=(256, 80), maker_icon=(128, 84), maker_logo=(378, 135)),
}


def font(size):
    from PIL import ImageFont
    win = Path(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
    for f in (os.environ.get('CARKIT_FONT', ''), '/usr/share/fonts/noto/NotoSans-Bold.ttf', '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', win / 'segoeuib.ttf', win / 'arialbd.ttf',
              '/System/Library/Fonts/Supplemental/Arial Bold.ttf'):
        if f and Path(f).exists():
            return ImageFont.truetype(str(f), size)
    try:
        path = subprocess.run(['fc-match', '-f', '%{file}', 'sans:bold'], capture_output=True, text=True, encoding='utf-8').stdout.strip()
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


def shadowed(art, w, h, pad, dx, dy, blur, strength):
    """Artwork fitted into w x h with the soft drop shadow the games' own maker logos have."""
    from PIL import Image, ImageFilter
    K = 3
    im = fit(art, w * K, h * K, pad=pad)
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 255), (round(dx * K), round(dy * K)), im.getchannel('A').point(lambda v: round(v * strength)))
    sh = sh.filter(ImageFilter.GaussianBlur(blur * K)); sh.alpha_composite(im)
    return sh.resize((w, h), Image.LANCZOS)


def wordmark(mk):
    """The maker's name as lettering: [maker] wordmark, wordmark_color, wordmark_font (a file), wordmark_stretch."""
    from PIL import Image, ImageDraw, ImageFont
    t = mk['wordmark'] if isinstance(mk.get('wordmark'), str) else mk.get('name', '')
    f = ImageFont.truetype(str(Path(mk['wordmark_font']).expanduser()), 240) if mk.get('wordmark_font') else font(240)
    x0, y0, x1, y1 = f.getbbox(t)
    im = Image.new('RGBA', (x1 - x0 + 8, y1 - y0 + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - x0, 4 - y0), t, font=f, fill=mk.get('wordmark_color', '#E9E9E9'))
    return im.resize((round(im.width * mk.get('wordmark_stretch', 1.0)), im.height), Image.LANCZOS)


def maker_art(game, mk, emblem, studio, Z):
    """The dealer's pictures in each game's own style -> {icon, logo, background}.
    GT3: a tile on flat grey, the name with the emblem to its right, a close-up of the car in black and green.
    GT4: the emblem alone, shaded, with a wider shadow."""
    from PIL import Image
    import numpy as np
    out = {}
    iw, ih = Z['maker_icon']; lw, lh = Z['maker_logo']
    if game == 'gt3r':
        icon = Image.new('RGBA', (iw, ih), (182, 182, 182, 255))
        icon.alpha_composite(fit(emblem, iw * 4, ih * 4, pad=0.03).resize((iw, ih), Image.LANCZOS)); out['icon'] = icon
        if mk.get('wordmark', True):
            wm = wordmark(mk); H = 600; e = emblem.resize((round(emblem.width * H / emblem.height), H), Image.LANCZOS)
            room = H * (lw / lh) * 0.94 - e.width - H * 0.08      # what the emblem leaves of the width
            k = min(room / wm.width, H * 0.6 / wm.height); wm = wm.resize((round(wm.width * k), round(wm.height * k)), Image.LANCZOS)
            art = Image.new('RGBA', (wm.width + round(H * 0.08) + e.width, H), (0, 0, 0, 0))
            art.alpha_composite(wm, (0, (H - wm.height) // 2)); art.alpha_composite(e, (art.width - e.width, 0))
        else:
            art = emblem
        out['logo'] = shadowed(art, lw, lh, 0.03, 2.5, 2.5, 1.6, 0.85)
    else:
        out['icon'] = shadowed(emblem, iw, ih, 0.05, 1.5, 2, 1.8, 0.75)
        out['logo'] = shadowed(emblem, lw, lh, 0.05, 3, 3.5, 3, 0.75)
    if 'maker_background' in Z:
        bw, bh = Z['maker_background']
        W, H = studio.size; z = mk.get('backdrop_zoom', 1.25)       # the nose, large and off to the right
        cx, cy = mk.get('backdrop_at', [0.40, 0.52]); w, h = W / z, W / z * bh / bw
        x, y = min(max(cx * W - w / 2, 0), W - w), min(max(cy * H - h / 2, 0), H - h)
        g = np.asarray(studio.convert('L').resize((bw, bh), Image.LANCZOS, box=(x, y, x + w, min(y + h, H))), np.float32) / 255
        yy, xx = np.mgrid[0:bh, 0:bw]; t = np.clip(0.42 * xx / bw + 0.58 * yy / bh, 0, 1)[..., None] ** 1.25
        base = np.array([4, 5, 5]) * (1 - t) + np.array([6, 118, 70]) * t
        lit = np.array([58, 70, 66]) * (1 - t) + np.array([70, 160, 118]) * t
        g = np.clip(g * 1.1, 0, 1)[..., None] ** 0.8 * 0.6
        out['background'] = Image.fromarray((base * (1 - g) + lit * g).clip(0, 255).astype(np.uint8))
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
    emblem = Image.open(R / mk['emblem']).convert('RGBA') if mk.get('emblem') else None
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
        if mk and emblem:
            for k, im in maker_art(game, mk, emblem, studio, Z).items():
                im.save(G / f'{key}_{k}.png'); files[f'maker_{k}'] = f'{key}_{k}.png'
        elif mk:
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
    (W / 'pictures.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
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
    c = json.loads((W / 'conversion.json').read_text(encoding='utf-8'))
    pics = json.loads((W / 'pictures/pictures.json').read_text(encoding='utf-8')) if (W / 'pictures/pictures.json').exists() else {}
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
                                                                                         model=f'models/{f["rim"]}', for_sale='no'))]), encoding='utf-8')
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
            if n not in names and n != 'lamps' and isinstance(kv, dict):
                secs.append((n, kv))
        secs.append(('model', model))
        gl = {**lamps, **s.get(game, {}).get('lamps', {})}  # [[gt3r.lamps.tail]] / [[gt4r.lamps.*]] replace that list for one game
        if gl:
            secs.append(('lamps', lamp_lines(gl, f'{game}: ')))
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
        (p / 'cars' / f'{P["label"]}.ini').write_text(f'; {P["title"]}: made with car-mod-kit (carkit)\n' + ini(secs), encoding='utf-8')
        # the maker
        if mk.get(game):
            (p / 'makers').mkdir(exist_ok=True)
            m = dict(name=mk.get(f'{game}_name') or mk.get('name', mk['key']))   # (the cars' maker matches it whatever the capitals)
            if game == 'gt3r':
                m['region'] = mk['region']
            else:
                m['country'] = mk.get('country') or mk['region']
            m['description'] = mk.get('description', '')
            for k in ('icon', 'background', 'logo'):
                n = gp.get(f'maker_{k}')
                if n:
                    (p / 'images').mkdir(exist_ok=True); shutil.copy2(W / 'pictures' / game / n, p / 'images' / n); m[k] = f'images/{n}'
            (p / 'makers' / f'{mk["key"]}.ini').write_text(ini([('maker', m)]), encoding='utf-8')
        readme = cr.get('readme', P['title'])
        if game == 'gt4r' and wp != p:
            readme += f'\nGT4R needs BOTH {p.name} and {wp.name} enabled.\n'
        # GT3R keeps the rim in the car's own folder (wp == p): only one mod.ini, named for the car
        for q, nm in ((p, P['title']),) + (((wp, P['title'] + ' rims'),) if wp != p else ()):
            q.joinpath('mod.ini').write_text(ini([('mod', dict(name=nm, version=cr.get('version', '1.0'), author=cr.get('author', 'sxdot'),
                                                               description=cr.get('description', P['title']), priority=10))]), encoding='utf-8')
            q.joinpath('README.txt').write_text(readme, encoding='utf-8')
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
    (R / 'README.txt').write_text(cr.get('readme', P['title']), encoding='utf-8')
    prev = R / 'previews'
    if prev.exists() and any(prev.glob('final-*.png')):
        w = R / 'dist/website-previews'; w.mkdir(exist_ok=True)
        for f in prev.glob('final-*.png'):
            shutil.copy2(f, w / f'{P["mod"].replace("_", "-")}-{f.name[6:]}')


# ------------------------------------------------------------------------------------------------ curve
def set_toml(text, section, key, value, note=''):
    """Set key in [section] of a car.toml, leaving everything else as it is."""
    line = f'{key} = {value}' + (f'   # {note}' if note else '')
    m = re.search(rf'^\[{re.escape(section)}\][^\n]*\n', text, re.M)
    if not m:
        return text.rstrip('\n') + f'\n\n[{section}]\n{line}\n'
    end = re.search(r'^\[', text[m.end():], re.M)
    b = m.end() + end.start() if end else len(text)
    body = text[m.end():b]
    new, n = re.subn(rf'^{re.escape(key)}\s*=.*$', lambda _: line, body, count=1, flags=re.M)
    if not n:
        new = body.rstrip('\n') + f'\n{line}\n' + ('\n' if end else '')
    return text[:m.end()] + new + text[b:]


def set_ini(text, section, kv):
    """Set keys in one section of a packaged car file."""
    out, cur, left = [], None, dict(kv)
    for l in text.splitlines():
        h = re.match(r'\[(.+)\]\s*$', l)
        if h:
            cur = h[1]; out.append(l)
            if cur == section:
                out += [f'{k} = {v}' for k, v in left.items()]
            continue
        if cur == section and l.split('=')[0].strip() in kv:
            continue
        out.append(l)
    return '\n'.join(out) + '\n'


def fit_top_speed(R, s, T, powertrain, target, area):
    """The drag coefficient whose top speed in GT3's own test is the real one. Works on a copy of the packaged mod."""
    src = R / 'gt3r' / s['project']['mod']
    name = f'{s["project"]["label"]}.ini'
    if not (src / 'cars' / name).exists():
        print('carkit curve: no packaged GT3R mod yet, so the top speed was not fitted: run package, then curve again'); return None
    if not T['gt3tool'].exists() or not T['iso3'].exists():
        print('carkit curve: the top speed needs gt3tool and the GT3 disc ([tools] gt3tool, iso3)'); return None
    tmp = R / 'work/curve-fit'
    shutil.rmtree(tmp, ignore_errors=True); shutil.copytree(src, tmp)
    base = set_ini((tmp / 'cars' / name).read_text(encoding='utf-8'), 'powertrain', powertrain)
    seen = {}

    def run(c):   # c: the drag coefficient in hundredths, the game's own step
        if c not in seen:
            (tmp / 'cars' / name).write_text(set_ini(base, 'body', dict(cd=f'{c / 100:.2f}', frontal_area_m2=area)), encoding='utf-8')
            r = run([T['gt3tool'], 'modcar', T['iso3'], tmp], 600, capture_output=True, text=True)
            txt = r.stdout + r.stderr
            m = re.search(r'top speed\s+([\d.]+) km/h', txt)
            if not m:
                die('gt3tool gave no top speed:\n' + '\n'.join(txt.splitlines()[-15:]))
            seen[c] = (float(m[1]), txt)
            print(f'  cd {c / 100:.2f}: {m[1]} km/h', flush=True)
        return seen[c][0]
    lo, hi = 15, 90   # speed falls as drag rises
    if run(lo) < target:
        print(f'carkit curve: even at cd {lo / 100:.2f} the car stops at {run(lo):.0f} km/h: the power, the gearing or the redline holds it'
              ' (see the gear table)')
        best = None
    elif run(hi) > target:
        print(f'carkit curve: still faster than that at cd {hi / 100:.2f}: check [engine] and the frontal area'); best = None
    else:
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if run(mid) >= target:
                lo = mid
            else:
                hi = mid
        best = min((lo, hi), key=lambda c: abs(run(c) - target))
    if best is not None:
        print('\n'.join('  ' + l.strip() for l in seen[best][1].splitlines() if re.match(r'\s+(0-60 mph|0-100|1/4 mile|top speed)', l)))
    shutil.rmtree(tmp, ignore_errors=True)
    return best / 100 if best is not None else None


def cmd_curve(a):
    """[engine]'s real figures -> [powertrain] curve, max_rpm, idle_rpm and [body] cd, frontal_area_m2."""
    R, s = load(a.project)
    if a.gt4r_kmh:   # gt4tool has no top-speed test: the speed is read off GT4R's speedometer, and this corrects its drag
        target = s.get('reference', {}).get('top_speed_kmh')
        cd = s.get('gt4r', {}).get('body', {}).get('cd') or s.get('body', {}).get('cd')
        if not target or not cd:
            die('--gt4r-kmh needs [reference] top_speed_kmh and a fitted [body] cd (curve --write first)')
        new = round(cd * (a.gt4r_kmh / target) ** 3, 2)   # at the top speed, power = drag x speed cubed
        print(f'carkit curve: GT4R ran {a.gt4r_kmh:g} km/h at cd {cd:.2f}; for {target} km/h its cd is about {new:.2f}')
        if a.write:
            f = R / 'car.toml'; shutil.copy2(f, R / 'work/car.toml.before-curve')
            txt = set_toml(f.read_text(encoding='utf-8'), 'gt4r.body', 'cd', f'{new:.2f}', f'for {target} km/h on GT4R\'s test course (carkit.py curve --gt4r-kmh)')
            tomllib.loads(txt); f.write_text(txt, encoding='utf-8'); print('carkit curve: written to car.toml. Run package, then measure again')
        return
    e = s.get('engine')
    if not e:
        die('car.toml has no [engine] section (carkit/README.md: "Torque curve and top speed")')
    T, _ = disc_tools(s)
    redline = e.get('redline_rpm') or s.get('powertrain', {}).get('max_rpm')
    if not redline:
        die('[engine] redline_rpm is missing')
    try:
        if e.get('curve'):                       # a measured torque curve, rpm:Nm
            pts, how = tc.parse(e['curve']), 'the given torque curve'
        elif e.get('power_curve'):               # a measured power curve
            pts, how = tc.from_power(tc.parse(e['power_curve']), e.get('power_unit', 'ps')), 'the given power curve'
        else:
            miss = [k for k in ('power_rpm', 'torque_nm', 'torque_rpm') if not e.get(k)]
            ps = e.get('power_ps') or next((e[k] * tc.TO_HP[u] / tc.TO_HP['ps'] for k, u in (('power_hp', 'hp'), ('power_kw', 'kw')) if e.get(k)), None)
            if miss or not ps:
                die('[engine] needs ' + ', '.join(miss + ([] if ps else ['power_ps (or power_hp, power_kw)'])))
            kind = e.get('shape', 'na')
            if kind not in tc.SHAPES:
                die(f'[engine] shape = "{kind}": one of {", ".join(tc.SHAPES)}')
            shape = tc.shape_of(tc.disc_curve(e['like'], **T)) if e.get('like') else tc.SHAPES[kind]
            pts, notes = tc.make(ps, e['power_rpm'], e['torque_nm'], e['torque_rpm'], redline, shape, e.get('plateau_to_rpm'))
            how = f'through the published peaks; below the torque peak, {e["like"] + chr(39) + "s shape" if e.get("like") else "the usual " + kind + " shape"}'
            for n in notes:
                print('carkit curve: NOTE:', n)
        if e.get('scale_to_nm'):
            pts = tc.scale(pts, e['scale_to_nm'])
    except (tc.CurveError, KeyError) as x:
        die(x)
    curve = tc.text(pts)
    print(f'carkit curve: {how}\n  curve = "{curve}"\n  {tc.report(tc.parse(curve))}, limiter {redline:.0f} rpm')
    for g in tc.LIMITS:
        for q in tc.problems(pts, redline, g):
            print(f'carkit curve: {g}: {q}')
    target = s.get('reference', {}).get('top_speed_kmh')
    dt, ty = s.get('drivetrain', {}), s.get('tires', {})
    tyre = ty.get('front' if dt.get('drive') == 'FF' else 'rear') or ty.get('front')
    if target and dt.get('gears') and dt.get('final_drive') and tyre:
        print(f'  gear   ratio   km/h at the limiter   at {target} km/h')
        rows = tc.gear_table(pts, [float(x) for x in str(dt['gears']).split()], dt['final_drive'], tc.tyre_radius(tyre), redline, target)
        for i, (g, v, rpm, ps) in enumerate(rows, 1):
            print(f'  {i:4}  {g:6.3f}   {v:19.0f}   ' + (f'{rpm:.0f} rpm, {ps:.0f} PS' if ps else 'past the limiter'))
        if not any(r[3] for r in rows):
            print('carkit curve: no gear reaches the real top speed before the limiter: check the ratios, the final drive and the tyres')
    pt = dict(curve=curve, max_rpm=round(redline))
    if e.get('idle_rpm'):
        pt['idle_rpm'] = e['idle_rpm']
    bd = s.get('body', {}); area = e.get('frontal_area_m2'); est = ''
    cd = None
    if target:
        if not area and bd.get('width_mm') and bd.get('height_mm'):
            area = round(bd['width_mm'] * bd['height_mm'] / 1e6 * 0.84, 2); est = ', area estimated as 0.84 x width x height'
        if area:
            print(f'carkit curve: fitting the drag to {target} km/h (frontal area {area} m2{est})')
            cd = fit_top_speed(R, s, T, pt, target, area)
            if cd:
                print(f'  cd = {cd:.2f}')
        else:
            print('carkit curve: the top speed needs [engine] frontal_area_m2, or [body] width_mm and height_mm')
    if not a.write:
        print('carkit curve: nothing written; add --write to put these in car.toml'); return
    f = R / 'car.toml'; txt = f.read_text(encoding='utf-8')
    txt = set_toml(txt, 'powertrain', 'curve', f'"{curve}"', 'carkit.py curve, from [engine]')
    txt = set_toml(txt, 'powertrain', 'max_rpm', pt['max_rpm'])
    if 'idle_rpm' in pt:
        txt = set_toml(txt, 'powertrain', 'idle_rpm', pt['idle_rpm'])
    if cd:
        txt = set_toml(txt, 'body', 'cd', f'{cd:.2f}', f'fitted by carkit.py curve: {target} km/h in GT3\'s top-speed test')
        txt = set_toml(txt, 'body', 'frontal_area_m2', area)
    tomllib.loads(txt)
    shutil.copy2(f, R / 'work/car.toml.before-curve'); f.write_text(txt, encoding='utf-8')
    print('carkit curve: written to car.toml (the old one: work/car.toml.before-curve). Run package and check next')


# ------------------------------------------------------------------------------------------------ check
def disc_tools(s):
    """gt3tool, gt4tool and the two disc images: [tools], else this machine's."""
    t = s.get('tools', {})
    # this machine's: the newest upstream nightly of each game, unpacked in test-builds/upstream-nightlies/<game>/ with a
    # `current` link to it (gh release download nightly -R matt-pulsipher/GT3-revisited / GT4-revisited)
    home = Path.home() / 'Projects/test-builds/upstream-nightlies'
    def tool(name, game):   # [tools] <name>, else $GT3TOOL / $GT4TOOL, else on the PATH, else this machine's nightly
        if name in t:
            return Path(t[name]).expanduser()
        if os.environ.get(name.upper()):
            return Path(os.environ[name.upper()]).expanduser()
        return Path(shutil.which(name) or home / f'{game}/current/bin/{name}{EXE}')
    gt3tool = tool('gt3tool', 'gt3r')
    ring_tool = Path.home() / 'Projects/test-builds/gt3r-test-mod-features/gt3r-test-mod-features-linux-x86_64/bin/gt3tool'
    needs_ring = {g: lamps_need_ring_build({**s.get('lamps', {}), **s.get(g, {}).get('lamps', {})}) for g in ('gt3r', 'gt4r')}
    if needs_ring['gt3r'] and 'gt3tool' not in t and not reads_rings(gt3tool) and ring_tool.exists():
        gt3tool = ring_tool  # the car's lamps use ring / glow: check with a build that reads them
    gt4tool = tool('gt4tool', 'gt4r')
    iso3 = Path(t.get('iso3', os.environ.get('GT3_ISO', Path.home() / 'Games/Gran Turismo 3 - A-Spec (USA) (v1.10)/Gran Turismo 3 - A-Spec (USA) (v1.10).iso'))).expanduser()
    iso4 = Path(t.get('iso4', os.environ.get('GT4_ISO', Path.home() / 'Downloads/Compressed/Gran Turismo 4 (USA, Canada) (v1.01).iso'))).expanduser()
    return dict(gt3tool=gt3tool, gt4tool=gt4tool, iso3=iso3, iso4=iso4), needs_ring


def cmd_check(a):
    R, s = load(a.project)
    T, needs_ring = disc_tools(s)
    gt3tool, gt4tool, iso3, iso4 = T['gt3tool'], T['gt4tool'], T['iso3'], T['iso4']
    ok = True
    for tool, iso, arg in ((gt3tool, iso3, R / 'gt3r' / s['project']['mod']), (gt4tool, iso4, R / 'gt4r')):
        if not tool.exists() or not iso.exists() or not arg.exists():
            print(f'carkit check: skipped {tool.name}: missing {", ".join(str(x) for x in (tool, iso, arg) if not x.exists())}'); ok = False; continue
        if needs_ring['gt3r' if tool == gt3tool else 'gt4r'] and not reads_rings(tool):
            print(f'carkit check: skipped {tool}: it predates ring / glow lamps, which this car uses (set [tools] {tool.name} to a newer build,'
                  f' or write that game\'s lamps without them in [[{"gt3r" if tool == gt3tool else "gt4r"}.lamps.*]])'); ok = False; continue
        print(f'carkit check: {tool.name} modcar', flush=True)
        r = run([tool, 'modcar', iso, arg], 600, capture_output=True, text=True)
        txt = r.stdout + r.stderr
        (R / 'work' / f'check-{tool.name}.log').write_text(txt, encoding='utf-8')
        print('\n'.join('  ' + l for l in txt.splitlines()[-40:]))
        if r.returncode != 0 or re.search(r'\b(error|fail)|not loaded', txt, re.I):
            ok = False
    print('carkit check:', 'OK' if ok else 'look at the output above')


def reads_rings(tool):
    """Whether a gt3tool / gt4tool build reads [lamps] ring and glow (GT3R ring-lamps, sxdot/GT3-revisited PR #705)."""
    try:
        return b'ring: needs faces' in Path(tool).read_bytes()
    except OSError:
        return False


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
    cv = sp.add_parser('curve'); cv.add_argument('project'); cv.add_argument('--write', action='store_true', help='put the results in car.toml')
    cv.add_argument('--gt4r-kmh', type=float, help='the top speed measured in GT4R: corrects [gt4r.body] cd')
    a = ap.parse_args()
    if a.cmd == 'all':
        a.no_render = False
    globals()['cmd_' + a.cmd](a)


if __name__ == '__main__':
    main()
