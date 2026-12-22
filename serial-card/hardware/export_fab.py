"""Writes the JLCPCB order files to fab/. Needs kicad-cli on PATH."""

import csv
import subprocess
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
BOARD = HERE / "serial-card.kicad_pcb"
FAB = HERE / "fab"
LAYERS = "F.Cu,B.Cu,F.Paste,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts"

# JLCPCB's library rotates this part relative to KiCad's footprint.
ROTATION_OFFSETS = {"U1": 270}


def kicad(*args):
    subprocess.run(["kicad-cli", *map(str, args)], check=True, stdout=subprocess.DEVNULL)


FAB.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    gerbers = tmp / "gerbers"
    gerbers.mkdir()
    kicad("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", gerbers, BOARD)
    kicad("pcb", "export", "drill", "--excellon-separate-th", "-o", f"{gerbers}/", BOARD)
    with zipfile.ZipFile(FAB / "gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(gerbers.iterdir()):
            z.write(file, file.name)

    bom = FAB / "bom.csv"
    kicad(
        "sch", "export", "bom", "--exclude-dnp",
        "--fields", "MPN,Reference,Footprint,LCSC Part #",
        "--labels", "Comment,Designator,Footprint,LCSC Part #",
        "--group-by", "LCSC Part #", "--ref-range-delimiter", "",
        "-o", bom, HERE / "serial-card.kicad_sch",
    )
    with bom.open(encoding="utf-8") as f:
        placed = {ref for row in csv.DictReader(f) for ref in row["Designator"].split(",")}

    raw = tmp / "positions.csv"
    kicad("pcb", "export", "pos", "--format", "csv", "--units", "mm", "-o", raw, BOARD)
    with raw.open(encoding="utf-8") as src, (FAB / "positions.csv").open("w", newline="") as dst:
        out = csv.writer(dst, lineterminator="\n")
        out.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for row in csv.DictReader(src):
            if row["Ref"] in placed:
                rotation = (float(row["Rot"]) + ROTATION_OFFSETS.get(row["Ref"], 0)) % 360
                out.writerow([row["Ref"], row["PosX"], row["PosY"], row["Side"], f"{rotation:g}"])
