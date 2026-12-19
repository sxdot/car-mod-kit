#!/usr/bin/env python3
"""torquecurve: engine curves for mod cars from real figures. `carkit.py curve` uses it; it also runs on its own:

    torquecurve.py make  --ps 770@8500 --nm 690@5500 --redline 8600 [--idle 850] [--like gt4:vanquish_04 | --shape na]
    torquecurve.py scale --like gt3:diablo_gt_00 --nm 690        a real engine's curve, scaled to a new peak torque
    torquecurve.py power "2000:190 4000:420 8500:759" [--unit hp|ps|kw]   a dyno's power curve as torque
    torquecurve.py stats "1000:420 5500:690 8500:636"            the peaks the games would show

Curves are text as [powertrain] curve takes them: rpm:Nm. The unit factors, the scaler, the power-to-torque step, the
peak read-out and the games' limits follow Silentwarior112's Gran Turismo 3 / 4 Torque Curve tools
(https://github.com/Silentwarior112/GT-TorqueCurveTool). `make` and the top speed are carkit's own.
A --like engine is read from the player's own disc with gt3tool / gt4tool: no game data comes with the kit.
"""
import argparse, math, os, re, subprocess, sys
from pathlib import Path

# the calculators' constants; a game torque unit is 0.01 kgf.m ("kgf/cm" there)
UNITS_PER_NM = 10.19716213
HP_PER_UNIT_RPM = 1.37651035612112e-5
FTLB_PER_UNIT = 0.0723301358
PS_PER_HP = 1.01387
TO_HP = {'hp': 1.0, 'ps': 0.9863200706, 'kw': 1.3410220888}
LIMITS = {'gt3r': dict(points=16, rpm=17400), 'gt4r': dict(points=24, rpm=25500)}
MAX_POINTS = 16   # GT3 Revisited's, so that one curve serves both games
MAX_UNITS = 65534

# share of the peak torque at shares of the torque peak's rpm: the usual shape of road and race engines of each kind
SHAPES = {
    'na':           [(.2, .714), (.3, .751), (.4, .793), (.5, .838), (.6, .872), (.7, .899), (.8, .942), (.9, .977), (1, 1)],
    'turbo':        [(.2, .400), (.3, .496), (.4, .571), (.5, .663), (.6, .763), (.7, .858), (.8, .938), (.9, .984), (1, 1)],
    'supercharged': [(.2, .650), (.3, .716), (.4, .753), (.5, .811), (.6, .857), (.7, .900), (.8, .940), (.9, .978), (1, 1)],
}


class CurveError(ValueError):
    pass


def nm_of_ps(ps, rpm):
    return ps * 735.49875 / (rpm * 2 * math.pi / 60)


def ps_of_nm(nm, rpm):
    return nm * rpm * 2 * math.pi / 60 / 735.49875


def parse(text):
    try:
        pts = sorted((float(a), float(b)) for a, b in (p.split(':') for p in text.replace(',', ' ').split()))
    except ValueError:
        raise CurveError(f'not a curve: "{text}" (rpm:value pairs)')
    if len(pts) < 2:
        raise CurveError('a curve needs two points or more')
    return pts


def text(pts):
    return ' '.join(f'{r:.0f}:{round(t, 1):g}' for r, t in pts)   # tenths: a whole Nm is up to 1 PS at the top


def interp(pts, x):
    """Straight lines between the points, as the games read them; past an end, the end's own value."""
    if x <= pts[0][0]:
        return pts[0][1]
    for (a, ta), (b, tb) in zip(pts, pts[1:]):
        if x <= b:
            return ta + (tb - ta) * (x - a) / (b - a)
    return pts[-1][1]


def from_power(pts, unit='hp'):
    """The calculators' power curve to torque curve converter."""
    return [(r, p * TO_HP[unit] / r / HP_PER_UNIT_RPM / UNITS_PER_NM) for r, p in pts]


def scale(pts, peak_nm):
    """The calculators' torque curve scaler: the whole curve by desired peak / original peak."""
    k = peak_nm / max(t for _, t in pts)
    return [(r, t * k) for r, t in pts]


def stats(pts):
    """The display stats, as the calculators derive them from the curve's points."""
    u = [(r, t * UNITS_PER_NM) for r, t in pts]
    tr, tq = max(u, key=lambda p: p[1])
    pr, pq = max(u, key=lambda p: p[0] * p[1])
    hp = pr * pq * HP_PER_UNIT_RPM
    return dict(hp=hp, ps=hp * PS_PER_HP, power_rpm=pr, nm=tq / UNITS_PER_NM, ftlb=tq * FTLB_PER_UNIT, kgfm=tq / 100, torque_rpm=tr)


def problems(pts, redline, game):
    L, out = LIMITS[game], []
    if len(pts) > L['points']:
        out.append(f'{len(pts)} points, the game reads {L["points"]}')
    if max(pts[-1][0], redline) > L['rpm']:
        out.append(f'{max(pts[-1][0], redline):.0f} rpm, the most is {L["rpm"]}')
    if max(t for _, t in pts) * UNITS_PER_NM > MAX_UNITS:
        out.append('the torque is past the most the game stores')
    if any(round(a[0] / 100) == round(b[0] / 100) for a, b in zip(pts, pts[1:])):
        out.append('two points within 100 rpm: the game keeps rpm in hundreds')
    return out


def make(ps, ps_rpm, nm, nm_rpm, redline, shape, plateau_to=None):
    """A curve through both published peaks.
    Up to the torque peak: `shape`, (share of the peak's rpm, share of the peak torque) points.
    Past it (or past the plateau's end, for a turbo's flat top): peak - drop x^n, with n set so that power peaks exactly
    at ps_rpm; the same law goes on to the redline, so power falls off past its peak."""
    flat = plateau_to or nm_rpm
    t_p = nm_of_ps(ps, ps_rpm)
    if t_p > nm * 1.005:
        raise CurveError(f'{ps:g} PS at {ps_rpm:g} rpm needs {t_p:.0f} Nm there, more than the {nm:g} Nm peak: check the figures')
    if redline < max(ps_rpm, flat):
        raise CurveError('the redline is below a peak')
    notes = []
    drop = nm - t_p
    if ps_rpm <= flat or drop < 0.5:
        n = None   # power still rises to its peak on flat torque: hold it, then fall
        hold = max(ps_rpm, flat)
    else:
        n = t_p / ps_rpm * (ps_rpm - flat) / drop
        if n < 1:
            notes.append('the torque falls so far between the peaks that power peaks before its published rpm: check the figures')
            n = 1.0

    def at(r):
        if r < nm_rpm:
            return nm * interp(shape, r / nm_rpm)
        if r <= flat:
            return nm
        if n is None:
            return nm if r <= hold else nm * (hold / r) ** 2
        return max(0.0, nm - drop * ((r - flat) / (ps_rpm - flat)) ** n)
    keep = {round(x / 100) * 100 for x in (nm_rpm, flat, ps_rpm, redline)}
    last = math.ceil(redline / 100) * 100 + 100   # one point past the limiter, so the curve does not end on it
    step = 500
    while True:
        # grid points, less those crowding a kept one; 100 rpm is the games' step
        grid = [r for r in range(1000, last, step) if all(abs(r - k) > step * 0.35 or r == k for k in keep)]
        rs = sorted(set(grid) | keep | {1000, last})
        if len(rs) <= MAX_POINTS:
            break
        # thin the low end first: the shape matters most from the torque peak up
        low = [r for r in rs if 1000 < r < nm_rpm and r not in keep]
        while len(rs) > MAX_POINTS and len(low) > 3:
            r = low.pop(1 if len(low) > 4 else 0); rs.remove(r)
            low = low[1:] + low[:1]
        if len(rs) <= MAX_POINTS:
            break
        step += 100
    return [(float(r), at(r)) for r in rs], notes


# ------------------------------------------------------------------------------------------ engines from the discs
def disc_curve(ref, gt3tool='gt3tool', gt4tool='gt4tool', iso3=None, iso4=None):
    """An engine's curve from the player's disc: 'gt3:<car label>' or 'gt4:<car label>' -> [(rpm, Nm)]."""
    game, _, label = ref.partition(':')
    if game not in ('gt3', 'gt4') or not re.fullmatch(r'[a-z0-9_]+', label):
        raise CurveError(f'like = "{ref}": write gt3:<car label> or gt4:<car label>')
    iso = iso3 if game == 'gt3' else iso4
    if not iso or not Path(iso).exists():
        raise CurveError(f'like = "{ref}": the {game.upper()} disc image is missing ({iso})')
    cmd = [str(gt3tool), 'car', str(iso), label] if game == 'gt3' else [str(gt4tool), 'cardb', str(iso), label, 'curve']
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    out = r.stdout + r.stderr
    if game == 'gt3':   # Curve    1000:30.1 ... (kgf.m)
        m = re.search(r'^Curve\s+(.+)$', out, re.M)
        pts = [(a, b * 100 / UNITS_PER_NM) for a, b in parse(m[1])] if m else []
    else:               #    1500 rpm     50.6   177.21  (HP, ft.lb)
        pts = [(float(a), float(b) / FTLB_PER_UNIT / UNITS_PER_NM) for a, b in re.findall(r'^\s*(\d+) rpm\s+[\d.]+\s+([\d.]+)\s*$', out, re.M)]
    if len(pts) < 3:
        raise CurveError(f'like = "{ref}": no curve for that car ({out.strip().splitlines()[-1] if out.strip() else "no output"})')
    return pts


def shape_of(pts):
    """The rise of a curve up to its torque peak, as shares of that peak."""
    r, t = max(pts, key=lambda p: p[1])
    return [(a / r, b / t) for a, b in pts if a <= r]


# ------------------------------------------------------------------------------------------ gears and top speed
def tyre_radius(size):
    w, a, d = (float(x) for x in re.fullmatch(r'\s*(\d+)/(\d+)\s*Z?R\s*(\d+)\s*', size).groups())
    return (d * 25.4 / 2 + w * a / 100) / 1000


def gear_table(pts, gears, final, radius, redline, kmh):
    """Each gear at that speed: (ratio, its speed at the redline, rpm at kmh, engine PS there or None past the redline)."""
    out = []
    for g in gears:
        per = 1 / (g * final) * 2 * math.pi * radius * 60 / 1000   # km/h per rpm
        rpm = kmh / per
        out.append((g, redline * per, rpm, ps_of_nm(interp(pts, rpm), rpm) if rpm <= redline else None))
    return out


def report(pts):
    s = stats(pts)
    return f"{s['ps']:.0f} PS ({s['hp']:.0f} HP) @ {s['power_rpm']:.0f} rpm, {s['nm']:.0f} Nm ({s['ftlb']:.0f} ft.lb, {s['kgfm']:.1f} kgf.m) @ {s['torque_rpm']:.0f} rpm"


def default_tools():
    h = Path.home()
    return dict(gt3tool=os.environ.get('GT3TOOL', 'gt3tool'), gt4tool=os.environ.get('GT4TOOL', 'gt4tool'),
                iso3=os.environ.get('GT3_ISO', h / 'Games/Gran Turismo 3 - A-Spec (USA) (v1.10)/Gran Turismo 3 - A-Spec (USA) (v1.10).iso'),
                iso4=os.environ.get('GT4_ISO', h / 'Downloads/Compressed/Gran Turismo 4 (USA, Canada) (v1.01).iso'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    at = lambda s: tuple(float(x) for x in s.split('@'))
    m = sp.add_parser('make'); m.add_argument('--ps', type=at, required=True); m.add_argument('--nm', type=at, required=True)
    m.add_argument('--redline', type=float, required=True); m.add_argument('--like'); m.add_argument('--shape', choices=SHAPES, default='na')
    m.add_argument('--plateau-to', type=float, help="the last rpm of a turbo engine's flat torque")
    s = sp.add_parser('scale'); s.add_argument('--like', required=True); s.add_argument('--nm', type=float, required=True)
    p = sp.add_parser('power'); p.add_argument('curve'); p.add_argument('--unit', choices=TO_HP, default='hp')
    t = sp.add_parser('stats'); t.add_argument('curve')
    a = ap.parse_args()
    try:
        if a.cmd == 'make':
            shape = shape_of(disc_curve(a.like, **default_tools())) if a.like else SHAPES[a.shape]
            pts, notes = make(*a.ps, *a.nm, a.redline, shape, a.plateau_to)
            for n in notes:
                print('NOTE:', n)
        elif a.cmd == 'scale':
            pts = scale(disc_curve(a.like, **default_tools()), a.nm)
        else:
            pts = parse(a.curve) if a.cmd == 'stats' else from_power(parse(a.curve), a.unit)
        print(text(pts)); print(report(pts))
        for g in LIMITS:
            for q in problems(pts, pts[-1][0], g):
                print(f'{g}: {q}')
    except CurveError as e:
        sys.exit(f'torquecurve: {e}')


if __name__ == '__main__':
    main()
