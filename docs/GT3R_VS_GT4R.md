# GT3R vs GT4R car mods: what differs

GT4 Revisited is built on GT3 Revisited's engine (it ships it as `engine/gt3r`), so the **body, rim, material and
`[lamps]` formats are the same**: one set of glb files serves both games. What differs is the game data around
them: the disc each car is cloned from, the category names, makers, wheels, and some optional keys.

Checked against GT3R `docs/MODDING.md` / `src/game/data/mod_cars.cpp` and GT4R `docs/PLAYING.md` /
`src/gt4r/formats/db/mod_cars.cpp`, `mod_makers.cpp` (December 2026). The games' docs are the authority; they grow.

## Summary

| | GT3R | GT4R |
|---|---|---|
| Donor | a GT3 disc label (`gt3tool car <iso> all`) | a GT4 disc label (`gt4tool cardb <iso> list`) — **labels differ** between discs |
| `category` | `production` \| `race` \| `rally` | `normal` \| `racing` \| `tuning` \| `concept` |
| Unknown category | anything not `race`/`rally` silently becomes **production** (`tuning`, `racing` too!) | `production`/`race` accepted as aliases; `rally` warns and keeps the donor's |
| Maker file key | `region = us` (jp, us, gr, fr, it, uk, bel, aus) | `country = US` (JP, US, GB, DE, FR, IT, AU, KR, BE, NL, SE, ES); `region =` also accepted |
| Maker picture sizes | icon 51×27, background 640×448, logo 475×190 | icon 128×84, logo 378×135 |
| Rim | in the car's own mod folder | the kit ships it as a separate `<mod>_wheels` mod (a wheel pack); `[model] wheel` names a disc wheel or an **enabled** wheel pack |
| `[model]` keys | `file`, `menu`, `race`, `day`, `eve`, `night`, `wheel`, `lower_mm` | same |
| `[lamps]` | per-lamp `head`/`tail`/`brake` | same section; `gt4tool car-lamps` prints a disc car's |
| Extra sections | `[sound]` (electric), `[arcade]`, `[reference]` (for `gt3tool modcar`), `[dealer] picture/description/logo` | `[opponent] races =` (which GT-mode races it can appear in as an AI car) |
| Gears | up to 7 | up to 11 |
| Torque curve points | up to 16 | up to 24 |
| Check tool | `gt3tool modcar <iso> <mod folder>` — also test-drives (0-60, ¼ mile, top speed, braking) and compares with `[reference]` | `gt4tool modcar <iso> <mods folder>` — prints race weight/power/gears/tyres next to the donor's |
| Install folder (Linux) | `~/.local/share/GT3Revisited/GT3Revisited/mods` | `~/.local/share/GT4Revisited/GT4Revisited/mods` |
| Screenshot env vars | `GT3R_RACE`, `GT3R_VIEWER`, `GT3R_SHOT_FRAME`, `GT3R_DATA_DIR` | `GT4R_RACE`, `--shot-frame`, `--keys`, `GT4R_DATA_DIR` |

## Example: the same car in both games

The Ferrari 288 GTO's two car files differ only in `category` (its donor, the NSX Type R `nsx_r_92`, has the
same label on both discs). A car whose donor label differs, the **De Tomaso Pantera GTS**, shows the usual
differences. Only the lines that change are shown; everything else (specs, `[model]`, `[lamps]`, `[paints]`) is
identical:

```diff
 ; gt3r/de_tomaso_pantera_gts/cars/<label>.ini     vs     gt4r/de_tomaso_pantera_gts/cars/<label>.ini
 [car]
-category = production
+category = normal
-donor = nsx_r_92          ; GT3: a mid-engined car
+donor = ford_gt_05        ; GT4: Ford GT '05, for a Ford V8's sound
```

```diff
 ; makers/de_tomaso.ini (GT3 and GT4 have no De Tomaso dealer)
 [maker]
 name = De Tomaso
-region = it
+country = IT
 description = De Tomaso cars from Modena, Italy.
```

The folder layout:

```
GT3R ZIP                                  GT4R ZIP
de_tomaso_pantera_gts/                    de_tomaso_pantera_gts/
  mod.ini                                   mod.ini
  README.txt                                README.txt
  cars/<label>.ini                          cars/<label>.ini
  makers/de_tomaso.ini   (region = it)      makers/de_tomaso.ini   (country = IT)
  models/pantera_gts.glb                    models/pantera_gts.glb
  models/pantera_gts_night.glb              models/pantera_gts_night.glb
  models/pantera_gts_rim.glb              de_tomaso_pantera_gts_wheels/
  wheels/<wheel>.ini                        mod.ini
                                            README.txt
                                            models/pantera_gts_rim.glb
                                            wheels/<wheel>.ini
```

Players of GT4R must **enable both folders**; say so in the README and the upload description.

### Other donor pairs used by the kit's cars

| Car | GT3R donor | GT4R donor |
|---|---|---|
| Ferrari 288 GTO | `nsx_r_92` | `nsx_r_92` |
| Ford GT Heritage | `nsx_r_92` | `ford_gt_05` |
| Escort Cosworth | `escort_wrc_00` | `escort_wrc_98` |
| Mazda Eunos Cosmo | `rx7_rz_00` | `rx7_rz_eu_92` |
| BMW E30 M3, 850i | `_328ci_00` | `m3_04` |
| BMW M4 F82 | `supra_rz_97` | `m3_csl_03` |
| Fox / Roush Mustang | `mustang_svt_cobrar_00` | `mustang_svt_cobrar_00` |
| NASCAR-style cars | `camaro_race_00` (`category = race`) | `camaro_race_00` (`category = racing`) |

Pick a donor with the same drive layout and engine type: it supplies the sound, suspension geometry, brakes, tyre
compounds and the tune shop's parts. Always check the label exists on that disc (`gt3tool car`, `gt4tool cardb`).

## Category pitfall

Some older kit cars wrote `category = tuning` for both games. GT4R reads it as Tuning; **GT3R has no tuning
category and quietly treats it as production**. Likewise `racing` in a GT3R file becomes production, not race.
Write each game's own word: `production`/`race`/`rally` for GT3R, `normal`/`racing`/`tuning`/`concept` for GT4R.

## Body differences (optional)

The glb format is the same, but GT4R's renderer shows blended glass lighter. For tinted race-car glass, some kit
cars (BMW M4, 850i, Corvette C8.R) export a second body for GT4R with **higher glass alpha** (e.g. glass 0.65 and
lamp covers 0.55 for GT4R, against 0.40 / 0.30 for GT3R) and copy it in as the same file name, so the car files
stay identical. Most cars don't need this.

## Makers

A car joins the disc's dealer for its `maker` when that game has one. When it doesn't, the mod brings
`makers/<key>.ini` (file name = maker key). GT3 lacks many makers that GT4 has (Ferrari, De Tomaso...), so GT3R mods
more often need a maker file. GT4R accepts a GT3R-style `region =` line, so one maker file *can* serve both, but
writing `country =` for GT4R lets you use its wider list (DE, KR, NL, SE, ES have no GT3 region).

## Converting a one-game mod

`gtcarport` (GT Mod Manager) converts a GT4R car mod for GT3R with the player's GT3 disc (picking a donor and
mapping the category). It works, but a hand-made pair, as above, gets a donor chosen for each disc and its own
screenshots.
