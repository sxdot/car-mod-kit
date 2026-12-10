# What the build process does, script by script

The [README](../README.md) and [AGENT_PROMPT.md](../AGENT_PROMPT.md) say *what* to do. This page records *how* the
reference scripts in [`reference/ferrari-288-gto/`](../reference/ferrari-288-gto) actually do it: every
measurement, number and file they produce, so you can adapt them to another model without reverse-engineering them.

The project folder each script expects:

```
<Maker-Model-Year>/
  references/source/   the downloaded model, untouched (untrusted data: run Python on it with -I)
  tools/               the scripts below, edited for this car
  work/                intermediate files: imported.blend, inspection.json, *.glb, conversion.json, test data dirs, logs
  textures/            the game PNGs (textures.py, and the AO bakes from prepare.py)
  previews/            raw screenshots from shots.sh
  gt3r/  gt4r/         the mod folders package.py builds (deleted and rebuilt every run)
  dist/                the ZIPs and dist/website-previews/
```

Every script is **rerunnable from scratch**: each starts from the previous step's file, never from its own output,
so a change anywhere means rerunning from that step down.

| Order | Script | Reads | Writes |
|---|---|---|---|
| 1 | `inspect.py` (Blender) | `references/source/*` | `work/imported.blend`, `work/inspection.json` |
| 2 | `textures.py` (Python) | source textures | `textures/*.png` |
| 3 | `prepare.py` (Blender) | `work/imported.blend`, `textures/` | `work/<car>.glb`, `<car>_night.glb`, `<car>_rim.glb`, `work/conversion.json`, `textures/<car>_paint*.png`, `<Car>.blend` |
| 4 | `lamps.py` (Python) | an exported `.glb` | lamp positions on stdout |
| 5 | `package.py` (Python) | `work/*.glb`, the lamp numbers, the specs | `gt3r/`, `gt4r/`, `dist/*.zip`, `dist/website-previews/` |
| 6 | `shots.sh` | `gt3r/`, `gt4r/`, both games' builds and discs | `previews/<tag>-*.png`, `work/<tag>-*.log` |
| 7 | `upload.sh` | `dist/` | the mods on gtmods.site |

---

## 1. `inspect.py`: import once, list everything

```bash
nice -n 19 ionice -c 3 blender -b -t 4 --python tools/inspect.py
```

- Starts from factory settings (no user add-ons or startup file), imports the source. For OBJ it uses
  `use_split_groups=True` so each OBJ group becomes its own object: that is what lets later steps find
  `Wheeltire1..4`, the headlamp pods and so on **by object name**.
- For every mesh object it records: name, world-space bounding box (`lo`, `hi`), face count, material names and
  number of UV sets. For every material: base colour, alpha, and the image textures it uses.
- Saves `work/inspection.json` (read this to plan the material table and find the tyres) and
  `work/imported.blend`, which is the **only** input of `prepare.py`. The source file is never imported again.

What to look for in `inspection.json`: the four tyre objects (they give scale and origin), parts that should
move (pop-up pods, doors you'd rather drop), see-through parts (alpha < 1), how many textures exist and how
small they are, and texture names that betray a ripped game model (see the README's licence section).

## 2. `textures.py`: source textures to game PNGs

```bash
python3 -I tools/textures.py
```

Source textures from free models are often tiny (64-512 px) with transparent texels. For each one:

1. **Edge fill (dilation).** Texels with alpha < 128 take the average colour of their opaque neighbours, grown
   outwards one ring at a time (up to 64 rings). Without this, the magenta/black colour hidden under transparent
   texels bleeds into cut-out edges once the texture is filtered or upscaled.
2. **Lanczos upscale** to 1024 px (512 for low-detail cloth), then a light **unsharp mask** (radius 1.5, 40 %,
   threshold 2) to undo the softness.
3. **Lens copies.** Glass lenses reuse the lamp texture with its alpha multiplied (0.75-0.80), reproducing the
   source's opacity (`map_d` × `d` in the OBJ's MTL). They become separate files, so the lamp body stays opaque
   while the lens over it is see-through.
4. Saved as optimised **PNG** (the games show JPEG textures white).

## 3. `prepare.py`: the conversion

```bash
nice -n 19 ionice -c 3 blender -b -t 4 --python tools/prepare.py
```

### 3a. Scale, orientation and origin, all from the tyres

- Takes the bounding box of each of the four tyres; the box centres are the **hubs**.
- Front axle = mean of the front hubs, rear axle = mean of the rear hubs (in Blender's Y), centre line = mean
  hub X, **ground = the lowest point of any tyre**.
- `scale = real wheelbase / measured wheelbase`. The real wheelbase (metres) is the one number you must look up.
- One matrix does it all: translate so the mid-wheelbase point on the ground is the origin, rotate 180° about Z
  (this model's nose pointed +Y; the games want it at -Y in Blender, which becomes +Z in glTF), then scale.
  The transform is **applied to the mesh data** of every object and their matrices reset to identity, so the
  export has no object transforms left.
- Also measured, and saved in `work/conversion.json` for the car file: front and rear track (hub X distance),
  tyre radius, hub height, body bounds, triangle counts and the final material list.
- Tyres, and every rim except the one to keep, are deleted. Empty objects and non-mesh objects are deleted.

### 3b. Materials

- A `LOOK` table gives each **new** material: optional texture, base colour (linear RGBA), alpha mode,
  metallic, roughness. `new_name()` maps every source material (and, where one source material is used for two
  roles, the object name) to one of those names.
- The names follow the loader's word rules (see the README table), in *the order the loader checks them*:
  `paint_*`, `window_*`, `metal_*`, `brake_tail_*`, `head_*`, everything else `trim_*`. `brake_tail_lamp` is a
  brake/tail lamp because `brake` is checked before `head`/`lamp`. `trim_*` contains none of the words.
- Alpha modes:
  - `CLIP` → glTF **MASK**: the texture alpha goes through a Math **ROUND** node, which Blender's exporter turns
    into `alphaMode: MASK`, cutoff 0.5 (decals, gauges, grilles, reflectors).
  - `TEX` → glTF **BLEND** from the texture's alpha (lenses).
  - `CONST` → glTF **BLEND** with a constant alpha (windows: 0.30-0.40 tinted, 0.10 clear).
- Every material is built fresh: Principled BSDF → Output, nothing else, so the exporter writes plain
  `pbrMetallicRoughness`.

### 3c. Grouping

Objects are joined into a few meshes by role: `shell_paint`, `shell_rest`, `shell_glass`, each pod split the
same way (`pod_l_paint`, ...), and `rim`. Fewer objects make the UV packing and baking simpler and the glb
smaller; glass is kept apart so the bake can hide it.

### 3d. The rim

- The kept rim's centre is the middle of its bounding box in Y/Z; its radius is the largest distance of any
  vertex from that centre.
- It is moved so the centre is on the axle line and its **outer face** (largest X) is at x = 0, then scaled by
  `1 / radius`: 1 unit = rim radius, axle along X, face at x = 0 looking +X, as the games require.
- It goes into its own Blender scene so it exports alone. `rim_radius_m` is saved in `conversion.json`.

### 3e. Pop-up headlamps (the night body)

Only for cars with pop-ups or covered lamps:

- For each side, the pod's lens vertices are fitted with a plane (**SVD**: the smallest singular vector is the
  lens normal), flipped to point outwards.
- The raise angle is the angle between that normal and straight ahead; the **hinge** is the top rear edge of the
  pod (the highest vertices' rearmost Y).
- Each pod part is *copied* (sharing its mesh, so one UV layout and one bake serve both) and rotated about the
  hinge. The script prints the raised lens normal: it should be close to (0, -1, 0) in Blender, i.e. facing
  straight forward.
- Day body = shell + shut pods; night body = shell + raised pods.

### 3f. Paint UVs and the ambient-occlusion bake

A flat-colour paint has no shading of its own, so the car looks like plastic. The game multiplies the paint
material's texture into the dealer colour, so a **grey AO texture** gives it panel-gap and arch shading in every
colour:

- The paint meshes get a single new UV set (`smart_project`, 60°, margin 0.003, then `pack_islands`).
- Cycles on CPU, `threads_mode='FIXED'`, `threads = 4`, 64 samples, a white world, AO distance **0.30 m**.
- Hidden during the bake: glass, and the other pod state (raised pods when baking the body, shut pods when
  baking the pods), so a pod never shadows the body it isn't on.
- Bake to a float, non-colour image, then `shade = 0.30 + 0.70 × AO^1.6`: never darker than 30 %, and contrast
  pushed into the creases. Converted to sRGB and saved as an 8-bit grey PNG (`2048` for the body, `1024` for the
  pods), then wired into the paint material's Base Color.

### 3g. Export

- All images are set to PNG and **packed**, so they are embedded in the glb.
- `export_scene.gltf(export_format='GLB', export_yup=True, use_selection=True, export_apply=True,
  export_image_format='AUTO')`: Y up, modifiers applied, PNG sources kept PNG.
- Three files: `<car>.glb` (day), `<car>_night.glb`, `<car>_rim.glb`. The whole scene is also saved compressed as
  `<Car>.blend` for later fixes, and `conversion.json` written.
- Ends with `os._exit(0)` so background Blender quits immediately.

## 4. `lamps.py`: measure the lamps

```bash
python3 -I tools/lamps.py work/gto_288_night.glb head_lamp head_lamp_grille brake_tail_lamp
```

A dependency-free glb reader (header, JSON chunk, BIN chunk, accessors). For each primitive whose material is in
the list it welds vertices by position, finds the **connected pieces** of triangles (union-find), and prints the
largest 14 pieces with area, triangle count and X/Y/Z range, **already in the glTF frame** the `[lamps]` section
uses (X, Y up, Z forward). Each lamp lens is one piece: its centre is the lamp's point. Measure on the **night**
body for pop-ups, so the head glows sit on the raised lenses.

## 5. `package.py`: car files, folders and ZIPs

### 5a. Lamp strings

`lamps(points, faces, look, test)` takes the **left-hand** (x > 0) points only and writes each as a mirrored pair
(`+x` and `-x`), with:

- `faces 0 0 1` (head, forward) or `0 0 -1` (tail/brake, backward);
- `test x y z+Δ`: the sight-test point **3-5 cm in front of the lens**, so the lamp isn't hidden by its own glass;
- the look: `color r g b`, `power` (beam narrowness, 0-32), `scale`, and `fade 1` for brake lamps.

The values used, a good starting point for any car:

| Lamp | color | power | scale |
|---|---|---|---|
| main headlamp | `1 0.96 0.88` | 16 | 0.8 |
| driving / fog lamp | `1 0.97 0.90` | 12 | 0.5 |
| side / parking lamp | `1 0.95 0.85` | 4 | 0.25 |
| tail | `1 0.03 0.01` | 4 | 0.55 |
| brake | `1 0.02 0.01` | 4 | 0.7, `fade 1` |

Every lamp gives `faces`, `color` and `power`, so it takes nothing from the donor's lamps. Indicators and
reversing lamps have no trigger in the format and stay unlit.

### 5b. The specs

The car file's numbers come from published figures, with a `;` comment saying where each came from:

- `[body]`: kerb weight, weight distribution, length/width/height, wheelbase, `cd`, frontal area. Tracks come
  from `conversion.json` when the published figure is missing.
- `[powertrain] curve`: a torque curve **built from the rating**, peak torque at its rpm, power at its rpm
  (`Nm = kW × 9549 / rpm`), falling off after. Say in the comment that it is not a dyno curve. `max_rpm`
  a little above the power peak; `aspiration`.
- `[drivetrain]`: layout, gear ratios and final drive (published, or chosen to give the published top speed at
  the power peak in top gear).
- `[tires]`: the real sizes, front and rear.
- `[paints]`: the maker's real colour names with hex values, in the order the menus should list them.
- `price` in credits, written as a US/EU player should pay it.

### 5c. The folders and ZIPs

For each game, the script deletes and rebuilds `gt3r/` or `gt4r/`, then writes:

- `<mod>/models/` the day and night bodies; `<mod>/cars/<label>.ini`; `<mod>/mod.ini`
  (`priority = 10`, `author` with the model's credit); `<mod>/README.txt` (credits, licence, changes made,
  trademark note, which folders to enable).
- The rim (`models/<car>_rim.glb` + `wheels/<wheel>.ini` with `for_sale = no`): in the car's own folder for GT3R,
  in a separate `<mod>_wheels` folder with its own `mod.ini` for GT4R.
- `makers/<maker>.ini` when the disc has no dealer for the maker.

ZIP paths are relative to `gt3r/` or `gt4r/`, so each ZIP contains the mod folder(s) **at its top level**: that
is what GT Mod Manager and the game's *Install a mod* expect. The GT4R ZIP holds both folders.

Finally it copies the chosen `previews/final-*.png` screenshots to `dist/website-previews/<slug>-*.png`.

## 6. `shots.sh`: screenshots without driving

```bash
tools/shots.sh final
```

- Copies the fresh mod folders into **private data dirs** (`work/test-gt3r/mods`, `work/test-gt4r/mods`) and
  writes a `config.ini` there naming the disc, so your own saves and settings are never touched.
- `SDL_AUDIODRIVER=dummy`; every run `nice -n 19 ionice -c 3 timeout 180`, one at a time.
- **GT3R studio viewer**: `GT3R_VIEWER="find=mod:<label>,clean=1,key=1,yaw=..,pitch=..,zoom=..,spin=0"`
  (`clean=1` no UI, `key=1` flat magenta background), `GT3R_VIEWER_PAINT=0`, `GT3R_SHOT_FRAME=90`,
  `--screen cars --shot out.png`.
- **GT3R race**: `GT3R_RACE="course=trialmt|route5,car=<label>,cam=4,oyaw=..,opitch=..,odist=..,hud=0,paint=0"`
  (`cam=4` the orbit camera; Route 5 is a night course), `GT3R_SHOT_FRAME=200`.
- **GT4R race**: `GT4R_RACE="course=..,car=<label>,cars=1,paint=0,view=chase,start=none,hud=0,eye=ex:ey:ez:tx:ty:tz"`
  (`eye` = camera position then target, in course coordinates), `--shot-frame N`, and
  `--keys "wait60,brake=1"` to hold the brake for the brake-lamp shot.
- Greps the logs for the car, `[lamps]`, errors and warnings.
- **Key-out**: the studio shots' magenta is made transparent; edge pixels blended with magenta are made grey and
  half-transparent; magenta seen through the windows is replaced by a neutral grey; the result is cropped round
  the car with a 16 px margin (`*-cutout.png`). Use cut-outs for READMEs, not for the site's picture (the site
  converts to JPEG, which has no transparency).

## 7. Upload

`upload.sh` calls [`gtmods_upload.py`](../gtmods_upload.py) twice, same slug, once per game, each with its own
picture and a description that says which folders to enable. See the README's upload section.

---

## Checklist of things that go wrong silently

- A material name containing a loader word by accident (`trim_underbody` → paint).
- JPEG or external textures (white surfaces): check the glb has `image/png` entries only.
- The rim exported with its tyre, or with its face at x ≠ 0 (the rim sits inside or outside the tyre).
- Lamps measured on the day body of a pop-up car (glows inside the bonnet at night).
- A `test` point inside the lens (glow never visible).
- A category word the other game doesn't know: see [GT3R_VS_GT4R.md](GT3R_VS_GT4R.md).
