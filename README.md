# Car Mod Kit for GT3 Revisited and GT4 Revisited

Turn a 3D car model (glTF/GLB, FBX, Blender...) into a working car mod for
**[GT3 Revisited](https://github.com/matt-pulsipher/GT3-revisited)** (GT3R) and
**[GT4 Revisited](https://github.com/matt-pulsipher/GT4-revisited)** (GT4R), then publish it on
**[gtmods.site](https://www.gtmods.site)**, the mod repository behind
**[GT Mod Manager](https://github.com/sxdot/GT-Mod-Manager)**.

| Part | What it is |
|---|---|
| [`AGENT_PROMPT.md`](AGENT_PROMPT.md) | A step-by-step recipe for making a car mod for both games. Written so you can paste it into an AI coding agent (Claude Code or similar) with the model's path filled in, and just as usable as a checklist by hand. |
| [`AGENT_UPLOAD.md`](AGENT_UPLOAD.md) | The upload rules the recipe's agent follows. |
| [`reference/ferrari-288-gto/`](reference/ferrari-288-gto) | A complete worked example: the scripts that turned a Ferrari 288 GTO model into both mods (inspect, textures, convert, lamps, package, screenshots, upload) and its finished car file. Copy and adapt these instead of starting from scratch. |
| [`docs/BUILD_PROCESS.md`](docs/BUILD_PROCESS.md) | What each reference script does in detail: measurements, material and alpha rules, the AO bake, lamp strings, packaging, screenshots. |
| [`docs/GT3R_VS_GT4R.md`](docs/GT3R_VS_GT4R.md) | How a GT3R mod differs from a GT4R mod, with the car-file and maker-file differences side by side. |
| [`carkit/`](carkit) | `carkit.py`: the whole process driven by one `car.toml` (inspect, convert, lamps, dealer and maker pictures, package, check), for an agent or by hand. See [carkit/README.md](carkit/README.md). |
| [`gtmods_upload.py`](gtmods_upload.py) | A command-line uploader for gtmods.site. It does what the site's own upload form does, through the same API, with only Python's standard library. |

Cars made with it include a Ford GT Heritage Edition, a De Tomaso Pantera GTS, a Hoonigan Escort Cosworth,
a Ferrari 288 GTO and an LB-Works F40: see the Cars section of [gtmods.site](https://www.gtmods.site).

## Contents

1. [What you need](#what-you-need)
2. [How a car mod is laid out](#how-a-car-mod-is-laid-out)
3. [Making a car mod, step by step](#making-a-car-mod-step-by-step)
4. [Testing with the game tools](#testing-with-the-game-tools)
5. [Uploading to gtmods.site](#uploading-to-gtmodssite)
6. [GT Mod Manager and its tools](#gt-mod-manager-and-its-tools)
7. [Licences and credit](#licences-and-credit)
8. [Troubleshooting](#troubleshooting)
9. [Files](#files)

## What you need

- **Blender 4.x or 5.x**, run from the command line (`blender -b --python script.py`) for the conversion scripts.
- **Python 3** with **Pillow** and **NumPy** for the texture scripts. `gtmods_upload.py` needs only the standard
  library (Pillow only for a picture that is not PNG or JPEG).
- **GT3 Revisited** and/or **GT4 Revisited**, a current build. Per-car `[lamps]`, `[model] wheel` and mod makers
  are recent features: older releases load the car but ignore them (see [Troubleshooting](#troubleshooting)).
- Your own copy of **Gran Turismo 3: A-Spec** and/or **Gran Turismo 4** as a disc image. The games, their tools
  and the donor cars all read it. Nothing from the discs is ever put in a mod.
- The games' command-line tools, **`gt3tool`** and **`gt4tool`** (built with the games), to check and test-drive
  a mod car.
- For uploading: an account on [gtmods.site](https://www.gtmods.site).

## How a car mod is laid out

A car mod is a folder with a `mod.ini`, placed in the game's `mods` folder (on Linux
`~/.local/share/GT3Revisited/GT3Revisited/mods` and `~/.local/share/GT4Revisited/GT4Revisited/mods`, on Windows
`%APPDATA%\GT3Revisited\GT3Revisited\mods` and `%APPDATA%\GT4Revisited\GT4Revisited\mods`), or
installed by GT Mod Manager.

```
GT3R                                    GT4R
my_car/                                 my_car/
  mod.ini                                 mod.ini
  README.txt                              README.txt
  cars/my_car_99.ini                      cars/my_car_99.ini
  models/my_car.glb        (day body)     models/my_car.glb
  models/my_car_night.glb  (lamps lit)    models/my_car_night.glb
  models/my_car_rim.glb                   makers/<maker>.ini  (only for a maker the disc lacks)
  wheels/my_car_rim.ini                 my_car_wheels/        (GT4R: the rim is its own mod)
  makers/<maker>.ini                      mod.ini
                                          models/my_car_rim.glb
                                          wheels/my_car_rim.ini
```

- **The car file** (`cars/<label>.ini`) gives the real specs (weight, dimensions, torque curve, gears, tyres,
  drive layout), a **donor** car from the player's own disc for the sound, suspension geometry and anything
  left out, the body models, the lamps and the paint colours. A full example:
  [`reference/ferrari-288-gto/example-car.ini`](reference/ferrari-288-gto/example-car.ini).
- **The body** is a binary glTF (`.glb`): metres, +Y up, the car facing +Z, the origin on the ground at the
  middle of the wheelbase, embedded **PNG** textures (JPEG shows white), one UV set, no tyres or wheels.
- **Material names choose how a surface is drawn**, checked in this order:

  | Name contains | Drawn as |
  |---|---|
  | `paint`, `body` | car paint: takes the colour chosen at the dealer; its texture is multiplied in |
  | `glass`, `window` | glass, reflective; see-through when alpha < 1 |
  | `chrome`, `metal` | shiny, reflective |
  | `brake`, `tail` | rear lamps, lit while braking |
  | `head`, `lamp`, `light` | self-lit lamps |
  | anything else | plain, lit with its colour |

  Never put those words in other names by accident: `trim_underbody` is paint and `trim_detail` is a tail lamp.
- **The rim** is its own `.glb`: 1 unit = the rim's radius, the axle along X, the outer face on x = 0 facing +X,
  no tyre. The game sizes it, puts the tyre around it, spins it and mirrors it for the right side.
- **Lamps**: `[lamps] head =`, `tail =` and `brake =` place each glow on the body's real lamps, in the glTF frame,
  each with its direction, colour, beam and size. Evening and night races can switch to a second body with the
  lamps self-lit (`[model] eve =` / `night =`), which is also how pop-up headlamps are raised.

The games' own documentation is the authority on the format, and it grows, so read the newest:
GT3R [`docs/MODDING.md`](https://github.com/matt-pulsipher/GT3-revisited/blob/master/docs/MODDING.md)
("Car models", "Lamps", "Adding wheels", "Dealers and makers") and GT4R
[`docs/PLAYING.md`](https://github.com/matt-pulsipher/GT4-revisited/blob/master/docs/PLAYING.md) (mod cars,
mod makers, mod wheels).

## Making a car mod, step by step

[`AGENT_PROMPT.md`](AGENT_PROMPT.md) is the detailed recipe. In short:

1. **Look at the source model**: its format, parts, materials, textures and scale, and **where it came from**,
   its licence and author (Sketchfab downloads carry them in the glTF's `asset.extras`). Stop if it looks ripped
   from a game or its licence forbids sharing.
2. **Convert the body** with a rerunnable Blender script (`prepare.py`): scale it by the real car's wheelbase,
   put the origin on the ground mid-wheelbase, remove the tyres and wheels, rename every material for the
   loader, keep one UV set, embed PNG textures (at most 2048 px), use alpha **Mask** for cut-outs (grilles) and
   **Blend** for see-through parts. Bake ambient occlusion into a paint texture when the paint is a flat colour.
3. **Cut out one rim** into its own `.glb` in the rim frame above.
4. **Measure the lamps** on the exported body (`lamps.py`, or from the lamp texture's regions) and write
   `[lamps]`. Export a second, night body with the head and tail lamps self-lit; for pop-ups, rotate the pods up.
5. **Package** (`package.py`): a car file for each game with real specs and a donor of a similar layout from each
   disc (`gt3tool car <iso> <label>`, `gt4tool cardb <iso> list`), real paint colours, `mod.ini`, a `README.txt`
   with the credits, `makers/<maker>.ini` if the disc has no dealer for the maker, and the ZIPs.
6. **Test in both games** (next section) and read the logs.
7. **Take screenshots** (`shots.sh`): by day and at night in both games, for the mod's page.
8. **Upload** (below).

The example scripts in [`reference/ferrari-288-gto/`](reference/ferrari-288-gto) start with the project folder
(`R = ...`) and the disc paths: change those to yours. Each is short and commented; between them they handle a
model with pop-up headlamps, separate lamp parts and a multi-material rim.

**Be kind to your computer.** Run heavy jobs with a few threads, one at a time: on Linux at low priority,
`nice -n 19 ionice -c 3 blender -b -t 4 --python tools/prepare.py`, and Cycles with a fixed thread count.

**On Windows**, carkit, `dealer_pictures.py` and `gtmods_upload.py` work the same way: use `py -3 -I` for `python3 -I`,
and see [carkit/README.md](carkit/README.md#on-windows) for Blender, `gt3tool.exe` / `gt4tool.exe` and the disc paths.
The reference scripts' `.sh` files are bash: run them in Git Bash or WSL, or have your agent port them.

## Testing with the game tools

```bash
# GT3R: check the car file, then test-drive it (0-60, quarter mile, top speed, braking)
gt3tool modcar game3.iso path/to/gt3r/my_car

# GT4R: check every car in a mods folder against its donor
gt4tool modcar game4.iso path/to/gt4r

# a disc car's lamps in [lamps] form, to compare with or start from
gt3tool car-lamps game3.iso r34_gtr_v_99
```

Then run each game with the mod and read its log for lines like

```
Car my_car_99: [lamps] 6 head, 2 tail, 3 brake
Race: my_car_99 on wheels my_car_rim
Mod maker 'de_tomaso' (De Tomaso, region it)
```

and for any `WARNING`. Both games can save a screenshot without you driving: see
[`reference/ferrari-288-gto/shots.sh`](reference/ferrari-288-gto/shots.sh) (`GT3R_RACE`, `GT3R_VIEWER`,
`GT4R_RACE`, `--shot`). Give them a private data folder (`GT3R_DATA_DIR`, `GT4R_DATA_DIR`) so testing never
touches your own saves and settings.

## Uploading to gtmods.site

`gtmods_upload.py` uploads a finished mod ZIP the way the site's upload form does (`POST /api/v1/mods/upload`,
the API in GT Mod Manager's `server/internal/api/upload.go`).

### Sign in once

Type the password yourself, in a terminal; it is never passed on the command line or to an agent. The session is
saved to `~/.config/gtmods/session` (mode 600; `GTMODS_SESSION_FILE` moves it):

```bash
python3 -I gtmods_upload.py login --user YOUR_NAME
python3 -I gtmods_upload.py whoami
```

### Upload

One upload per game: the GT3R ZIP to game `gt3r`, the GT4R ZIP to `gt4r`, the same slug for both. Do a dry run
first: it sends nothing and prints the metadata.

```bash
python3 -I gtmods_upload.py upload --dry-run \
  --game gt3r --zip dist/My_Car_GT3R.zip --picture dist/website-previews/my-car-gt3r-day.png \
  --name "Maker Model 1999" --slug maker-model \
  --description "What the car is, what's special (lights, pop-ups, rims), which folders to enable, credits." \
  --license "Model CC BY 4.0 by AUTHOR" --changelog "First release." \
  --expect-user YOUR_NAME
```

Then run it again without `--dry-run`, and once more with `--game gt4r` and the GT4R ZIP.

| Option | Meaning |
|---|---|
| `--game` | `gt3r` or `gt4r`: the section of the site |
| `--category` | `cars` by default; the list is at `https://gtmods.site/api/v1/categories` |
| `--name`, `--slug` | the mod's title, and its address (lower case, digits and dashes) |
| `--version` | `1.0` by default. If the slug already exists, the ZIP becomes a **new version** of your mod (give a new number); its name, category and description stay as first uploaded |
| `--license` | at most 160 characters; say what the model's licence allows. The default is the kit author's own line, so set yours |
| `--picture` | PNG or JPEG up to 4 MiB (other formats are converted to JPEG). Use a race shot from that game |
| `--description`, `--changelog` | shown on the mod's page |
| `--expect-user` | refuse to upload unless the saved session is this account. The default is the kit author's (`sxdot`): pass your name, or `""` to skip the check |

The script prints `published` (accounts whose uploads are approved automatically) or `awaiting approval`, and the
mod's page, `https://gtmods.site/mods/<game>/<slug>`. Errors print the site's reason (`Invalid category`,
`This version already exists`, `Archive failed security validation: ...`): fix the cause and rerun.
`GTMODS_URL` points it at another server (for testing).

## GT Mod Manager and its tools

**[GT Mod Manager](https://github.com/sxdot/GT-Mod-Manager)** (LGPL-3.0) is the community mod repository and
mod manager for GT3 Revisited and GT4 Revisited: desktop apps for Linux and Windows, an Android app, and the Go
server that runs [gtmods.site](https://www.gtmods.site) with contributor accounts, moderation, versions, SHA-256
integrity checks and safe archive validation. Players install, update and roll back the mods you upload with it.

Its programs:

| Program | What it does |
|---|---|
| `gtmodmanager` | The app: browse gtmods.site, install, update, roll back and uninstall mods for both games. |
| `gtmodinstall` | The installer helper the app runs to verify a download and place it in the right game's mods folder. |
| `gtcarport` | Converts cars between the games. **Install for GT3 Revisited** on a GT4R car mod runs it on each mod folder with the player's GT3 disc, so a car uploaded only for GT4R can still go into GT3R. It also exports one disc's own cars for the other game (`gtcarport gt3-to-gt4`, `gt4-to-gt3`) and GT4's courses for GT3R (`gtcarport gt4-courses`). How it converts a body: [docs/revisited-compatibility.md](https://github.com/sxdot/GT-Mod-Manager/blob/main/docs/revisited-compatibility.md). |
| `gtmodrepo` | The repository server behind gtmods.site (`server/cmd/gtmodrepo`). |

The games' own tools, built with each game:

| Program | Useful for car mods |
|---|---|
| `gt3tool` | `modcar` (check and test-drive), `car` (a disc car's specs), `car-lamps` (a car's lamps in `[lamps]` form), `model ... --gltf` (export a disc car or rim as glTF to start from), `livery-template` (a paint template for a mod car) |
| `gt4tool` | `modcar` (check mod cars against their donors), `cardb <iso> list` (the disc's cars, to choose a donor) |

Making the mod for both games yourself, as this kit does, gives the best result: each game gets a car file tuned
for its own donor, and its own screenshots. `gtcarport` is the fallback that makes a one-game mod work in the
other game.

## Licences and credit

- **Check the model's licence before you start** and keep its credit with the mod: in `README.txt`, `mod.ini`'s
  `author`, and the upload's description and licence line. CC BY needs credit; CC BY-NC forbids commercial use;
  CC BY-NC-SA also needs your conversion shared under the same licence.
- Models **ripped from other games** can't be shared, whatever a readme says. Signs: per-part texture names
  like `_DiffuseAOSO`, `_MaterialOpacity`, `_lodA`, `common_carbon`, and no licence file.
- Real makers' names and logos, and sponsors on liveries, are their owners' trademarks: say so in the readme, and
  that the mod is fan-made and not endorsed.
- Nothing from the game discs goes into a mod: the donor is read from each player's own disc.

## Troubleshooting

| Problem | Fix |
|---|---|
| A surface shows white | Its texture is JPEG or an external file: embed PNG (Blender's glTF export keeps PNG sources as PNG). |
| The car glows all over, or the trim takes the paint colour | A material name contains a loader word by accident (`lamp`, `body`, `tail`...): rename it. |
| `warning: [lamps] unknown key 'head'` | The game build is older than per-car lamps. The car works; the glows come from the donor until the game is updated. |
| GT4R shows the donor's wheels | The `<mod>_wheels` folder is missing or not enabled, or `[model] wheel` names the wrong label. |
| `[lamps] ... needs faces, color and power` | That lamp has no donor lamp of its kind to copy: give it `faces`, `color` and `power`. |
| Upload refused: `Signed in as X, not sxdot` | Pass `--expect-user YOUR_NAME` (or `""`). |
| Upload refused: `This version already exists` | The slug exists: give a new `--version`. |
| The car sits too high or low | `[model] lower_mm`, or check the origin is on the ground at mid-wheelbase. |

## Files

```
README.md                       this guide
docs/BUILD_PROCESS.md           the build process, script by script
docs/GT3R_VS_GT4R.md            GT3R vs GT4R differences
AGENT_PROMPT.md                 the recipe (for an AI agent, or by hand)
AGENT_UPLOAD.md                 the upload rules the recipe's agent follows
gtmods_upload.py                the gtmods.site uploader
dealer_pictures.py              dealer and maker pictures for a car mod made by hand (render, install, sheet)
reference/ferrari-288-gto/      a worked example
  inspect.py                    import the source; list parts, materials and textures
  textures.py                   source textures -> game PNGs
  prepare.py                    the Blender conversion: body, night body, rim
  lamps.py                      measure lamp positions on the exported body
  package.py                    car files, mod.ini, README, makers and ZIPs for both games
  shots.sh                      screenshots in both games, by day and night
  upload.sh                     upload both ZIPs to gtmods.site
  example-car.ini               the finished GT4R car file (GT3R's differs only in category = production)
```

`AGENT_PROMPT.md`, `AGENT_UPLOAD.md` and the reference scripts mention paths on the author's machine
(`~/Projects/...`, disc images, game builds) and the author's account: change them to your own.

## License

Car Mod Kit is free software under the GNU Lesser General Public License, version 3 or (at your option) any later
version, like GT Mod Manager. See [LICENSE](LICENSE); the LGPL builds on the GNU General Public License, version 3,
in [COPYING](COPYING). Mods you make with the kit are yours: their licence comes from the models they use.
