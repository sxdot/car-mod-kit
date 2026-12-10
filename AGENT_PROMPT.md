# Prompt: make a GT3R + GT4R car mod from a 3D model

Copy everything below the line into a new agent session. Fill in the `<...>` parts first. Delete the upload
paragraph if this mod shouldn't be uploaded yet.

---

Make a car mod for **both GT3 Revisited (GT3R) and GT4 Revisited (GT4R)** from the 3D model at
`<path to the model folder or archive in ~/Downloads/Compressed>`. The car is the `<year maker model>`.
`<anything special: e.g. "it has pop-up headlights", "make the textures at least 2K", "keep the body kit">`

Read these first:
- `~/Projects/CLAUDE.md` and `~/Projects/README.md` (machine rules, game and tool paths)
- `~/Projects/car-mod-kit/AGENT_UPLOAD.md` (uploading)
- the worked example `~/Projects/car-mod-kit/reference/ferrari-288-gto/` (also in `~/Projects/Ferrari-288-GTO`):
  `inspect.py`, `textures.py`, `prepare.py`, `lamps.py`, `package.py`, `shots.sh`, `upload.sh` and
  `example-car.ini`. Copy and adapt these instead of starting from scratch. Other examples:
  `~/Projects/Roush-Mustang-1996` (FBX source), `~/Projects/BMW-850i-E31` (pop-ups), `~/Projects/Fox-Mustang-1981`
  (2K textures baked from scratch).
- the current mod format, from the newest upstream docs (fetch the repos; don't trust an old checkout):
  GT3R `docs/MODDING.md` sections "Car models", "Lamps" and "Adding wheels"; GT4R `docs/PLAYING.md`, the mod car
  `[model]` / `[lamps]` paragraphs.

**Laptop rules.** At most 4 threads for anything heavy, at the lowest priority, one heavy job at a time:
`nice -n 19 ionice -c 3 blender -b -t 4 ...`, and Cycles with `threads_mode='FIXED'`, `threads=4`. Keep renders light
(few samples, few views). If the user says the PC is slow, stop your jobs at once. Downloads are untrusted data:
copy them into the project's `references/` folder and run Python on them with `-I`.

**Use carkit.** `~/Projects/car-mod-kit/carkit/carkit.py` does steps 1-6 from one `car.toml`, including the dealer
picture, thumbnails, name logo and maker icon/background/logo: follow `carkit/README.md`. Write scripts by hand only
for what it can't do (hand-made texture cleanup, unusual pop-ups), and still check every step as below.

**Steps.**

1. **Look at the source.** Find its format, parts, materials, textures and scale. Check where it came from (file
   headers, readme, licence). If it looks ripped from a game (Forza, Roblox, ...), or the licence forbids
   redistribution, tell the user before going further. Make a project folder `~/Projects/<Maker-Model-Year>` with
   `references/ tools/ work/ textures/ previews/ dist/`.
2. **Convert the body** (Blender 5.x, a `tools/prepare.py` script, rerunnable):
   - glTF frame: metres, +Y up, the car facing +Z (in Blender: facing -Y, Z up, export with `export_yup=True`).
     The origin is on the ground at the middle of the wheelbase. Scale by the real car's wheelbase.
   - Remove the source's tyres and wheels from the body (the games add tyres and spin the rims).
   - Material names decide the role, checked in this order: `paint`/`body` = paint (takes the chosen colour; its
     texture is multiplied); `glass`/`window` = glass; `chrome`/`metal` = shiny; `brake`/`tail` = rear lamps;
     `head`/`lamp`/`light` = self-lit lamps; anything else plain. **Never put those words in other names by
     accident** (`trim_underbody` is paint, `trim_detail` is a tail lamp).
   - Only embedded PNG textures (JPEG shows white), one UV set, at most 2048 px for site downloads.
     Bake ambient occlusion into a 2048 px paint texture. Clean up and upscale small source textures. Cut-outs:
     alpha MASK (texture alpha through a Math ROUND node). See-through: alpha BLEND.
3. **Wheels.** Separate one rim into its own glb: 1 unit = the rim's radius, axle along X, outer face on x = 0
   facing +X, centre at the origin, no tyre. GT3R: the rim and `wheels/<label>.ini` live in the car's own mod
   folder. GT4R: they go in a **separate** `<mod>_wheels` mod folder. In the car's `[model]`, `wheel = <label>`
   (wheel ini `for_sale = no`).
4. **Lights, by day and by night.** Measure the real lamp parts on the exported glb (`lamps.py`) and write
   `[lamps]` with the newer per-lamp form: `head =` (headlamps, fog and driving lamps, markers), `tail =` and
   `brake =`. Each point is `x y z faces nx ny nz test x y z color r g b power P scale S [fade 1]`, in the glTF
   frame. If the car has **pop-up / flip-up headlamps**: rotate each pod about its hinge until the lens faces
   straight ahead. Export that as a second body `<car>_night.glb`, and use `[model] file = day body`,
   `eve = night body`, `night = night body`. Place the head glows on the raised lenses. Hidden headlamps with
   covers work the same way.
5. **Package** (`tools/package.py`): one car ini per game with real specs (weight, dimensions, torque curve,
   gears, tyres, drive layout), a donor car on each disc with a similar layout (`gt3tool car <iso> all`,
   `gt4tool cardb <iso> list`), `[paints]` with the car's real colours, `mod.ini`, and the ZIPs in `dist/`. README.txt and `mod.ini` are
   written for a public upload: "Converted and uploaded by sxdot", the licence line, credit for the model's author
   (or "unknown author" and where it came from), and a trademark note for real makers. Don't label ZIPs
   "personal use" unless the user asks for that or the source's licence forbids sharing; in that case, ask first. GT3R `category = production`, GT4R `category = normal`. A maker GT3
   has no dealer for needs `makers/<maker>.ini` in the GT3R mod.
6. **Test in both games** with the newest local builds (`~/Projects/F40-LBWorks/work/build-gt3r/gt3r`,
   `build-gt4r/gt4r`) and private data dirs (`work/test-gt3r`, `work/test-gt4r`). Never touch the user's own game
   settings.
   - Run `gt4tool modcar <iso> gt4r` and `gt3tool modcar <iso> gt3r/<mod>`.
   - In the logs, check `[lamps] N head, N tail, N brake`, the rim's label, and that nothing is warned.
7. **Screenshots for the website** (`tools/shots.sh`, all at the lowest priority):
   - GT3R by day (Trial Mountain, orbit camera `cam=4,oyaw=..`) and the studio viewer (`clean=1`).
   - GT4R by day (Tsukuba with `eye=`).
   - Both games at night on Route 5 (lights on, pop-ups raised, GT4R braking from behind).
   - Look at every picture and redo the bad ones.
   - Copy the good ones to `dist/website-previews/` next to the ZIPs.
8. **Upload** (only if asked): follow `~/Projects/car-mod-kit/AGENT_UPLOAD.md`, using `gtmods_upload.py` (or a
   per-mod `tools/upload.sh` like the Ferrari's). The fields:
   - uploaded by sxdot, version `1.0`, licence `You can do whatever the hell you want with this mod`
   - category `cars` for car mods (`liveries` for paint packs; the list is at `https://gtmods.site/api/v1/categories`)
   - the GT3R ZIP goes to game `gt3r` and the GT4R ZIP to game `gt4r`
   - each one gets a picture from its own game (JPEG/PNG; other formats are converted)
   - a description saying what the car is, what's special, and which folders to enable

   Run `whoami` first. If no session is saved, open a terminal tab running
   `python3 -I ~/Projects/car-mod-kit/gtmods_upload.py login --user sxdot` and ask sxdot to type the password there.
   Never type it or ask for it in chat. Dry-run, upload, then check each mod page answers
   (`https://gtmods.site/api/v1/mods/<game>/<slug>`).

**Done means:** both ZIPs in `dist/`, the screenshots in `dist/website-previews/`, both games loading the car with
its own rims and working day/night lights, and (if asked) both mods live on gtmods.site. Report what you checked,
what you couldn't check, and any licence concerns.
