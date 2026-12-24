"""The scripts that write stl/ and 3mf/: they make the committed files again and delete nothing they did not make."""

from __future__ import annotations

import contextlib
import io
import re
import shutil
import sys
import unittest
import zipfile
from fnmatch import fnmatch
from pathlib import Path
from unittest import mock

from common import PROJECTS, ROOT, SCRIPTS, gcode, orca_file, rebuild_list, run, settings, temp_folder

import build_3mf as b

PRESETS = b.Profiles(SCRIPTS / "bbl_profiles" / b.TAG, b.TAG)
SAVED = (2026, 10, 7, 3, 27, 12)    # a slicer dates what is in a project with the time of saving
NO_SCRIPT = {f"stl/0.2/orange_pa_pattern/pa_K0.0{k}.stl"    # left over from an older pattern
             for k in ("08", "16", "24", "32", "48", "56", "64", "72")}


def content(repo: Path) -> dict[str, object]:
    """What every part and project holds."""
    found: dict[str, object] = {}
    for p in (p for d in ("stl", "3mf") for p in (repo / d).rglob("*") if p.is_file()):
        name, data = p.relative_to(repo).as_posix(), p.read_bytes()
        if zipfile.is_zipfile(p) and not b.saved_by(p):     # how well it is packed depends on the version of zlib
            with zipfile.ZipFile(p) as z:
                found[name] = [(n, z.read(n)) for n in z.namelist()]
        elif p.name.startswith("flowrate_"):    # the corners only: orca_file() cannot give the normals to the last digit
            found[name] = [data[i + 12:i + 48] for i in range(84, len(data), 50)]
        else:
            found[name] = data
    return found


def changes(before: dict[str, object], after: dict[str, object]) -> list[str]:
    return sorted(n for n in before.keys() | after.keys() if before.get(n) != after.get(n))


class FullRebuild(unittest.TestCase):
    """The commands under "Rebuild" in the README and the two flow scripts, run once in a copy of the repo. There every
    part and project that a script writes is empty at first, so that a script has to write it again."""

    @classmethod
    def setUpClass(cls):
        repo = temp_folder(cls)
        for d in ("stl", "3mf", "docs", "tests-src"):
            shutil.copytree(ROOT / d, repo / d, ignore=shutil.ignore_patterns("__pycache__"))
        cls.before = content(repo)
        empty = {n for n in cls.before.keys() - NO_SCRIPT if n.endswith((".stl", ".3mf")) and not b.saved_by(repo / n)}
        for n in empty:
            (repo / n).write_bytes(b"")
        cls.runs, cls.lost, cls.wrote = {}, {}, {}
        for script, *args in [("flow_ratio_coarse.py", orca_file("coarse", repo / "pass1.3mf")),
                              ("flow_ratio_fine.py", orca_file("fine", repo / "pass2.3mf")),
                              *((script,) for script in rebuild_list("README.md"))]:
            cls.runs[script] = run(repo, script, *args)
            cls.lost[script] = sorted(n for n in cls.before if not (repo / n).is_file())
            cls.wrote[script] = {n for n in empty if (repo / n).is_file() and (repo / n).stat().st_size}
            empty -= cls.wrote[script]
        cls.after = content(repo)

    def test_every_script_succeeds(self):
        self.assertIn("build_3mf.py", self.runs)
        for script, r in self.runs.items():
            self.assertEqual(0, r.returncode, f"{script}:\n{r.stdout}")

    def test_no_script_deletes_a_file(self):
        self.assertEqual({}, {script: lost for script, lost in self.lost.items() if lost})

    def test_every_file_is_written_as_it_was(self):
        self.assertEqual([], changes(self.before, self.after), "A part that no script writes belongs in NO_SCRIPT.")

    def test_r_projects_come_from_the_script_in_the_table(self):
        table = re.findall(r"^\| `(R[^`]+)`(?:, (0\.[24]))? \|[^|]*\| `(\w+\.py)` \|",
                           (ROOT / "docs/3mf-projects.md").read_text(encoding="utf-8"), re.M)
        for script, names in self.wrote.items():
            for p in (Path(n) for n in names if Path(n).name.startswith("R")):
                named = [s for project, nozzle, s in table if fnmatch(p.stem, project) and nozzle in ("", p.parent.name)]
                self.assertEqual([script], named, f"{script} writes {p.name}, the table says {named}")

    def test_quality_check_covers_every_part(self):
        parts = sum(n.endswith(".stl") for n in self.after)
        self.assertRegex(self.runs["qa_check.py"].stdout, rf"\n{parts} files, \d+ checks passed, 0 failed")


class Builder(unittest.TestCase):
    def setUp(self):
        self.root = temp_folder(self)
        self.out = self.root / "3mf"
        (self.out / "0.2").mkdir(parents=True)

    def main(self, *args, **replace) -> str:
        """Run build_3mf.py on the parts of the repo, with an output folder of its own."""
        text = io.StringIO()
        with mock.patch.multiple(b, ROOT=self.root, OUT=self.out, **replace), \
                mock.patch.object(sys, "argv", ["build_3mf.py", *map(str, args)]), contextlib.redirect_stdout(text):
            b.main()
        return text.getvalue()

    def main_without_building(self, *args, **replace) -> str:
        return self.main("--profiles", PRESETS.base, *args, validate=lambda *_: [],
                         build_project=lambda *_: {"objects": [], "filament": ""}, **replace)

    def build_cube(self, dest: Path):
        stl = ROOT / "stl/0.2/cube_20mm_0.2.stl"
        b.build_project(PRESETS, b.Project("0.2", "cube", [b.Obj(stl, "cube")]), "02.08.02.61", dest)

    def project(self, name: str, date=b.ZIP_DATE) -> Path:
        """A project of the scripts, but packed without compression. With the date SAVED it is one that OrcaSlicer saved."""
        dest = self.out / "0.2" / name
        self.build_cube(dest)
        with zipfile.ZipFile(dest) as z:
            entries = {n: z.read(n) for n in z.namelist()}
        if date == SAVED:
            model = "3D/3dmodel.model"
            entries[model] = entries[model].replace(b"<metadata", b'<metadata name="OrcaSlicer">2.5.0</metadata>\n <metadata', 1)
        with zipfile.ZipFile(dest, "w") as z:
            for n, data in entries.items():
                z.writestr(zipfile.ZipInfo(n, date), data)
        return dest

    def test_only_its_own_leftover_towers_are_removed(self):
        stale = self.project("temp_tower_300-290_0.2.3mf")
        saved = self.project("temp_tower_my-changes.3mf", SAVED)
        other = self.project("R6_matte-purple_pa-tower_0.2.3mf")
        self.main_without_building()
        self.assertEqual([False, True, True], [p.exists() for p in (stale, saved, other)])

    def test_failed_build_removes_nothing(self):
        shutil.copytree(ROOT / "3mf", self.out, dirs_exist_ok=True)
        before = content(self.root)
        (self.root / "empty/machine").mkdir(parents=True)
        with self.assertRaisesRegex(SystemExit, "not found under"):
            self.main("--profiles", self.root / "empty", "--tag", "v0.0.0")
        self.assertEqual([], changes(before, content(self.root)))

    def test_studio_check_covers_every_tower(self):
        checked = []
        self.main_without_building("--studio", "bambu-studio.exe",
                                   studio_slice_check=lambda _exe, f, _gcodes, _dir: checked.append(f.name) or [])
        towers = [p.name for p in PROJECTS if "M104" in gcode(p)]
        self.assertGreater(len(towers), 10)
        self.assertEqual(sorted(towers), sorted(checked))

    def test_project_saved_from_a_slicer_is_kept(self):
        saved = self.project("cube_20mm_0.2.3mf", SAVED)
        before = saved.read_bytes()
        self.assertRegex(self.main_without_building(), r"cube_20mm_0\.2\.3mf +kept: saved by OrcaSlicer 2\.5\.0")
        with self.assertRaises(SystemExit) as end, contextlib.redirect_stdout(io.StringIO()) as text:
            self.build_cube(saved)          # the way the scripts for R4 to R13 do it
        self.assertEqual(0, end.exception.code)
        self.assertIn("cube_20mm_0.2.3mf kept: saved by OrcaSlicer 2.5.0", text.getvalue())
        self.assertEqual(before, saved.read_bytes())

    def test_project_with_the_same_content_is_not_touched(self):
        """Another version of zlib packs the same content into other bytes. Git would show that as a change."""
        dest = self.project("cube.3mf")
        before = dest.read_bytes()
        self.build_cube(dest)
        self.assertEqual(before, dest.read_bytes())

    def test_damaged_project_is_written_again(self):
        good = (ROOT / "3mf/0.2/cube_20mm_0.2.3mf").read_bytes()
        dest = self.out / "0.2/cube.3mf"
        for damaged in (good[:len(good) // 2], b""):
            dest.write_bytes(damaged)
            self.build_cube(dest)
            with zipfile.ZipFile(dest) as z:
                self.assertIsNone(z.testzip())

    def test_unknown_setting_stops_the_build(self):
        with self.assertRaisesRegex(SystemExit, "not a process or filament setting: spiral_vase"):
            b.project_settings(PRESETS, "0.2", "Generic PLA @BBL A1 0.2 nozzle", "PLA", {"spiral_vase": "1"}, "0")


class ChangedSettings(unittest.TestCase):
    def test_each_is_listed_for_the_preset_it_belongs_to(self):
        """When a project is opened, a slicer resets every changed setting that is not in the list of its own preset."""
        names = {"printer_settings_id", "print_settings_id", "filament_settings_id"}
        projects = [p for p in PROJECTS if not b.saved_by(p)]
        self.assertTrue(projects)
        for p in projects:
            cfg = settings(p)
            presets = [("process", cfg["print_settings_id"]), ("filament", cfg["filament_settings_id"][0]),
                       ("machine", cfg["printer_settings_id"])]
            for (kind, name), listed in zip(presets, cfg["different_settings_to_system"], strict=True):
                stock, listed = PRESETS.resolve(kind, name), set(listed.split(";")) - {""}
                own = stock.keys() - names | (b.VECTOR_KEYS if kind == "filament" else set())
                self.assertLessEqual({k for k in own if cfg.get(k) != stock.get(k)}, listed, f"{p.name}, {kind}")
                self.assertLessEqual(listed, own, f"{p.name}, {kind}")


if __name__ == "__main__":
    unittest.main()
