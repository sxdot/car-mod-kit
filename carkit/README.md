# carkit: a car mod from one `car.toml`

`carkit.py` runs the kit's whole process (see `../docs/BUILD_PROCESS.md`) from one project file. It's built for an AI
agent to run step by step: each step prints what to check and writes JSON and pictures to look at. It replaces copying
and editing the Ferrari's scripts by hand.

Needs: Blender 4.x/5.x on `PATH` (or `BLENDER=`), Python 3.11+ with Pillow and NumPy. Every Blender job runs with
4 threads, one at a time; on Linux at `nice 19` / `ionice idle` too.

Works on Linux and Windows (see [On Windows](#on-windows)).

```bash
K=~/Projects/car-mod-kit/carkit/carkit.py
python3 -I $K init     ~/Projects/Maker-Model-Year --source ~/Downloads/model.glb --name "Maker Model 1999"
python3 -I $K inspect  ~/Projects/Maker-Model-Year
python3 -I $K prepare  ~/Projects/Maker-Model-Year
python3 -I $K lamps    ~/Projects/Maker-Model-Year
python3 -I $K curve    ~/Projects/Maker-Model-Year   # torque curve and top speed, after a first package
python3 -I $K pictures ~/Projects/Maker-Model-Year   # --no-render to remake them from the last renders
python3 -I $K package  ~/Projects/Maker-Model-Year
python3 -I $K check    ~/Projects/Maker-Model-Year
```

## The loop for an agent

1. **init** copies the source model into `references/` and writes a `car.toml` template. Copy the whole model folder
   (OBJ + MTL + textures) into `references/` first when the model has side files.
   Assetto Corsa cars: give the car's main `.kn5` (the biggest one, not `collider.kn5` or a `_lod_b`). Needs the
   [KN5 Tools](https://extensions.blender.org/add-ons/kn5-blender-tools/) extension installed in Blender; carkit
   switches it on itself. The nose is normally at `-y`. Wheel parts are named `WHEEL_LF/<mesh>`; put blurred rims
   (`rim_blur`) in `[source.parts] delete`. Paint takes the colour in the `.kn5`, not the `skins/` folder's.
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
   `raw = "..."` takes a ready-made lamp string. Round hollow pieces are suggested as rings, long thin ones as strips,
   and pieces named `drl` / `running` / `daytime` / `marker` / `position` as glowing tail lamps. A block's keys:

   | Key | Meaning |
   |---|---|
   | `at`, `faces`, `color`, `power` | the lamp points (glTF frame), the way they face, colour, beam narrowness (0..32) |
   | `scale = 0.6` / `scale = [0.35, 0.08]` | one size, or wide and high (thin bars for rings and strips) |
   | `across = [x, y, z]` | the way the lamp's width lies (mirrored with the point) |
   | `test = 0.04`, `fade = true`, `mirror = false` | test point offset (m) along `faces`; brake fade; no right-hand copy |
   | `ring = 0.09` / `ring = [0.09, 16]` | a ring of bars (3..32, 12 by default) of that radius round each point, square to `faces`: halo rings, round tail lamps |
   | `expand = true` | with `ring`: carkit writes the bars out itself, as plain lamps any build reads |
   | `strip = 8` | 8 lamps evenly along the line through the `at` points (2 or more: a polyline can bend), each lying along it: LED bars, running lights |
   | `glow = true` | a tail lamp drawn with the glow, not the faint halo only: side markers, DRLs (`[[lamps.tail]]` only) |

   Each list holds at most 32 lamps, a ring's bars and a strip's lamps each counted. `ring` and `glow` need a build
   with GT3R's ring lamps (sxdot/GT3-revisited `ring-lamps`, PR #705; GT4R through its engine): an older build refuses
   the whole car. `[[gt3r.lamps.<list>]]` / `[[gt4r.lamps.<list>]]` replace a list for one game, e.g. `expand = true`
   rings and no `glow` for a game whose release lacks them. `check` uses the ring-lamps test build of gt3tool when
   the car needs it and skips a tool that predates them.
6. **pictures** renders the car with its own rims (Cycles, 4 threads, about 3 minutes) and makes:

   | Picture | GT3R | GT4R |
   |---|---|---|
   | dealer picture `[dealer] picture` | 640×448, dark studio | 640×448 |
   | thumbnail `[dealer] thumb` | 51×27 on black | 128×84 transparent |
   | name artwork `[dealer] logo` | 256×80 transparent | 256×80 |
   | maker icon | 51×27 | 128×84 |
   | maker background | 640×448 (side view, dimmed, maker name) | (GT4R uses its country's) |
   | maker logo | 475×190 | 378×135 |

   Give a new maker a badge: `[maker] emblem = "references/<maker>_emblem.png"`, cut out on transparency, about 600 px
   high or more. carkit then makes the dealer art the way each game's own dealers look. GT3R: the badge on a flat grey
   tile, the lettering with the badge to its right, and the car in black and green behind. GT4R: the badge alone with a
   soft shadow. Options: `wordmark` (the lettering; `false` for the badge alone), `wordmark_font` (a font file),
   `wordmark_stretch`, `wordmark_color`, `backdrop_zoom`, `backdrop_at = [x, y]`, and `gt3r_name` / `gt4r_name` (GT3's
   dealers are named in capitals). `[maker] logo` is finished artwork used as it is; with neither, the name is drawn as
   text. Check the emblem's licence as you would the model's.
   **Look at `work/pictures/sheet.png`** before going on. `[pictures] paint`, `yaw`, `floor` and `backdrop` change
   the look. `--no-render` only remakes the sizes.
7. **package** builds `gt3r/` and `gt4r/` (car, wheels pack for GT4R, maker, images, mod.ini, README) and the ZIPs
   in `dist/`. In-game screenshots named `previews/final-*.png` are copied to `dist/website-previews/`.
8. **check** runs `gt3tool modcar` and `gt4tool modcar`. The tools: `[tools] gt3tool` / `gt4tool`, else the
   `GT3TOOL` / `GT4TOOL` environment variables, else `gt3tool` / `gt4tool` on `PATH`, else the kit author's own folders.
   The discs: `[tools] iso3` / `iso4`, else `GT3_ISO` / `GT4_ISO`.

Then do in-game screenshots (the per-car `tools/shots.sh`, as in `../reference/ferrari-288-gto/shots.sh`) and the
upload (`../AGENT_UPLOAD.md`). carkit does not take in-game screenshots or upload.

## On Windows

The same commands, with `py -3 -I` (or `python -I`) for `python3 -I`, in PowerShell or cmd:

```powershell
$K = "C:\mods\car-mod-kit\carkit\carkit.py"
py -3 -I $K init    C:\mods\cars\Maker-Model-Year --source $HOME\Downloads\model.glb --name "Maker Model 1999"
py -3 -I $K inspect C:\mods\cars\Maker-Model-Year
```

- **Blender**: carkit finds the newest Blender installed under `C:\Program Files\Blender Foundation\` (or Steam's),
  or the one on `PATH`. Otherwise set `BLENDER` to its `blender.exe`. Python 3.11 or newer (`py -3 -m pip install pillow numpy`).
- **gt3tool / gt4tool**: `gt3tool.exe` and `gt4tool.exe` come in the games' Windows downloads (the `nightly` release's
  `gt3r-windows-x64.zip` and `gt4r-windows-x64.zip`). Point carkit at them and at your discs in `car.toml`, with
  single-quoted TOML strings so backslashes stay as written:

  ```toml
  [tools]
  gt3tool = 'C:\mods\tools\gt3r\gt3tool.exe'
  gt4tool = 'C:\mods\tools\gt4r\gt4tool.exe'
  iso3 = 'D:\discs\Gran Turismo 3 - A-Spec (USA).iso'
  iso4 = 'D:\discs\Gran Turismo 4 (USA).iso'
  ```

  (or set `GT3TOOL`, `GT4TOOL`, `GT3_ISO`, `GT4_ISO`). Paths carkit writes itself use forward slashes, which Windows reads too.
- Blender and the game tools run at normal priority on Windows (`nice` and `ionice` are Linux's), still with 4 threads
  and a time limit: a job that runs too long is stopped and reported.
- The games' mods folders are `%APPDATA%\GT3Revisited\GT3Revisited\mods` and `%APPDATA%\GT4Revisited\GT4Revisited\mods`.

## Torque curve and top speed

`carkit.py curve <project> [--write]` turns the real car's published figures into `[powertrain] curve`, and fits the drag
to its real top speed. Run `package` once first: the fit needs the packaged GT3R mod. Without `--write` it only prints.

```toml
[engine]
power_ps = 770            # or power_hp, power_kw
power_rpm = 8500
torque_nm = 690
torque_rpm = 5500
# plateau_to_rpm = 5000   # a turbo engine: the last rpm of its flat torque
redline_rpm = 8600
idle_rpm = 850
shape = "na"              # the rise below the torque peak: na | turbo | supercharged
# like = "gt4:vanquish_04" # ... or that of an engine on your own disc (gt3:<label> / gt4:<label>)
# frontal_area_m2 = 2.0   # default: 0.84 x width x height (an estimate)
[reference]
top_speed_kmh = 350
```

- The curve passes exactly through both published peaks, and power peaks at `power_rpm`. Below the torque peak it is an
  **estimate** from the usual shape of that kind of engine. With a dyno chart, give `curve = "rpm:Nm ..."` or
  `power_curve = "rpm:value ..."` with `power_unit = "ps" | "hp" | "kw"` instead; `scale_to_nm` scales either.
- The gear table shows which gears can reach the top speed before the limiter. If none can, check the ratios.
- The drag coefficient is the one that gives the real top speed in GT3's own test (`gt3tool modcar`). It is a fit, not
  the car's published Cd.
- **GT4R needs its own drag**: the same car ran 365 km/h there at GT3R's 350. gt4tool has no top-speed test, so read
  GT4R's speedometer on its test course (`GT4R_RACE="course=testcourse,car=<label>,cars=1,ai=1,drive=auto,start=none,skip=6600"`)
  and run `curve --gt4r-kmh <speed> --write`, which corrects `[gt4r.body] cd`. Package and measure again.

`torquecurve.py` also works on its own (`make`, `scale`, `power`, `stats`; `--help`). The unit factors, the scaler, the
power conversion and the games' limits follow Silentwarior112's
[GT-TorqueCurveTool](https://github.com/Silentwarior112/GT-TorqueCurveTool) spreadsheets.

## Files

```
carkit.py                    the command line
torquecurve.py               engine curves from real figures
blender/inspect_model.py     import, list, four views
blender/kn5_source.py       Assetto Corsa .kn5 import, used by inspect
blender/prepare_body.py      convert: frame, scale, wheels, rim, materials, textures, AO bake, export
blender/render_pictures.py   studio, cut-out and side renders for the pictures
```
