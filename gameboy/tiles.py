# SPDX-License-Identifier: MPL-2.0
"""Pack the FM-1 display font into the diagnostic cartridge's own tiles."""

from pathlib import Path
import re

HERE = Path(__file__).resolve().parents[1]
DEST = HERE / "build/chipcheck"
source = (HERE / "fm1/pixels.h").read_text()
tiles = bytearray(256 * 16)
glyphs = {32: [0] * 8}
for char, rows in re.findall(r"\['(.)'\]\s*=\s*\{([\d, ]+)\}", source):
    glyphs[ord(char)] = [int(n) << 2 for n in rows.split(",")] + [0]
# Two halves of the Nibble mark, a baseline and progress indicator.
glyphs[1] = [0, 0x1F, 0x1F, 0x18, 0x18, 0xD8, 0xD8, 0]
glyphs[2] = [0, 0x83, 0x83, 0x86, 0x86, 0xFC, 0xFC, 0]
glyphs[3] = [0, 0, 0, 0xFF, 0, 0, 0, 0]
glyphs[4] = [0, 0, 0x7E, 0x7E, 0x7E, 0x7E, 0, 0]
glyphs[5] = [0, 0, 0x7E, 0x42, 0x42, 0x7E, 0, 0]
for code, rows in glyphs.items():
    for j, v in enumerate(rows):
        for inv in (0, 128):
            dst = (code + inv) * 16 + 2 * j
            value = (255 - v) if inv else v
            tiles[dst] = value
            tiles[dst + 1] = value if code != 3 and code != 5 else 0
(DEST / "tiles.bin").write_bytes(tiles)
screen = bytearray([32]) * 1024


def line(y, x, text, invert=False):
    assert 0 <= y < 18 and x + len(text) <= 20, (x, y, text)
    assert all(ord(c) in glyphs for c in text)
    start = y * 32 + x
    screen[start : start + len(text)] = bytes(ord(c) | (128 if invert else 0) for c in text)


line(0, 0, " \x01\x02 NIBBLE      DMG ", True)
line(2, 1, "APU CHIP CHECK")
line(3, 1, "\x03" * 18)
rows = [
    ("PU1", "SQUARE 50%"),
    ("PU1", "PULSE 12.5%"),
    ("PU2", "PULSE 25%"),
    ("WAV", "TRIANGLE"),
    ("NOI", "LONG 15 BIT"),
    ("NOI", "SHORT 7 BIT"),
    ("NOI", "FAST 00"),
]
for index, (channel, name) in enumerate(rows):
    line(4 + index, 1, f"{index + 1} {channel}  {name}", index == 0)
line(11, 1, "\x03" * 18)
line(12, 1, "READY    " + "\x05" * 9)
line(14, 1, "UP/DOWN  SELECT")
line(15, 1, "A  PLAY    B  STOP")
line(16, 1, "START  RUN ALL 7")
(DEST / "screen.bin").write_bytes(screen)
