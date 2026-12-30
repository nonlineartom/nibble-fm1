# SPDX-License-Identifier: MPL-2.0
"""Noise channel pitch control, register shape and LFSR restart on each tick."""

import argparse
import json
from math import ceil
from pathlib import Path

from bench import Cartridge
from formats import NB, FX, rows


def compare(cart, code, fx, param, count, vibrato=1, rate=0, safe=0, second=None):
    ram = cart.reset([3])
    ram[0x30B1] = 0xF0
    ram[0x30B2] = safe
    ram[0x30B5] = vibrato
    ram[0x30B8] = rate
    cells = bytearray([0, 255, 0, 0] * 16)
    ram[48] = cells[0] = code
    cells[1] = 3
    at = 0
    if second is not None:
        at = 1
        ram[49] = cells[4] = second
    ram[0x4030 + at] = cells[at * 4 + 2] = FX.index(fx)
    ram[0x5020 + at] = cells[at * 4 + 3] = param
    NB.noise_setup(bytes(cells), vibrato, rate, safe)
    tick = 44100 * 60 / (128 * 24)
    _, bus = cart.play(ceil(count * tick / 730) + 6)
    origin = int(rows(bus, 0x22)[0, 0])
    seq = [[] for i in range(count)]
    for t, r, v in bus.astype(int):
        i = round((t - origin) / tick)
        if 0 <= i < count and r in (0x22, 0x23):
            seq[i].append((r, int(v)))
    shape = None
    errors = []
    for at, events in enumerate(seq):
        trigger = 0
        for r, v in events:
            if r == 0x22:
                shape = v
            if r == 0x23 and v & 128:
                trigger = 1
        current = NB.noise_tick()
        if current != (shape | trigger << 8):
            errors.append((at, shape, current & 255, trigger, current >> 8))
    return errors


def groups():
    yield "Relative shape", [(49, "S", n, 4) for n in range(256)]
    yield (
        "Scale boundaries",
        (
            [(code, "V", 0xEF, 38, 4, 0, 0) for code in range(65, 73)]
            + [(code, "S", arg, 4) for code in range(1, 9) for arg in (0x80, 0x81, 0x82)]
            + [(code, "S", arg, 4) for code in range(113, 121) for arg in (0x7D, 0x7E, 0x7F)]
        ),
    )
    yield (
        "Bends",
        [
            (code, "P", n, 24, 1, rate, safe)
            for n in (0, 1, 2, 3, 4, 5, 7, 9, 15, 33, 60, 80, 127, 128, 129, 196, 225, 249, 253, 255)
            for code, rate, safe in [(49, 0, 0), (2, 1, 1), (117, 2, 0)]
        ],
    )
    yield (
        "Vibrato",
        [
            (49, "V", speed * 16 + depth, 32, shape, rate, safe)
            for speed in range(16)
            for shape in range(6)
            for depth, rate, safe in [(15, 0, 0), (speed, 1, 1)]
        ],
    )
    yield (
        "Chords",
        [
            (code, "C", arg, 22, 1, rate, safe)
            for arg in (0, 5, 16, 0x37, 0x55, 0x70, 0xFE, 0xFF)
            for code in (1, 59, 118)
            for rate, safe in [(0, 0), (2, 1)]
        ],
    )
    yield (
        "L rows",
        [
            (49, "L", arg, 20, 1, 0, 0, second)
            for arg in (0, 1, 2, 7, 10, 16, 63, 127, 255)
            for second in (1, 42, 65, 120)
        ],
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    cart = Cartridge(args.model)
    results = {}
    total = 0
    for label, cases in groups():
        errors = {}
        for spec in cases:
            diff = compare(cart, *spec)
            if diff:
                errors[str(spec)] = diff[:3]
        results[label] = dict(cases=len(cases), ticks=sum(x[3] for x in cases), failures=errors)
        print(label, len(cases), "cases,", len(errors), "failed", list(errors.items())[:2], flush=True)
        total += len(errors)
    args.out.write_text(json.dumps(dict(model=args.model, tests=results), indent=2) + "\n")
    if total:
        raise SystemExit("Noise control mismatch")


if __name__ == "__main__":
    main()
