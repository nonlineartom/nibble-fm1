# SPDX-License-Identifier: MPL-2.0
"""Check the top of the keyboard against the tracker on each chip model."""

import argparse
import json
from pathlib import Path

from bench import Cartridge
from formats import NB, pair, probe, rows, synth
from validate import match


def wave(cart, note, shape, level):
    # Set the same 32 handwritten sample values via both project interfaces.
    buf = bytes(16 * high + low for high, low in zip(shape[::2], shape[1::2]))
    assert len(buf) == 16
    ram = cart.reset([2])
    ram[32] = note
    ram[0x6000:0x6010] = buf
    ram[0x30A1] = (ram[0x30A1] & 0x9F) | ((4 - level) << 5)
    NB.prepare(2, note, 2, 0xF0, 0, 0, 1)
    NB.custom_wave(buf, level)
    NB.player_model(1 if cart.model == "dmg" else 2, 0)
    audio, bus = cart.play(75)
    start = int(rows(bus, 0x1E)[0, 0])
    a = audio[start : start + 44100, 0].astype(float)
    b = synth(44100)[:, 0].astype(float)
    assert probe(9) == level
    return match(a, b)


def measure(cart):
    notes = (61, 73, 85, 86, 89, 93, 96, 97)
    triangle = list(range(16)) + list(range(15, -1, -1))
    saw = [k // 2 for k in range(32)]
    square = 16 * [15] + 16 * [0]
    narrow = 4 * [15] + 28 * [0]
    results = {}
    for ch in (0, 1):
        for duty in range(4):
            values = []
            for note in notes:
                a, b, _ = pair(cart, ch=ch, code=note, duty=duty)
                values.append(dict(note=note, divisor=probe(1), **match(a, b)))
            results[f"PU{ch + 1} duty {duty}"] = values
    for name, samples in [("triangle", triangle), ("saw", saw), ("square", square), ("narrow", narrow)]:
        for level in [1, 2, 3]:
            values = []
            for note in notes:
                stats = wave(cart, note, samples, level)
                values.append(dict(note=note, divisor=probe(1), **stats))
            results[f"WAV {name} level {level}"] = values
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    data = measure(Cartridge(opt.model))
    for group, cases in data.items():
        print(group, min(r["correlation"] for r in cases), max(abs(r["level_difference_db"]) for r in cases))
    trials = [r for cases in data.values() for r in cases]
    report = dict(
        model=opt.model,
        signals=len(trials),
        min_correlation=min(r["correlation"] for r in trials),
        max_abs_delta_db=max(abs(r["level_difference_db"]) for r in trials),
        tests=data,
    )
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    assert report["min_correlation"] > 0.99
    assert report["max_abs_delta_db"] < 0.20


if __name__ == "__main__":
    main()
