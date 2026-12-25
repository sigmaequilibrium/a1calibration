# Ready-to-open projects (`3mf/`)

`3mf/0.4/` and `3mf/0.2/` hold the projects, written for Bambu Studio: one per test STL, plus the R projects. Each project already has the printer, process and filament presets selected, the part placed on the plate, the per-test settings from `docs/tests-*.md` applied to the object, and, for the temperature towers, the `M104` temperature changes on the layer slider. Open the file, check the filament, slice, print.

**Some R projects only work as intended in OrcaSlicer, and R13 needs one more step after slicing.** The table is in [The R projects](#the-r-projects).

Generator: `tests-src/build_3mf.py`. Rebuild everything after the STLs change:

```
.venv/Scripts/python -I tests-src/build_3mf.py
```

The script writes its own projects again from whatever STLs are in `stl/`, and removes temperature-tower projects whose STL is gone. It leaves two kinds of project alone and says so: those of the other scripts (R4 to R13), and those saved from a slicer, such as the 0.2 R1. To get the generated version of a saved project, rename or delete the saved one first. If you do that with the 0.2 R1, change its row in the table of the R projects too.

It picks up every `temp_tower_<hot>-<cold>_<n>.stl`, so new tower ranges get projects automatically. It takes the M104 heights from `tests-src/temp_stringing.py` (the same function that prints the `--markdown` tables) and checks them against that table. Any STL it has no rule for is listed as `skipped` at the end of the run.

Optional headless check, if Bambu Studio is installed: this also slices every tower project with the Bambu Studio command line and confirms each `M104` is on the right layer of the G-code.

```
.venv/Scripts/python -I tests-src/build_3mf.py --studio "C:/Program Files/Bambu Studio/bambu-studio.exe"
```

## What is in each project

| Project (per nozzle) | Filament preset | Per-object settings (the object's gear icon in the object list) |
|---|---|---|
| `dim01_first-layer-squares_*` | Generic PLA | walls 2, brim off. The part is one layer thick (0.20 / 0.10, same as the first layer) |
| `dim02_xy-gauge-100-20_*` | Generic PLA | walls 5 (0.4) / 8 (0.2), infill 15 %, brim off |
| `dim03_hole-peg-gauge_*` | Generic PLA | walls 3 / 4, infill 15 %, seam Aligned, brim off |
| `dim04_fit-clearance-*` | Generic PLA | walls 3 / 4, infill 15 %, brim off |
| `dim05_elephant-foot_*` | Generic PLA | walls 6 / 8, brim off |
| `dim-combo_02-03-05_*` | Generic PLA | dim02 + dim03 + dim05 on one plate, each with its own settings above |
| `overhang_angles_*`, `bridge_spans_*` | Generic PLA | supports off |
| `min_feature_*` | Generic PLA | **two copies**: "ARACHNE" (wall generator Arachne) and "CLASSIC thin-wall-off" (Classic, Detect thin wall off). X-Y hole and contour compensation are 0 on both |
| `verify_combo_*` | Generic PLA | none. Use your final presets unchanged |
| `cube_20mm_*` | Generic PLA | walls 3 / 4, infill 15 %, brim off |
| `stringing_pins_*`, `retraction_coupon_*` | Generic PLA | walls 2, supports off |
| `temp_tower_<hot>-<cold>_*` | Generic PLA if hot ≤ 240; Generic PETG for 260-220 and 260-230; Generic PETG HF for 270-240 (Rapid PETG, see `docs/filament-settings.md`) | walls 2, infill 15 %, seam Back, brim off, supports off. Filament nozzle temperature and initial-layer temperature = `<hot>`. `M104 S<t>` on the first layer of every block after block 1 |
| `temp_tower_compact_<hot>-<cold>_0.2` | Generic PLA | the same as the other towers, for blocks of 4 mm |

On every object the layer height is set to 0.20 (0.4 nozzle) or 0.10 (0.2 nozzle) and supports are off, except `verify_combo`, which has no overrides.

The presets are the stock system ones:
- Printer: `Bambu Lab A1 0.4 nozzle` with process `0.20mm Standard @BBL A1`.
- Printer: `Bambu Lab A1 0.2 nozzle` with process `0.10mm Standard @BBL A1 0.2 nozzle`.
- Filament: `Generic PLA / PETG / PETG HF @BBL A1` (with ` 0.2 nozzle` for the 0.2 projects).
- Plate type: Textured PEI Plate (the plate the A1 ships with).

All parts are centred on the plate (X 128, Y 128). The combo plates are laid out side by side. The A1 purges and wipes off the plate, so nothing needs to stay clear of a front-left purge area.

`retraction_tower_devmode_0.4.stl` has **no project**. It only works inside Bambu Studio's developer-mode *Calibration > Retraction test*, which a project file cannot switch on. Use the steps in `docs/tests-temp-stringing.md` section 2d.

## The R projects

These are the test runs of [reference-offset-method.md](reference-offset-method.md): R1 to R10 for the reference filament (ELEGOO Matte PLA, purple), R11 to R13 for the orange ELEGOO Rapid PLA+. The filament values are stored in the project itself. R1 and R2 exist for both nozzles, the rest only for the 0.2.

| Project | Test | Generator in `tests-src/` | Nozzle °C (first / other) | K in the file | Slice in |
|---|---|---|---|---|---|
| `R1_matte-purple_dim01_*`, 0.2 | first layer | saved from OrcaSlicer 2.4.2, with its own filament preset | 210 / 210 | 0.08 | OrcaSlicer |
| `R1_matte-purple_dim01_*`, 0.4 | first layer | `build_3mf.py` | 215 / 215 | none | either |
| `R2_matte-purple_temp_tower_*` | temperature tower, 230 → 190 °C | `build_3mf.py` | 230 / 230 | none | either |
| `R4_matte-purple_flow-ratio-coarse_0.2` | flow ratio, −20 to +20 % | `flow_ratio_coarse.py` | 210 / 190 | 0.10 | OrcaSlicer |
| `R4b_matte-purple_flow-ratio-fine_0.2` | flow ratio, 0 to +9 % | `flow_ratio_fine.py` | 210 / 190 | 0.10 | OrcaSlicer |
| `R5_matte-purple_mvs-tower_0.2` | max volumetric speed, 1.0 → 3.0 mm³/s, spiral vase | `mvs_tower.py` | 210 / 190 | 0.10 | OrcaSlicer |
| `R6_matte-purple_pa-tower_0.2` | pressure advance, K 0.060 → 0.140 | `pa_tower.py` | 210 / 190 | per height | either |
| `R6x_matte-purple_pa-extreme_0.2` | does the printer obey `M900 K`: K 0 and 0.5 in turn | `pa_extreme.py` | 210 / 190 | per height | either |
| `R10_matte-purple_dim04_fit-clearance-D3_0.2n` | fit check | `r10_dim04_purple.py` | 210 / 190 | 0.10 | OrcaSlicer |
| `R11_orange-rapid_flow-circle_0.2` | max volumetric speed, 2.0 → 6.0 mm³/s, spiral vase | `orange_flow.py` | 225 / 225 | 0.032 | OrcaSlicer |
| `R12_orange-rapid_pa-tower_0.2` | pressure advance, K 0 → 0.080 | `orange_pa.py` | 225 / 225 | per height | either |
| `R13_orange-rapid_pa-pattern_0.2` | pressure advance pattern, K 0 → 0.080 | `orange_pa_pattern.py` | 225 / 225 | 0.10, set per chevron in the extra step | OrcaSlicer, then the extra step |

**Why OrcaSlicer.** In those projects K (pressure advance) is a filament setting. Bambu Studio 2.08.02.61 ignores that setting for Bambu printers, and OrcaSlicer 2.4.2 applies it. R6, R6x and R12 set K with `M900` on the layer slider, which both slicers write to the G-code. This was read in the source of both programs and not tried out.

**Extra step for R13.** The nine chevrons differ only in K. K is a filament setting, so it cannot be set per object.
1. Slice R13 in OrcaSlicer and export the sliced plate as `.gcode.3mf`. **Label objects** must be on, which is the default (process settings > Others > G-code output, in Advanced mode).
2. Run the script below. It gives every chevron its own K. If it finds no labels, it stops and writes nothing.
3. Print the new file. In the file from step 1, all nine chevrons have K 0.10.

```
.venv/Scripts/python -I tests-src/orange_pa_pattern_post.py IN.gcode.3mf OUT.gcode.3mf
```

**Rebuilding.** Run the script from the table. It writes the project again.
- A project that was saved from a slicer stays as it is, and the script says so.
- The scripts for R4 to R13 also write the STLs of their project. The exception is R10: it uses the dim04 part.
- `flow_ratio_coarse.py` and `flow_ratio_fine.py` also need a file from OrcaSlicer: `resources/calib/filament_flow/flowrate-test-pass1.3mf` for the first and `flowrate-test-pass2.3mf` for the second. They look in `C:/Program Files/OrcaSlicer/`. If OrcaSlicer is installed elsewhere, give the path as an argument. With another file they stop and write nothing.

## Opening a project

1. In Bambu Studio choose **File > Open Project** (or drag the `.3mf` onto the window). If Studio asks how to open it, choose **Open as project**. "Import geometry only" throws the settings and the M104 changes away.
2. Check the printer in the top left. It must match the nozzle that is installed (folder `0.4` or `0.2`).
3. Check the plate type. Change it if you are not using the Textured PEI plate.
4. Check the filament (see the next section), then click **Slice plate**.
5. For a tower, check the layer slider in the Preview tab. Each block start has a marker. Hover over a marker to see its `M104 S…` text. The heights are the "Insert at layer (top Z)" column of the tables in `docs/tests-temp-stringing.md`.
6. When you print or send the job, map filament 1 to the AMS lite slot (or the external spool) that holds your filament.

## Using your own filament preset

The projects use Bambu's Generic presets so they open on any installation. To use your own preset:

1. In the left panel, pick your own preset in the filament 1 drop-down, for example "ELEGOO PLA+ @A1 0.4".
2. **For a tower:** open the filament settings and set *Nozzle temperature* (Initial layer **and** Other layers) to the hottest value of the tower, which is the first number in the file name. The project's own value is lost when you switch presets, because it belongs to the old preset. The base and block 1 print at this temperature.
3. Slice. The `M104` markers are still on the slider.

Switching filament keeps the layer changes. They are stored in the project with the plate (`Metadata/custom_gcode_per_layer.xml`), not in the filament preset. Per-object settings also stay, because they are stored with the object.

Things that **do** affect the M104 changes:
- **Another layer height or process.** The markers stay at their Z values. With a layer height that does not divide the block heights (for example 0.16 or 0.12 on the 0.4 tower), each change moves to the next layer above the marker. Keep 0.20 / 0.10.
- **Variable layer height / adaptive layers.** Leave them off.
- **Deleting and re-importing the tower,** or "Import geometry only". Both lose the markers. Re-open the project instead.
- **Another printer preset** with a different nozzle size. Use the project from the other nozzle folder instead.

You can also save the setup into your presets. Click the save icon next to the filament to store the temperature, but remember that the next tower range needs a different value.

## What Studio shows when it opens

- The filament may show as **modified** (an orange icon or a "*"). For towers that is expected: the only change is the nozzle temperature. You do not need to save it. The R projects change more filament values. R5, R11 and R13 also change process settings: spiral vase in R5 and R11, first-layer speed and brim width in R13.
- The files were written for Bambu Studio **2.08.02.61**. A slightly older 2.x version may show a "this file was saved by a newer version" notice. Click through it; the project still loads. A much older version (1.x) will only import the geometry.
- Thumbnails are not included. Studio draws the plate preview itself after it opens or slices the project.

## How the files are built (for maintenance)

This was checked against the BambuStudio source at tag `v02.08.02.61` (`src/libslic3r/Format/bbs_3mf.cpp`, `src/slic3r/GUI/Plater.cpp`, `src/libslic3r/PresetBundle.cpp`, `src/libslic3r/Preset.cpp`, `src/BambuStudio.cpp`) and against a project that the Bambu Studio 2.08.02.61 command line exported itself.

- **Project vs geometry.** Studio loads settings, per-object settings and `custom_gcode_per_layer.xml` only when `3D/3dmodel.model` has `<metadata name="Application">BambuStudio-…</metadata>`. Without it the file opens as geometry only.
- **Files written:** `[Content_Types].xml`, `_rels/.rels`, `3D/3dmodel.model` (objects as components), `3D/_rels/3dmodel.model.rels`, `3D/Objects/object_N.model` (meshes), `Metadata/model_settings.config` (object names, per-object settings, plate 1), `Metadata/project_settings.config` (presets), `Metadata/slice_info.config` (header only) and, for towers, `Metadata/custom_gcode_per_layer.xml`. Each M104 is entry type 4 ("Custom") with `top_z` = the layer's top Z.
- **Why the full preset values are written.** When Studio loads `project_settings.config`, any key that is missing gets the program's built-in default, **not** the value from the named system preset (`Plater::load_files`: `FullPrintConfig::defaults()` + loaded keys). A partial file would give, for example, an empty start G-code. So the script resolves the stock presets (the `inherits` and `include` chains of the BBL JSON profiles) and writes every value.
  - It also writes the preset names (`printer_settings_id`, `print_settings_id`, `filament_settings_id`), an empty `inherits_group` (meaning "this is the system preset itself") and `different_settings_to_system`. That list names the values that differ from the stock presets: the nozzle temperatures of the towers, and the filament and process settings of the R projects. It has one slot each for process, filament and printer, and a setting counts only in the slot of its own preset.
  - On load, `PresetCollection::load_external_preset` replaces every value that is *not* in that list with the value of your installed system preset. So a newer profile version on your machine wins, and only the listed values stay as a change.
- **Profile source.** The script reads the system profiles from `--profiles DIR`, `$BAMBU_PROFILES`, or `C:/Program Files/Bambu Studio/resources/profiles/BBL`. If none of these exists, it reads the cache `tests-src/bbl_profiles/v02.08.02.61/`, which it downloads from GitHub on first use. The cached files are identical to those in the 2.08.02.61 Windows release. Use `--tag` to fetch another release. If the installed Bambu Studio is another version, a rebuild can change the projects. To avoid that, set `BAMBU_PROFILES` to the cache folder.

## Verification status

Checked by the script on every run:
- the zip file is intact and every XML file is well formed;
- every mesh has the same vertex and triangle count as its STL;
- every part sits on Z = 0 and lies inside the 256 × 256 plate;
- every M104 height lies on a layer boundary (first layer = layer height), lies inside the part, and equals the `temp_stringing.py --markdown` table (except for the compact tower, which `--markdown` does not print).

Checked once with the **Bambu Studio 2.08.02.61 command line** (official Windows release, run headless, not installed):
- every project opens and slices without errors;
- in every tower's G-code, each `M104 S<t>` appears under `; CUSTOM_GCODE` on the layer whose `; Z_HEIGHT` is the table value, and the preset temperature is the hottest one;
- the per-object wall count takes effect: dim02 slices with no sparse infill.

It is not recorded whether the R projects were part of that check.

**Not tested:** opening the projects in the Bambu Studio *GUI*. The GUI uses the same 3MF reader as the command line, but its preset handling (the "modified" filament and the sync to your installed presets) was only checked by reading the source. The first time you open a project, look at the filament temperature and the slider markers before you print. In R5 and R11, also check that **Spiral vase** is on (process settings > Others > Special mode).
