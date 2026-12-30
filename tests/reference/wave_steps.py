# SPDX-License-Identifier: MPL-2.0
"""Measure the order of 32-sample wave frames fetched on each sequencer tick."""

import argparse
import json
from pathlib import Path

import numpy as np
from bench import Cartridge, BUILD
from formats import NB, FX, rows

# Synthetic markers encode the frame number. 77 is the all-midpoint frame
# the tracker writes to mute the wave channel. Our test banks avoid this index.
markers = bytes(i for i in range(256) for j in range(16))
tick = 44100 * 60 / (128 * 24)


def trajectory(cart, play, last, loop, rate=1, frame=0, fx="-", param=0, row=0):
    ram = cart.reset([2])
    p = 0x30A0
    ram[p + 9] = play
    ram[p + 11] = (rate - 4) & 255
    ram[p + 10] = 0xD0 | (15 - last)
    ram[p + 2] = loop
    ram[p + 3] = frame
    ram[32] = 34
    ram[0x4000 + 32 + row] = FX.index(fx)
    ram[0x4FF0 + 32 + row] = param
    ram[0x6000:0x7000] = markers
    _, bus = cart.play(46)
    frame_writes = rows(bus, 0x30).astype(int)
    times = np.rint((frame_writes[:, 0] - frame_writes[0, 0]) / tick).astype(int)
    nums = frame_writes[:, 2]
    NB.wave_setup(frame, play, rate, last, loop, FX.index(fx), param, row)
    actual, expected = [], []
    for i in range(32):
        value = int(nums[times <= i][-1])
        expected.append(-1 if value == 0x77 else value)
        actual.append(NB.wave_probe())
    assert 0x77 not in actual
    return actual, expected


def measure(cart):
    report = {}

    def test(label, *args):
        stats = report.setdefault(label, dict(tests=0, ticks=0, matched=0))
        observed, ref = trajectory(cart, *args)
        stats["tests"] += 1
        stats["ticks"] += len(ref)
        stats["matched"] += sum(x == y for x, y in zip(observed, ref))
        if ref != observed and "example" not in stats:
            stats["example"] = {"settings": args, "tracker": ref, "nibble": observed}

    for play, label in enumerate(("manual", "once", "loop", "pingpong")):
        for last in range(16):
            for loop in (0, 8, 12, 14, 15) if play >= 2 else (0,):
                test(label, play, last, loop, 1, 0)
        for speed in (1, 2, 3, 4, 9, 15):
            test(label, play, 7, 12, speed, 19)
    for fx, values in (("F", (1, 15, 16, 17, 255)), ("W", (1, 3, 15, 16, 32, 35, 114, 255))):
        for value in values:
            for row in (0, 1):
                for play in (0, 1, 2, 3):
                    test(fx, play, 7, 0, 4, 0, fx, value, row)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=("dmg", "cgb"), default="dmg")
    ap.add_argument("--out", type=Path, default=BUILD / "wave-steps.json")
    opt = ap.parse_args()
    report = measure(Cartridge(opt.model))
    opt.out.write_text(json.dumps({"model": opt.model, "tests": report}, indent=2) + "\n")
    for k, row in report.items():
        print(k, row)
    assert all(x["matched"] == x["ticks"] for x in report.values())
