<img src="assets/icon.svg" width="64" height="64" alt="">

# A1Calibration

Calibration parts and ready-made slicer projects for a Bambu Lab A1 with a 0.2 mm and a 0.4 mm nozzle. The notes behind them and the Python scripts that build them are here too.

Created in [T3 Code](https://t3.codes).

## Folders

- `stl/`: the parts, in one folder per nozzle.
- `3mf/`: projects with the parts placed and the settings applied, in one folder per nozzle.
- `docs/`: how to print and read each test, the filament settings, the results, and an OrcaSlicer filament preset to import.
- `research/`: the source notes.
- `tests-src/`: the scripts that build and check the parts, and two that talk to the printer.
- `tests/`: automatic tests for the scripts and the docs.

## Where to start

- [docs/README-tests.md](docs/README-tests.md): index of all parts.
- [docs/3mf-projects.md](docs/3mf-projects.md): index of the projects and how to open them.
- [docs/filament-settings.md](docs/filament-settings.md): start values for each filament. Section 7 is the order of the tests.
- [docs/reference-offset-method.md](docs/reference-offset-method.md): one filament is measured fully, and the others start from its values. Section 2.4 holds the results.
- [research/07-review-and-master-procedure.md](research/07-review-and-master-procedure.md): the full procedure. It corrects notes 01 to 06. Notes 10 to 12 are corrected in section 8 of the filament settings.

## Print a test

1. Open the `.3mf` from the folder of the nozzle that is in the printer. Open it as a project, not as geometry only.
2. Check the filament and the plate. The projects are set to the Textured PEI plate.
3. Slice and print.

The projects were written for Bambu Studio 2.08.02.61. Several R projects need OrcaSlicer, because Bambu Studio ignores their pressure advance value. R13 also needs a script after slicing. The table is in [docs/3mf-projects.md](docs/3mf-projects.md#the-r-projects).

## Results so far

0.2 mm nozzle, ELEGOO Matte PLA purple:

- Temperature: 190 °C, first layer 210 °C, bed 60 °C.
- Flow ratio: 1.03 from the coarse pass. The fine pass is still to do.
- Max volumetric speed: at least 3.0 mm³/s. The preset is capped at 2.5.
- Pressure advance: K about 0.04, provisional. The preset file still has 0.10.
- Running clearance: 0.05 mm per side.

No results for the 0.4 mm nozzle are recorded yet.

## Setup

The scripts need Python 3.10 or newer. Run these commands in the project folder.

Windows:

```
py -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

Linux and macOS:

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The docs use the Windows path `.venv/Scripts/python`. On Linux and macOS, use `.venv/bin/python` instead.

## Rebuild

Run the scripts in this order:

```
.venv/Scripts/python -I tests-src/dimensional.py
.venv/Scripts/python -I tests-src/temp_stringing.py
.venv/Scripts/python -I tests-src/temp_tower_compact.py
.venv/Scripts/python -I tests-src/overhang_bridge_detail.py
.venv/Scripts/python -I tests-src/cube.py
.venv/Scripts/python -I tests-src/build_3mf.py
.venv/Scripts/python -I tests-src/mvs_tower.py
.venv/Scripts/python -I tests-src/pa_tower.py
.venv/Scripts/python -I tests-src/pa_extreme.py
.venv/Scripts/python -I tests-src/r10_dim04_purple.py
.venv/Scripts/python -I tests-src/orange_flow.py
.venv/Scripts/python -I tests-src/orange_pa.py
.venv/Scripts/python -I tests-src/orange_pa_pattern.py
.venv/Scripts/python -I tests-src/qa_check.py
```

- `flow_ratio_coarse.py` and `flow_ratio_fine.py` also need a file from OrcaSlicer: [docs/3mf-projects.md](docs/3mf-projects.md#the-r-projects) says which.
- `qa_check.py` checks every part, so it comes last.
- If nothing was edited, `git status` stays clean. If a part or project does change, look at the difference before you print it.
- The projects take their presets from an installed Bambu Studio first. If that is not version 2.08.02.61, they can change. To use the presets in this repo instead, set `BAMBU_PROFILES` to `tests-src/bbl_profiles/v02.08.02.61`.

The tests work in a temporary folder and leave the repo as it is:

```
.venv/Scripts/python -m unittest discover -s tests
```

## Print over the network

`tests-src/lan_print.py` sends a sliced file to the printer without opening a slicer. `tests-src/lan_cam.py` saves one picture from the printer's camera as `cam.jpg`.

- Both read the printer's address, serial number and access code from the settings file of OrcaSlicer. On Windows they know where it is. On other systems, set `ORCA_CONF` to the path of `OrcaSlicer.conf`.
- Both remember the printer's certificate in `~/.a1cal_printer_pins.json`. Delete that file after a reset of the printer.
- `lan_print.py --status` only reads.
- `lan_print.py FILE.gcode.3mf` uploads the file and starts a real print at once. It uses the external spool, not the AMS, and the textured plate.

Put sliced files in `sliced/`. Git ignores that folder.
