"""Shared by the tests. The scripts write to a temporary folder, never to the repo."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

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


def settings(project: Path) -> dict:
    """The printer, process and filament settings stored in a project."""
    with zipfile.ZipFile(project) as z:
        return json.loads(z.read("Metadata/project_settings.config"))


def gcode(project: Path) -> str:
    """The G-code that a project adds at certain heights (XML), or "" if it has none."""
    with zipfile.ZipFile(project) as z:
        name = "Metadata/custom_gcode_per_layer.xml"
        return z.read(name).decode("utf-8") if name in z.namelist() else ""
