# Build the GT3R and GT4R mod folders and ZIPs from work/*.glb: python3 -I tools/package.py
from pathlib import Path
import shutil, zipfile

r = Path('/home/dylan/Projects/Ferrari-288-GTO')
LABEL, WHEEL, DONOR = 'ferrari_288_gto_84', 'gto_288_speedline', 'nsx_r_92'

def lamps(pts, faces, look, test=0.05):
    """Mirrored pairs (x > 0 given), each with a sight-test point a little ahead of its lens."""
    fz = float(faces.split()[2])
    out = []
    for x, y, z in pts:
        for s in (1, -1):
            out.append(f'{s * x:.3f} {y:.3f} {z:.3f} faces {faces} test {s * x:.3f} {y:.3f} {z + fz * test:.3f}{look}')
    return ', '.join(out)

# measured on the night body's lamp parts (tools/lamps.py), glTF frame: X, Y up, Z forward
POPUP = [(0.571, 0.497, 1.945)]                       # the raised pods' lenses
GRILLE = [(0.408, 0.350, 2.098), (0.579, 0.350, 2.077)]  # the four driving lamps in the grille
PARK = [(0.492, 0.452, 2.201)]                         # the white side lamps over the bumper
TAIL = [(0.513, 0.655, -1.966), (0.668, 0.655, -1.962)]  # four round lamps
head = (lamps(POPUP, '0 0 1', ' color 1 0.96 0.88 power 16 scale 0.8') + ', ' +
        lamps(GRILLE, '0 0 1', ' color 1 0.97 0.90 power 12 scale 0.5') + ', ' +
        lamps(PARK, '0 0 1', ' color 1 0.95 0.85 power 4 scale 0.25', 0.03))
tail = lamps(TAIL, '0 0 -1', ' color 1 0.03 0.01 power 4 scale 0.55', 0.03)
brake = lamps(TAIL, '0 0 -1', ' color 1 0.02 0.01 power 4 scale 0.7 fade 1', 0.03)

def car_ini(category):
    return f'''[car]
label = {LABEL}
name = 288 GTO
maker = Ferrari
year = 1984
price = 1200000
category = {category}
donor = {DONOR}
fit_body = no

[body]
; Ferrari 288 GTO: 2450 mm wheelbase, 4290 x 1910 x 1120 mm, tracks measured on the model.
weight_kg = 1270
front_weight_pct = 44
length_mm = 4290
width_mm = 1910
height_mm = 1120
wheelbase_mm = 2450
front_track_mm = 1560
rear_track_mm = 1560
ride_height_mm = 100
cd = 0.34
frontal_area_m2 = 1.80

[powertrain]
; The 2.855 litre twin-turbo V8 (F114B) at its rating: 400 PS at 7000 rpm, 496 Nm at 3800. Not a dyno curve.
curve = 1000:170 2000:290 3000:430 3800:496 4500:490 5500:462 6500:428 7000:407 7500:360
max_rpm = 7800
aspiration = Turbo

[drivetrain]
; Five-speed manual, geared for about 304 km/h at 7000 rpm in fifth. Ratios approximate.
drive = MR
gears = 2.93 1.95 1.42 1.12 0.92
final_drive = 3.17

[tires]
front = 225/55R16
rear = 265/50R16

[model]
; the pop-up headlamps: shut in the menus and by day, raised for evening and night races
file = models/gto_288.glb
eve = models/gto_288_night.glb
night = models/gto_288_night.glb
wheel = {WHEEL}
lower_mm = 0

[lamps]
; measured on the model's lamp parts, glTF frame: the raised pop-ups, the four grille driving lamps and the side lamps (head);
; the four round rear lamps (tail, and brake). Indicators and reversing lamps have no trigger in this format: unlit.
head = {head}
tail = {tail}
brake = {brake}

[paints]
Rosso Corsa = #B3121A
Nero = #0F1012
Bianco = #E9E8E2
Giallo Modena = #E8B400
Argento = #A9ACAF

[dealer]
for_sale = yes
'''

credit = '''Ferrari 288 GTO (1984) - GT3R / GT4R conversion
Converted and uploaded by sxdot (https://gtmods.site).
Licence: You can do whatever the hell you want with this mod.

Credits: the 3D model is by an unknown author. It came as an OBJ exported from Roblox
Studio ("ferrari 288 gto") with no author or licence named; if you know who made it,
tell sxdot so they can be credited. Ferrari and 288 GTO are Ferrari S.p.A.'s trademarks;
this is a fan-made mod, not affiliated with or endorsed by Ferrari.

Changes made for this conversion: aligned and scaled to the 288 GTO's 2450 mm wheelbase;
parts given game material roles; the source textures (64-512 px) cleaned and upscaled
to 1024 px PNGs; 2048x2048 paint shading baked for the body and 1024 for the headlamp
pods; the pop-up headlamps raised about their hinges for a night body; one rim
separated as a wheel; game configuration and measured lamp positions added.

The pop-up headlamps are shut in the menus and in daytime races, and raised at evening
and night races.

Install each folder containing mod.ini under the game's mods directory.
GT4R needs BOTH ferrari_288_gto and ferrari_288_gto_wheels enabled.
The car's default wheel is gto_288_speedline: the model's own rim, not a disc wheel.
The games supply the tyres and animate the four rims.

Mechanical values use the 288 GTO's published rating (400 PS, 496 Nm, 1270 kg at the kerb); the sound
and unlisted mechanics come from the game's NSX Type R donor.
'''

def modini(name):
    return (f'[mod]\nname = {name}\nversion = 1.0\n'
            'author = sxdot (conversion); model by an unknown author (Roblox)\n'
            'description = Ferrari 288 GTO (1984) with pop-up headlamps that rise at night. See README.txt.\npriority = 10\n')

out = {}
for game, category in (('gt3r', 'production'), ('gt4r', 'normal')):
    p = r / game / 'ferrari_288_gto'
    wp = p if game == 'gt3r' else r / game / 'ferrari_288_gto_wheels'
    if (r / game).exists():
        shutil.rmtree(r / game)
    for d in (p / 'models', p / 'cars', wp / 'models', wp / 'wheels'):
        d.mkdir(parents=True, exist_ok=True)
    for f in ('gto_288.glb', 'gto_288_night.glb'):
        shutil.copy2(r / 'work' / f, p / 'models' / f)
    shutil.copy2(r / 'work/gto_288_rim.glb', wp / 'models/gto_288_rim.glb')
    (p / f'cars/{LABEL}.ini').write_text(car_ini(category))
    if game == 'gt3r':  # GT3 has no Ferrari dealer: the maker and its dealer come with the mod (as the F40 mod's)
        (p / 'makers').mkdir(exist_ok=True)
        (p / 'makers/ferrari.ini').write_text('[maker]\nname = Ferrari\nregion = it\ndescription = Ferrari cars from Maranello, Italy.\n')
    (wp / f'wheels/{WHEEL}.ini').write_text(
        f'[wheel]\nlabel = {WHEEL}\nbrand = Speedline\nmodel = models/gto_288_rim.glb\nfor_sale = no\n')
    (p / 'mod.ini').write_text(modini('Ferrari 288 GTO 1984'))
    if wp != p:
        (wp / 'mod.ini').write_text(modini('Ferrari 288 GTO rims'))
    for q in {p, wp}:
        (q / 'README.txt').write_text(credit)
    out[game] = [p, wp] if wp != p else [p]
(r / 'README.txt').write_text(credit)
(r / 'dist').mkdir(exist_ok=True)
for game, folders in out.items():
    z = r / 'dist' / f'Ferrari_288_GTO_1984_{game.upper()}.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in folders:
            for path in sorted(f.rglob('*')):
                if path.is_file():
                    zf.write(path, path.relative_to(r / game))
    print(z, z.stat().st_size)

# the in-game pictures (tools/shots.sh final) beside the ZIPs, for the website
pick = ['gt3r-day-front', 'gt3r-day-rear', 'gt3r-night-front', 'gt3r-night-side', 'gt3r-studio-front-cutout',
        'gt3r-studio-rear-cutout', 'gt3r-studio-side-cutout', 'gt4r-day-front', 'gt4r-day-rear', 'gt4r-night-front',
        'gt4r-night-headon', 'gt4r-night-brake']
w = r / 'dist/website-previews'
if w.exists():
    shutil.rmtree(w)
w.mkdir()
for n in pick:
    src = r / 'previews' / f'final-{n}.png'
    if src.exists():
        shutil.copy2(src, w / f'ferrari-288-gto-{n}.png')
print(w, len(list(w.iterdir())), 'pictures')
