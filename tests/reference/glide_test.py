# SPDX-License-Identifier: MPL-2.0
"""Two-note slides. Compare the entire series of pitch timer writes."""

import argparse
import json
from pathlib import Path

import numpy as np
from bench import BUILD, Cartridge
from formats import NB, FX, periods
from expressions import summary


def movement(cart, ch, mode, start, goal, duration, retrigger):
    r = cart.reset([ch])
    slot = 16 * ch
    r[slot : slot + 2] = [start, goal]
    r[0x7001 + slot] = ch if retrigger else 255
    r[0x4001 + slot] = FX.index("L")
    r[0x4FF1 + slot] = duration
    r[0x3085 + slot] = 1 | (0, 16, 128, 64)[mode]
    if ch != 2:
        r[0x3081 + slot] = 240
    # At 128 BPM a row spans ~7 frames. Give the longest slides
    # enough time to settle before the phrase repeats.
    frames = 94 if duration >= 125 else 72 if mode == 1 else 32
    _, bus = cart.play(frames)
    updates = periods(bus, ch)
    # PU starts with two writes for the original note and one at the
    # launch of the L command. WAV also writes a temporary loading rate.
    first = 3 if ch != 2 else (5 if retrigger else 4)
    expected = updates[first:, 1].astype(int)
    NB.slide_setup(ch, mode, start, goal, duration, retrigger)
    out = []
    for n in range(600):
        v = NB.slide_value(n == 0)
        if v == -1:
            break
        assert v >= 0
        out.append(v)
    return expected, np.asarray(out)


def measure(cart):
    results = {}
    for mode, name in enumerate(("FAST", "TICK", "STEP", "DRUM")):
        errors = []
        mismatch = []
        count = 0
        for first, last in ((1, 2), (25, 13), (1, 97), (97, 1), (13, 25), (2, 42), (35, 39)):
            for d in (
                (1, 2, 3, 4, 5, 8, 11, 16, 26, 39)
                if mode == 1
                else (1, 2, 3, 4, 5, 8, 11, 16, 22, 29, 36, 64, 125, 254, 255)
            ):
                ch = count % 3
                attack = (count // 3) % 2
                expected, actual = movement(cart, ch, mode, first, last, d, attack)
                if len(expected) != len(actual) or not np.array_equal(expected, actual):
                    mismatch.append(
                        dict(
                            ch=ch,
                            a=first,
                            b=last,
                            d=d,
                            attack=attack,
                            written=len(expected),
                            generated=len(actual),
                        )
                    )
                for a, b in zip(expected, actual):
                    errors.append(int(a - b))
                count += 1
        results[name] = dict(cases=count, values=summary(errors), mismatches=mismatch)
        print(name, count, summary(errors), len(mismatch), "failed", mismatch[:3], flush=True)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("dmg", "cgb"), default="dmg")
    parser.add_argument("--out", type=Path, default=BUILD / "glides.json")
    opt = parser.parse_args()
    results = measure(Cartridge(opt.model))
    opt.out.write_text(json.dumps({"model": opt.model, "tests": results}, indent=2) + "\n")
    assert not any(a["mismatches"] for a in results.values())
