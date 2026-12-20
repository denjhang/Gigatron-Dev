"""Reproduce the local MSX1 decompilation and check two ROM routines with Ghidra."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "build/volleyball"
ROM = ROOT / "games/Attack Four Volleyball (Japan).rom"
SHA1 = "c5f1897c416f62cd58cd6257282e3428155cd698"


def check_probes(folder):
    def rows(name):
        with (folder / name).open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            next(reader)
            return [tuple(map(int, row)) for row in reader]

    expected = []
    for direction, dx in [(1, 4), (2, -4)]:
        for tick, z in enumerate([6, 8, 9, 9, 8, 7, 5, 2, 0]):
            x = 128 + dx * tick
            y = [100, 102, 102, 102, 104, 104, 104, 106, 106][tick]
            phase = 2 if 4 <= tick < 8 else 1
            expected.append((direction, tick, x, y, z, phase, tick % 4 + 1,
                             int(tick == 8), y - z, y - z, y))
    if rows("trace.csv") != expected:
        raise ValueError("Unexpected flight, landing or sprite trace")
    if rows("score.csv") != [
        (1, 1, 5, 4, 0, 0, 2, 5, 4, 0, 0, 0, 0),
        (2, 4, 5, 4, 0, 0, 1, 5, 4, 0, 0, 0, 0),
        (1, 2, 14, 14, 0, 0, 1, 15, 14, 0, 0, 0, 0),
        (2, 3, 13, 14, 0, 0, 2, 13, 15, 0, 1, 2, 1),
        (1, 4, 15, 14, 2, 1, 1, 16, 14, 3, 1, 3, 2),
        (2, 1, 14, 15, 1, 2, 2, 14, 16, 1, 3, 4, 2),
    ]:
        raise ValueError("Unexpected service, set or match result")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, default=ROM)
    parser.add_argument("--ghidra", type=Path, default=os.environ.get("GHIDRA_HOME"),
                        help="Ghidra installation root (or set GHIDRA_HOME)")
    args = parser.parse_args()
    image = args.rom.read_bytes()
    if len(image) != 32768 or hashlib.sha1(image).hexdigest() != SHA1:
        parser.error("Expected the verified 32 KiB Japan cartridge")
    if not args.ghidra:
        parser.error("Specify --ghidra or GHIDRA_HOME")
    launcher = args.ghidra / "support" / ("analyzeHeadless.bat" if os.name == "nt" else "analyzeHeadless")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # A plain input filename avoids parentheses in the Windows headless launcher.
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        work = Path(tmp)
        source = work / "attack4.bin"
        source.write_bytes(image)
        cmd = [launcher.resolve(), work, "attack4", "-import", source,
               "-processor", "z80:LE:16:default", "-loader", "BinaryLoader",
               "-loader-baseAddr", "4000", "-scriptPath", HERE,
               "-preScript", "AttackFour.java", "init",
               "-postScript", "ProbeAttackFour.java", work,
               "-postScript", "AttackFour.java", "export", work, "-deleteProject"]
        with (OUTPUT / "headless.log").open("wb") as log:
            subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
        # Headless may exit successfully even when an individual script fails.
        check_probes(work)
        with (work / "functions.tsv").open(encoding="utf-8") as stream:
            functions = list(csv.DictReader(stream, delimiter="\t"))
        names = {f["name"] for f in functions if f["decompiled"] == "true"}
        if not {"cart_start", "advance_ball", "resolve_point_or_sideout", "main_loop"} <= names:
            raise ValueError("Incomplete decompilation. Inspect headless.log")
        for name in ("attack4.lst", "attack4.c", "functions.tsv", "trace.csv", "score.csv"):
            shutil.copyfile(work / name, OUTPUT / name)
        print(f"{len(functions)} functions, 18 ball steps and 6 scoring cases checked in {OUTPUT}")


if __name__ == "__main__":
    main()
