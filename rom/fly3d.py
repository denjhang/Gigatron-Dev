"""Build the Fly terrain ROM in a temporary copy of the verified 128k7s8 core."""
import argparse
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = runpy.run_path(str(HERE / "rebuild.py"))
OUT = ROOT / "build/rom-lab"


def build(source, work):
    BASE["stage"](source, work)
    core = work / "Core/dev.asm.py"
    original = core.read_text("utf8")
    anchor = "trampoline()\n\n#-----------------------------------------------------------------------\n#\n#  $0a00 ROM page 10"
    assert original.count(anchor) == original.count("\nend()\n") == 1
    marker = """
assert 0x0900 <= pc() <= 0x09f0
fillers(until=0xf0)
for value in b'GTR\\x01\\x08V\\x01': ld(value)
"""
    native = (HERE / "fly3d_native.py").read_text("utf8")
    native += "\n" + (HERE / "fly3d_fast.py").read_text("utf8")
    core.write_text(original.replace(anchor, marker + anchor).replace(
        "\nend()\n", "\n" + native + "\nend()\n"), "utf8")
    apps = ["Loader=Apps/Loader/Loader.gt1z", "SpiSd=Apps/SpiCard/system7.gt1z",
            "Main=Apps/Loader/Loader.gt1z", "Reset=Core/Reset.gcl"]
    command = [sys.executable, "-I", "-B", "-X", "utf8", "-c", BASE["DRIVER"],
               '-DROMNAME="fly3d.rom"', '-DDISPLAYNAME="128k7s8"',
               "-DWITH_128K_BOARD=1", "-DWITH_AUDIO_BITS=8", *apps]
    result = subprocess.run(command, cwd=work, stdout=subprocess.PIPE)
    if result.returncode:
        sys.stdout.buffer.write(result.stdout[-1200:])
        raise SystemExit(result.returncode)
    for ext in (".lst", ".rom"):
        name = "fly3d" + ext
        data = (work / name).read_bytes()
        (OUT / name).write_bytes(data)
    print("fly3d.rom", len(data), sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / ".local/rom/source")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        build(args.source, Path(folder))
