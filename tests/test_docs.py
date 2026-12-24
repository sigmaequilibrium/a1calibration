"""The docs against the files they describe: indexes, tables, links and commands."""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
import unittest
from fnmatch import fnmatch

from common import PROJECTS, ROOT, SCRIPTS, gcode, rebuild_list, settings, temp_folder

import qa_check

PART_INDEX = (ROOT / "docs/README-tests.md").read_text(encoding="utf-8")
PROJECT_INDEX = (ROOT / "docs/3mf-projects.md").read_text(encoding="utf-8")


class Indexes(unittest.TestCase):
    def test_every_part_is_listed(self):
        parts = [p.relative_to(ROOT).as_posix() for p in (ROOT / "stl").glob("*/*.stl")]
        self.assertEqual([], [p for p in parts if f"`{p}`" not in PART_INDEX])
        for folder in (d for d in (ROOT / "stl").glob("*/*") if d.is_dir()):    # one row for a group: "(9 files)"
            rows = [line for line in PART_INDEX.splitlines() if folder.relative_to(ROOT).as_posix() + "/" in line]
            listed = sum(int(n) for row in rows for n in re.findall(r"(\d+) files", row))
            self.assertEqual(len(list(folder.glob("*.stl"))), listed, folder.name)

    def test_every_project_is_listed(self):
        names = [n for cell in re.findall(r"^\| ([^|]+) \|", PROJECT_INDEX, re.M) for n in re.findall(r"`([^`]+)`", cell)]
        patterns = [re.sub(r"<\w+>", "*", n) for n in names]
        self.assertEqual([], [p.stem for p in PROJECTS if not any(fnmatch(p.stem, pattern) for pattern in patterns)])

    def test_r_projects_are_described_as_they_are(self):
        rows = re.findall(r"^\| `(R[^`]+)`(?:, (0\.[24]))? \|.*\| (\d+ / \d+) \| ([^|]+) \| ([^|]+) \|$",
                          PROJECT_INDEX, re.M)
        projects = [p for p in PROJECTS if p.name.startswith("R")]
        self.assertGreater(len(projects), 10)
        for p in projects:
            row = [r for r in rows if fnmatch(p.stem, r[0]) and r[1] in ("", p.parent.name)]
            self.assertEqual(1, len(row), p.name)
            temperatures, k, slicer = row[0][2:]
            cfg = settings(p)
            self.assertEqual("{} / {}".format(cfg["nozzle_temperature_initial_layer"][0], cfg["nozzle_temperature"][0]),
                             temperatures, p.name)
            by_filament = cfg.get("enable_pressure_advance") == ["1"] and "M900" not in gcode(p)
            in_file = cfg["pressure_advance"][0] if by_filament else "per height" if "M900" in gcode(p) else "none"
            self.assertTrue(k.startswith(in_file), f"{p.name}: K is {in_file}, the table says {k}")
            self.assertEqual("OrcaSlicer" if by_filament else "either", slicer.split(",")[0], p.name)   # only Orca uses that K

    def test_both_rebuild_lists_are_complete(self):
        """test_rebuild.py runs the list in the README. The list for the parts leaves out the scripts of the R table."""
        builders = re.findall(r"^\| `R[^|]+\|[^|]+\| `(\w+\.py)` \|", PROJECT_INDEX, re.M)
        self.assertEqual([s for s in rebuild_list("README.md") if s not in builders], rebuild_list("docs/README-tests.md"))

    def test_tower_tables_match_the_projects(self):
        doc = (ROOT / "docs/tests-temp-stringing.md").read_text(encoding="utf-8")
        projects = [p for p in PROJECTS if "M104" in gcode(p)]
        self.assertGreater(len(projects), 10)
        for p in projects:
            rows = qa_check.parse_tower_table(doc, p.stem.removeprefix("R2_matte-purple_") + ".stl")
            self.assertTrue(rows, f"no table for {p.name}")
            self.assertEqual(settings(p)["nozzle_temperature_initial_layer"], [str(rows[0][3])], p.name)
            changes = re.findall(r'top_z="([\d.]+)".* gcode="M104 S(\d+)"', gcode(p))
            self.assertEqual([(insert, code) for *_, insert, code in rows[1:]],
                             [(round(float(z), 2), int(t)) for z, t in changes], p.name)    # a slicer saves 4.6999999


class Text(unittest.TestCase):
    def test_links_lead_somewhere(self):
        def anchors(text: str) -> set[str]:     # the way GitHub makes them from the headings
            return {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", text, re.M)}
        for doc in [ROOT / "README.md", *(ROOT / "docs").glob("*.md"), *(ROOT / "research").glob("*.md")]:
            for link in re.findall(r"\]\((?!https?:)([^)\s]+)\)", doc.read_text(encoding="utf-8")):
                path, _, anchor = link.partition("#")
                target = doc.parent / path if path else doc
                self.assertTrue(target.exists(), f"{doc.name}: {link}")
                if anchor:
                    self.assertIn(anchor, anchors(target.read_text(encoding="utf-8")), f"{doc.name}: {link}")

    def test_run_line_of_a_script_starts_that_script(self):
        for p in SCRIPTS.glob("*.py"):
            doc = ast.get_docstring(ast.parse(p.read_text(encoding="utf-8"))) or ""
            self.assertLessEqual(set(re.findall(r"python -I tests-src/(\w+\.py)", doc)), {p.name})


class Ignored(unittest.TestCase):
    def test_git_ignores_outputs_but_not_parts_and_projects(self):
        repo = temp_folder(self)
        shutil.copy(ROOT / ".gitignore", repo)
        subprocess.run(["git", "init", "-q", repo], check=True)
        outputs = ["cam.jpg", "sliced/part.gcode.3mf", "part.gcode.3mf", "plate_1.gcode", ".venv/x",
                   "tests-src/bbl_profiles/v01.00.00.00/machine/x.json"]
        sources = ["stl/0.2/x.stl", "3mf/0.2/x.3mf", "tests-src/bbl_profiles/v02.08.02.61/machine/x.json"]
        r = subprocess.run(["git", "check-ignore", *outputs, *sources], cwd=repo, stdout=subprocess.PIPE, encoding="utf-8")
        self.assertEqual(outputs, r.stdout.split())


if __name__ == "__main__":
    unittest.main()
