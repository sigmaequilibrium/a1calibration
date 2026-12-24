"""Insert `M900 K<k> L1000 M10` after each '; printing object pa_K<k>' comment in a sliced .gcode.3mf.
Slice R13 in OrcaSlicer with "Label objects" on: Bambu Studio does not write these comments for Bambu printers.
Usage: orange_pa_pattern_post.py IN.gcode.3mf OUT.gcode.3mf"""
import hashlib, re, sys, zipfile

if len(sys.argv) != 3:
    sys.exit("usage: orange_pa_pattern_post.py IN.gcode.3mf OUT.gcode.3mf")
src, dst = sys.argv[1:3]
with zipfile.ZipFile(src) as z:
    files = {i.filename: z.read(i.filename) for i in z.infolist()}      # all of it first: OUT may be the same file as IN
g = files["Metadata/plate_1.gcode"].decode()
g, n = re.subn(r"(; printing object pa_K([0-9.]+) id:\d+ copy \d+\r?\n)", lambda m: f"{m.group(1)}M900 K{m.group(2)} L1000 M10\n", g)
if not n:
    sys.exit(f"no '; printing object pa_K...' comment in {src}, nothing written: slice R13 in OrcaSlicer with Label objects on")
print("inserted", n)
files["Metadata/plate_1.gcode"] = g.encode()
if "Metadata/plate_1.gcode.md5" in files:
    files["Metadata/plate_1.gcode.md5"] = hashlib.md5(g.encode()).hexdigest().upper().encode()
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
    for name, d in files.items():
        z.writestr(name, d)
