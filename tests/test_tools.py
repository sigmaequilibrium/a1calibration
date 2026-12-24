"""The quality check, the extra step for R13, and the two scripts that need a file from OrcaSlicer."""

from __future__ import annotations

import hashlib
import re
import shutil
import unittest
import zipfile
from pathlib import Path

import trimesh

from common import ROOT, SCRIPTS, orca_file, run, temp_folder

BLOCK = "stl/0.2/flow_ratio_coarse/flowrate_0_0.2.stl"


class Tree(unittest.TestCase):
    """A repo that holds only the scripts and the doc they read."""

    def setUp(self):
        self.repo = temp_folder(self)
        (self.repo / "docs").mkdir()
        shutil.copy(ROOT / "docs/tests-temp-stringing.md", self.repo / "docs")
        shutil.copytree(SCRIPTS, self.repo / "tests-src", ignore=shutil.ignore_patterns("__pycache__", "bbl_profiles"))

    def outputs(self) -> list[str]:
        return sorted(p.name for d in ("stl", "3mf") for p in (self.repo / d).rglob("*") if p.is_file())


class QualityCheck(Tree):
    def check(self, *parts: tuple[str, bytes]):
        for name, data in parts:
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_bytes(data)
        return run(self.repo, "qa_check.py")

    def test_broken_files_fail_wherever_they_are(self):
        good = (ROOT / BLOCK).read_bytes()
        hole = bytearray(good[:-50])        # one triangle less: a hole in the surface
        hole[80:84] = (int.from_bytes(good[80:84], "little") - 1).to_bytes(4, "little")
        for data in (bytes(hole), good[:900], b""):
            for name in ("stl/0.2/flow_ratio_coarse/flowrate_5_0.2.stl", "stl/0.4/part.stl"):
                r = self.check((BLOCK, good), (name, data))
                self.assertEqual(1, r.returncode, r.stdout)
                self.assertRegex(r.stdout, rf"{re.escape(name)}\n  \[FAIL\]")
                self.assertRegex(r.stdout, rf"{re.escape(BLOCK)}\n  \[PASS\]")
                (self.repo / name).unlink()

    def test_flow_block_must_fit_the_layers_except_for_its_label_tab(self):
        m = trimesh.load(ROOT / BLOCK, force="mesh")
        m.apply_scale([1, 1, 1.05])
        r = self.check((BLOCK, m.export(file_type="stl")))
        self.assertEqual(1, r.returncode, r.stdout)
        self.assertIn("off the 0.1 mm layer grid", r.stdout)

    def test_tower_must_match_the_table_in_the_doc(self):
        name = "stl/0.2/temp_tower_compact_230-190_0.2.stl"
        doc = self.repo / "docs/tests-temp-stringing.md"
        text = doc.read_text(encoding="utf-8")
        self.assertEqual(0, self.check((name, (ROOT / name).read_bytes())).returncode)
        for wrong in (text.replace("| 4.70 | `M104 S225`", "| 6.70 | `M104 S225`"), text.replace(Path(name).name, "x.stl")):
            doc.write_text(wrong, encoding="utf-8")
            self.assertEqual(1, run(self.repo, "qa_check.py").returncode)


class PatternPost(Tree):
    """orange_pa_pattern_post.py gives each chevron of the sliced R13 its own K."""

    def post(self, gcode: str, out: str = "out.gcode.3mf"):
        src, dst = self.repo / "in.gcode.3mf", self.repo / out
        with zipfile.ZipFile(src, "w") as z:
            z.writestr("Metadata/plate_1.gcode", gcode)
            z.writestr("Metadata/plate_1.gcode.md5", "old")
            z.writestr("Metadata/plate_1.png", b"picture")
        return run(self.repo, "orange_pa_pattern_post.py", src, dst), dst

    def test_every_label_gets_its_k(self):
        for end, out in (("\n", "out.gcode.3mf"), ("\r\n", "out.gcode.3mf"), ("\n", "in.gcode.3mf")):    # or in place
            labels = [f"; printing object pa_K0.0{i}0 id:{i} copy 0{end}" for i in range(9)]
            r, dst = self.post("G28\n" + "G1 X1\n".join(labels) + "G1 X2\n", out)
            self.assertEqual(0, r.returncode, r.stdout)
            with zipfile.ZipFile(dst) as z:
                gcode = z.read("Metadata/plate_1.gcode")
                self.assertEqual(hashlib.md5(gcode).hexdigest().upper().encode(), z.read("Metadata/plate_1.gcode.md5"))
                self.assertEqual(b"picture", z.read("Metadata/plate_1.png"))
            for i, label in enumerate(labels):
                self.assertIn(f"{label}M900 K0.0{i}0 L1000 M10\n".encode(), gcode)
            self.assertEqual(9, gcode.count(b"M900"))

    def test_without_labels_it_fails_and_writes_nothing(self):
        r, dst = self.post("G28\nG1 X1\n")
        self.assertEqual(1, r.returncode)
        self.assertIn("nothing written", r.stdout)
        self.assertFalse(dst.exists())


class FlowBlocks(Tree):
    """flow_ratio_coarse.py and flow_ratio_fine.py with a wrong file. test_rebuild.py runs them with the right one."""

    def test_wrong_or_missing_file_writes_nothing(self):
        coarse, fine = (orca_file(kind, self.repo / f"{kind}.3mf") for kind in ("coarse", "fine"))
        no_blocks = ROOT / "3mf/0.2/cube_20mm_0.2.3mf"
        for script, name, others in (("flow_ratio_coarse.py", "flowrate-test-pass1.3mf", (fine, no_blocks)),
                                     ("flow_ratio_fine.py", "flowrate-test-pass2.3mf", (coarse, no_blocks))):
            for path, message in (*((other, f"{other} is not {name}") for other in others),
                                  ("missing.3mf", f"missing.3mf not found: pass the path of {name}")):
                r = run(self.repo, script, path)
                self.assertEqual(1, r.returncode, r.stdout)
                self.assertIn(message, r.stdout)
                self.assertEqual([], self.outputs())


if __name__ == "__main__":
    unittest.main()
