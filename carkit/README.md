# carkit: a car mod from one `car.toml`

`carkit.py` runs the kit's whole process (see `../docs/BUILD_PROCESS.md`) from one project file. It's built for an AI
agent to run step by step: each step prints what to check and writes JSON and pictures to look at. It replaces copying
and editing the Ferrari's scripts by hand.

Needs: Blender 4.x/5.x on `PATH` (or `BLENDER=`), Python 3.11+ with Pillow and NumPy. Every Blender job runs at
`nice 19` / `ionice idle` with 4 threads, one at a time.

```bash
K=~/Projects/car-mod-kit/carkit/carkit.py
python3 -I $K init     ~/Projects/Maker-Model-Year --source ~/Downloads/model.glb --name "Maker Model 1999"
python3 -I $K inspect  ~/Projects/Maker-Model-Year
python3 -I $K prepare  ~/Projects/Maker-Model-Year
python3 -I $K lamps    ~/Projects/Maker-Model-Year
python3 -I $K pictures ~/Projects/Maker-Model-Year   # --no-render to remake them from the last renders
python3 -I $K package  ~/Projects/Maker-Model-Year
python3 -I $K check    ~/Projects/Maker-Model-Year
```

## The loop for an agent

1. **init** copies the source model into `references/` and writes a `car.toml` template. Copy the whole model folder
   (OBJ + MTL + textures) into `references/` first when the model has side files.
2. **inspect** lists every object, material and texture (`work/inspection.json`) and renders `work/inspect/views.png`
   (top, from -Y, from +Y, from +X). Use the pictures to set `[source] front` (the side the nose points to). Check
   the licence (`asset` for glTF) and stop if the model looks ripped from a game.
3. Fill in `car.toml`:
   - `[source]`: `front`, `wheelbase_m`; `[source.parts]` regexes for the tyres, the wheels (removed) and the rim parts
     (the front-left rim is cut out by its geometry).
   - `[[materials]]`: rules matched against `object/material` (`rim/material` for the rim). First match wins. The
     **name** gives the role (paint/body, glass/window, chrome/metal, brake/tail, head/lamp/light, else plain), so
     never use those words by accident. Optional overrides: `color`, `alpha` (`"mask"`, `"texture"`, `"opaque"` or a
     number), `metallic`, `roughness`, `texture`. A catch-all `match = ".*"` at the end keeps nothing unmatched.
   - `[night]` / `[[night.rotate]]` for pop-up headlamps: objects, a hinge point and an angle (glTF frame).
   - the car file's sections (`[car]`, `[body]`, `[powertrain]`, `[drivetrain]`, `[tires]`, `[paints]`, `[dealer]`
     and any other) go into `cars/<label>.ini` unchanged; `[gt3r.car]` / `[gt4r.car]` give each game its category and
     donor.
   - `[maker]` (`gt3r = true` when GT3 has no dealer for the maker), `[wheel]`, `[credits]`, `[pictures]`.
     `[credits] files = ["references/site_readme.txt"]` copies files that must travel with the model (a model site's
     own readme) into every mod folder.
4. **prepare** converts the model: body, night body (when parts rotate) and rim glb files in `work/`, PNG textures,
   the AO paint bake. Read its output. `problems` must be empty and every material's role right. The car's length,
   width and height are checked against `[body]` (more than 4% off: wrong wheelbase or wrong regexes).
5. **lamps** lists the lamp pieces on the body (glTF frame) and suggests `[[lamps.head]]`, `[[lamps.tail]]` and
   `[[lamps.brake]]` blocks. Paste them into `car.toml` and trim them (left side only; `mirror = true` is the default).
   `raw = "..."` takes a ready-made lamp string.
6. **pictures** renders the car with its own rims (Cycles, 4 threads, about 3 minutes) and makes:

   | Picture | GT3R | GT4R |
   |---|---|---|
   | dealer picture `[dealer] picture` | 640×448, dark studio | 640×448 |
   | thumbnail `[dealer] thumb` | 51×27 on black | 128×84 transparent |
   | name artwork `[dealer] logo` | 256×80 transparent | 256×80 |
   | maker icon | 51×27 | 128×84 |
   | maker background | 640×448 (side view, dimmed, maker name) | (GT4R uses its country's) |
   | maker logo | 475×190 | 378×135 |

   The maker icon and logo use `[maker] logo` artwork when it is given; otherwise the maker's name is drawn in text.
   **Look at `work/pictures/sheet.png`** before going on. `[pictures] paint`, `yaw`, `floor` and `backdrop` change
   the look. `--no-render` only remakes the sizes.
7. **package** builds `gt3r/` and `gt4r/` (car, wheels pack for GT4R, maker, images, mod.ini, README) and the ZIPs
   in `dist/`. In-game screenshots named `previews/final-*.png` are copied to `dist/website-previews/`.
8. **check** runs `gt3tool modcar` and `gt4tool modcar` (paths in `[tools]`: `gt3tool`, `gt4tool`, `iso3`, `iso4`;
   the defaults are this machine's).

Then do in-game screenshots (the per-car `tools/shots.sh`, as in `../reference/ferrari-288-gto/shots.sh`) and the
upload (`../AGENT_UPLOAD.md`). carkit does not take in-game screenshots or upload.

## Files

```
carkit.py                    the command line
blender/inspect_model.py     import, list, four views
blender/prepare_body.py      convert: frame, scale, wheels, rim, materials, textures, AO bake, export
blender/render_pictures.py   studio, cut-out and side renders for the pictures
```
