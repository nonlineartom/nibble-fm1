# SPDX-License-Identifier: MPL-2.0
"""Inspect both pulse voices' F settings, PU1 sweep, envelopes and R retriggers.
Only read the actual tracker writes to the audio registers. No pitch table
or sound is supplied by the emulator to the firmware.
"""

import argparse
import json
import math
import random
from pathlib import Path

from bench import Cartridge
from formats import FAST, FX, NB, case, periods, probe, rows, synth


def levels(cart, ch, envelope, arg=-1, rate=0, count=192, second=-1):
    ram = cart.reset([ch])
    i = 16 * ch
    ram[i] = 25
    ram[0x3081 + i], ram[0x3089 + i], ram[0x308A + i] = envelope
    ram[0x3088 + i] = rate
    if arg >= 0:
        ram[0x4001 + i] = FX.index("R")
        ram[0x4FF1 + i] = arg
    if second >= 0:
        ram[0x4002 + i] = FX.index("R")
        ram[0x4FF2 + i] = second
    NB.pulse_setup(ch, *envelope, arg, rate, second)
    interval = 44100 * 60 / (128 * 24) if arg >= 0 else FAST
    _, bus = cart.play(6 + math.ceil(count * interval / 730))
    log = rows(bus, 0x12 + 5 * ch).astype(int)
    start = int(log[0, 0])
    commands = [[] for i in range(count)]
    for t, _, value in log:
        step = round((t - start) / interval)
        if 0 <= step < count:
            commands[step].append(int(value))
    amp = 0
    diff = []
    for i, writes in enumerate(commands):
        for value in writes:
            if not i or arg >= 0:
                amp = value >> 4
            elif value == 9:
                amp = (amp - 1) & 15
            elif value == 8:
                amp = (amp + 1) & 15
        actual = NB.pulse_tick() if arg >= 0 else NB.pulse_level()
        if amp != actual:
            diff.append((i, amp, actual))
    return diff


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", required=True, type=Path)
    opt = ap.parse_args()
    cart = Cartridge(opt.model)
    tests = {}

    def save(name, n, samples, errors):
        tests[name] = dict(cases=n, samples=samples, failed_cases=len(errors), examples=errors[:6])
        print(name, n, "cases", samples, "observations", len(errors), "failed", errors[:2], flush=True)

    for ch, fx in [(0, "F"), (1, "F"), (0, "S")]:
        errors = []
        for arg in range(256):
            _, bus = case(cart, ch=ch, code=25, fx=fx, param=arg, frames=7)
            synth(1)
            if fx == "F":
                target = int(periods(bus, ch)[-1, 1])
                actual = probe(1)
            else:
                target = int(rows(bus, 0x10)[-1, 2]) & 127
                actual = probe(4)
            if actual != target:
                errors.append((arg, target, actual))
        save("PU" + str(ch + 1) + " " + fx, 256, 256, errors)

    presets = [
        (0xC2, 0x72, 0),
        (0x02, 0x63, 0x44),
        (0x93, 0xF3, 0x82),
        (0x30, 0xAD, 0x10),
        (0xC0, 0xB1, 0xA1),
        (0x84, 0x81, 0x42),
        (0x03, 0x03, 0x83),
        (0x10, 0x00, 0x00),
        (0xFF, 0xEF, 0xDF),
        (0xF1, 0x02, 0xF1),
        (0x11, 0x11, 0x11),
        (0x04, 0x03, 0x02),
    ]
    rng = random.Random(0xE11)
    presets += [tuple(rng.randrange(256) for _ in range(3)) for _ in range(36)]
    errors = []
    for ch in (0, 1):
        for preset in presets:
            diff = levels(cart, ch, preset)
            if diff:
                errors.append((ch, preset, diff[:3]))
    save("Three-stage envelopes", 2 * len(presets), 2 * len(presets) * 192, errors)
    errors = []
    n = 0
    for ch in (0, 1):
        for delta in [0, 1, 2, 4, 7, 9, 12, 14, 15]:
            for interval in [0, 1, 2, 4, 8, 15]:
                for rate in [0, 1, 3]:
                    arg = delta * 16 + interval
                    diff = levels(cart, ch, (0x80, 0, 0), arg, rate, 38)
                    n += 1
                    if diff:
                        errors.append((ch, arg, rate, diff[:3]))
    save("Retrigger levels", n, n * 38, errors)
    pairs = [
        (0x11, 0x11),
        (0x11, 0xF3),
        (0x71, 0xF1),
        (0xE2, 0xE2),
        (0x10, 0x10),
        (0x11, 0x10),
        (0x14, 0x14),
        (0x11, 0),
        (0xF2, 0x22),
        (0xF1, 0x31),
        (0x91, 0x11),
        (0x71, 0x91),
    ]
    steps = [v * 16 + 1 for v in range(16) if v != 8]
    pairs = sorted(set(pairs + [(a, b) for a in steps for b in steps]))
    errors = []
    n = 0
    for ch in (0, 1):
        for a, b in pairs:
            diff = levels(cart, ch, (0x80, 0, 0), a, 0, 32, b)
            n += 1
            if diff:
                errors.append((ch, a, b, diff[:3]))
        for a in steps:
            diff = levels(cart, ch, (0, 0, 0), a, 0, 32)
            n += 1
            if diff:
                errors.append((ch, a, None, diff[:3]))
    save("Replacing R or starting silent", n, n * 32, errors)
    opt.out.write_text(json.dumps(dict(model=opt.model, tests=tests), indent=2) + "\n")
    if any(v["failed_cases"] for v in tests.values()):
        raise SystemExit("Pulse mismatch")


if __name__ == "__main__":
    main()
