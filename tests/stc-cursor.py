"""Check compiled Sound Tracker cursor boundaries without music assets."""
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import runpy

ROOT = Path(__file__).resolve().parents[1]
convert = runpy.run_path(str(ROOT / "scripts/tracker_import.py"))["convert"]
pt = runpy.run_path(str(ROOT / "tools/pt3/inspect_pt3.py"))


def render(path, start, size):
    # One position, one 32-line sample and ascending ornament, one held note.
    header = pack("<BHHH", 1, 126, 129, 162).ljust(27, b"\0")
    sample = bytes([1]) + bytes([15, 128, 0]) * 32 + bytes([start, size])
    order = bytes([0, 1, 0])
    ornament = bytes(range(33))
    pattern = pack("<BHHHB", 1, 170, 170, 170, 255)
    path.write_bytes(header + sample + order + ornament + pattern + bytes([97, 112, 224, 24, 255]))
    song = pt["validate"](convert(path), archive=True)
    player = pt["Player"](song)
    player.begin_row(0, next(song.rows())[3])
    out = []
    for _ in range(64):
        player.tick()
        voice = player.voices[0]
        out.append(player.periods.index(voice.period) - 25 if voice.amplitude else None)
    return out


with TemporaryDirectory() as temp:
    path = Path(temp) / "held.stc"
    assert render(path, 0, 0) == list(range(31)) + [None] * 33
    assert render(path, 32, 6) == list(range(32)) + [None] * 32
    assert render(path, 3, 5) == list(range(31)) + (list(range(2, 8)) * 6)[:33]
    assert render(path, 29, 0) == list(range(31)) + [28] * 33
print("STC cursor OK")
