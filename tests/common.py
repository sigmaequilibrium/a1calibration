"""Shared by the tests. The scripts write to a temporary folder, never to the repo."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "tests-src"
PROJECTS = sorted(p for p in (ROOT / "3mf").rglob("*.3mf") if not p.name.endswith(".gcode.3mf"))
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))


def temp_folder(test) -> Path:
    """A new folder that is removed after the test, or after the last test of the class."""
    tmp = tempfile.TemporaryDirectory()
    (test.addClassCleanup if isinstance(test, type) else test.addCleanup)(tmp.cleanup)
    return Path(tmp.name)


def run(repo: Path, script: str, *args) -> subprocess.CompletedProcess:
    """Run a script of `repo` the way the docs do. It gets the presets in the repo, not those of an installed slicer."""
    env = dict(os.environ, BAMBU_PROFILES=str(SCRIPTS / "bbl_profiles" / "v02.08.02.61"))
    return subprocess.run([sys.executable, "-I", "-B", str(repo / "tests-src" / script), *map(str, args)], cwd=repo,
                          env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")


def rebuild_list(doc: str) -> list[str]:
    """The scripts in the list of rebuild commands of a doc, in their order."""
    return re.findall(r"^\.venv/Scripts/python -I tests-src/(\w+\.py)", (ROOT / doc).read_text(encoding="utf-8"), re.M)


def orca_file(kind: str, path: Path) -> Path:
    """A stand-in for OrcaSlicer's file of "coarse" or "fine" flow blocks. The parts in the repo are its blocks, scaled
    from 40 x 30 x 2 mm to 20 x 15 x 1.2 mm. This scales them back."""
    objects = []
    for i, part in enumerate(sorted((ROOT / f"stl/0.2/flow_ratio_{kind}").glob("*.stl"))):
        m, label = trimesh.load(part, force="mesh"), part.name.split("_")[-2]       # flowrate_m20_0.2.stl: label m20
        objects.append(f'<object id="{i + 1}" name="flowrate_{label}">'
                       + "".join('<vertex x="{:.9f}" y="{:.9f}" z="{:.9f}"/>'.format(*v) for v in m.vertices / (0.5, 0.5, 0.6))
                       + "".join('<triangle v1="{}" v2="{}" v3="{}"/>'.format(*f) for f in m.faces) + "</object>")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("3D/3dmodel.model", "\n".join(objects))
    return path


def settings(project: Path) -> dict:
    """The printer, process and filament settings stored in a project."""
    with zipfile.ZipFile(project) as z:
        return json.loads(z.read("Metadata/project_settings.config"))


def gcode(project: Path) -> str:
    """The G-code that a project adds at certain heights (XML), or "" if it has none."""
    with zipfile.ZipFile(project) as z:
        name = "Metadata/custom_gcode_per_layer.xml"
        return z.read(name).decode("utf-8") if name in z.namelist() else ""
