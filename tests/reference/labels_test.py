# SPDX-License-Identifier: MPL-2.0
"""Compare 411 tracker note fields by reading its own running Phrase screen.

No reference graphics are stored. The row numbers on the current screen
provide the hexadecimal alphabet, independent of the selected palette.
"""

import argparse
import ctypes as ct
import json
from pathlib import Path
import numpy as np
from bench import Cartridge, backend, navigate, run
from formats import NB


def screen(cart, ch, notes):
    ram = cart.reset(range(4))
    at = 16 * ch
    ram[at : at + len(notes)] = notes
    ram[0x7000 + at : 0x7000 + at + len(notes)] = [ch] * len(notes)
    for _ in range(3 - ch):
        run("l", 4)
        run("", 12)
    navigate("r")
    navigate("r")
    run("", 18)
    im = np.frombuffer(ct.string_at(backend.gb_display(), 160 * 144 * 4), dtype=np.uint8).reshape(
        18, 8, 20, 8, 4
    )

    def glyph(x, y):
        tile = im[2 + y, :, x, :, 0].astype(int)
        # Keep the highest-contrast ink. This excludes drop shadows on
        # both palettes. On DMG the sharp moves left in the cursor.
        ink = np.abs(tile - tile[0, 0]) > 200
        left = int(np.argmax(np.any(ink, axis=0)))
        return np.roll(ink, -left, axis=1).tobytes()

    # A short release can miss a press. A long press can repeat it.
    # Confirm the phrase actually selected using the header ID.
    assert glyph(8, -2) == glyph(0, ch)
    return glyph


def measure(cart):
    # Include G, the sharp sign, a blank and a minus. All other
    # characters occur in the sixteen hexadecimal row numbers.
    first = screen(cart, 0, [1, 2, 8])
    tokens = {first(0, i): format(i, "X") for i in range(16)}
    tokens.update({first(2, 2): "G", first(3, 1): "#", first(3, 0): " ", first(9, 0): "-"})
    assert len(tokens) == 20
    out = {}
    for ch, (name, kind, count) in enumerate(
        [("PU1", 0, 97), ("PU2", 0, 97), ("WAV", 1, 97), ("NOI", 3, 120)]
    ):
        bad = []
        labels = []
        for base in range(1, count + 1, 16):
            notes = list(range(base, min(base + 16, count + 1)))
            cell = screen(cart, ch, notes)
            for i, code in enumerate(notes):
                reference = "".join(tokens.get(cell(x, i), "?") for x in range(2, 5)).rstrip()
                label = ct.create_string_buffer(4)
                NB.nb_note_label(label, code, kind)
                actual = label.value.decode("ascii")
                if reference != actual:
                    bad.append(dict(code=code, reference=reference, firmware=actual))
                labels.append(reference)
        print(name, count, len(bad), "different labels", bad[:3])
        out[name] = dict(cases=count, mismatches=bad, labels=labels)
    return dict(model=cart.model, tests=out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    arg = ap.parse_args()
    result = measure(Cartridge(arg.model))
    arg.out.write_text(json.dumps(result, indent=2) + "\n")
    assert all(not a["mismatches"] for a in result["tests"].values())
