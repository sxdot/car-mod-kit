# Car mod kit: build GT3R/GT4R car mods and upload them to gtmods.site

Directions for AI agents (and for sxdot). Two jobs:

1. **Make a car mod** from a 3D model: see [AGENT_PROMPT.md](AGENT_PROMPT.md). Paste it into a new agent session
   with the model's path filled in.
2. **Upload finished mod ZIPs** to the GT Mod Manager website: the rest of this file.

A worked example of both is `~/Projects/Ferrari-288-GTO` (scripts in its `tools/`, output in its `dist/`).

## Uploading to gtmods.site

`gtmods_upload.py` does what the site's own upload form does, through the same API
(`GT-Mod-Manager/source/server/internal/api/upload.go`). It only needs Python's standard library.

### Once: sign in (the person does this, not the agent)

Agents never type passwords. sxdot runs this in a terminal (an agent can open a terminal tab running it and ask
sxdot to type the password there). The session is saved to `~/.config/gtmods/session` (mode 600) for later uploads:

```bash
python3 -I ~/Projects/car-mod-kit/gtmods_upload.py login --user sxdot
```

To check the saved session (an agent may run this):

```bash
python3 -I ~/Projects/car-mod-kit/gtmods_upload.py whoami
```

If it says the session is not signed in, stop and ask sxdot to run `login` again.

### Each upload

There is one upload per game: the GT3R ZIP goes to game `gt3r` and the GT4R ZIP to game `gt4r`. Both use the
category `cars`. The site lists mods by game first (GT3-Revisited / GT4-Revisited), then by category.

| Field | Value |
|---|---|
| `--game` | `gt3r` for the GT3R ZIP, `gt4r` for the GT4R ZIP |
| `--category` | `cars` (the default; other slugs come from `https://gtmods.site/api/v1/categories`) |
| `--name` | the car's name and year, e.g. `Ferrari 288 GTO 1984` |
| `--slug` | lower case with dashes, e.g. `ferrari-288-gto`; the same slug for both games |
| `--version` | `1.0` (the default) |
| `--license` | `You can do whatever the hell you want with this mod` (the default) |
| `--picture` | one picture of that game's in-game shots: PNG/JPEG, other formats such as WebP are converted to JPEG |
| `--description` | what the car is, what's special (lights, pop-ups, rims), and which folders to enable |
| `--changelog` | `First release.` |
| `--expect-user` | `sxdot` (the default): the upload is refused if the session belongs to anyone else |

The site shows the signed-in account as the uploader. That is how "uploaded by sxdot" is set.

Always do a dry run first. It sends nothing and prints the metadata:

```bash
python3 -I ~/Projects/car-mod-kit/gtmods_upload.py upload --dry-run \
  --game gt3r --zip dist/Car_GT3R.zip --picture dist/website-previews/car-gt3r-day-front.png \
  --name "Maker Model Year" --slug maker-model --description "..." --changelog "First release."
```

Then run the same command without `--dry-run`, once for `gt3r` and once for `gt4r`.

Choosing the picture: use a race shot (not a transparent cut-out, because the site converts pictures to JPEG). Use
a different picture for each game, for example GT3R by day and GT4R at night with the lights on.

### What happens next

- The script prints `published` (sxdot's uploads are approved automatically) or `awaiting approval`, plus the mod's
  page `https://gtmods.site/mods/<game>/<slug>`. Open the page to check it.
- If the slug already exists for that game, the ZIP is uploaded as a **new version** of that mod (pass a new
  `--version`, e.g. `1.1`). The name, category and description keep the values from the first upload.
- HTTP errors are printed with the site's reason (`Invalid category`, `This version already exists`,
  `Archive failed security validation: ...`). Fix the cause and rerun. Don't retry blindly.

### Example: the Ferrari 288 GTO

`~/Projects/Ferrari-288-GTO/tools/upload.sh` uploads both of its ZIPs (`--dry-run` to preview).

## Rules for agents on this laptop

- At most 4 threads for any heavy job, at the lowest priority: `nice -n 19 ionice -c 3`, `blender -b -t 4`,
  Cycles `threads_mode='FIXED', threads=4`. Run heavy jobs one at a time. The laptop must stay usable.
- Compiled builds use the ccache and the podman container described in `~/Projects/README.md`.
- Uploading publishes the mod. Only upload when sxdot asked for that specific mod.
