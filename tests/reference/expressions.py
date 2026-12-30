# SPDX-License-Identifier: MPL-2.0
"""Test motion over time, rather than just the first register write of a note."""

import argparse
import json
from pathlib import Path

import numpy as np
from bench import BUILD, Cartridge
from formats import FAST, NB, case, pair, periods, probe, synth


def summary(err):
    e = np.abs(err)
    return {
        "samples": int(e.size),
        "exact": int(np.sum(e == 0)),
        "within_one": int(np.sum(e <= 1)),
        "max_error": int(e.max()),
    }


def measure(cart):
    report = {}
    tick = 60 * 44100 / (24 * 128)

    def read(n, interval):
        times = [int(np.ceil(i * interval)) for i in range(n)]
        last = -1
        out = []
        for t in times:
            synth(t - last)
            out.append(probe(1))
            last = t
        return np.array(out)

    for pitch, name in enumerate(("FAST", "TICK", "STEP", "DRUM")):
        err = []
        for code in (1, 5, 13, 25, 34, 49, 73):
            for arg in (1, 4, 13, 16, 30, 32, 64, 125, 129, 224, 255):
                _, bus = case(cart, code=code, pitch=pitch, fx="P", param=arg, frames=18)
                written = periods(bus)[:, 1].astype(int)
                if pitch == 2:
                    err.append(int(read(1, FAST)[0] - written[-1]))
                    continue
                expected = written[:12]
                observed = read(len(expected), tick if pitch == 1 else FAST)
                err.extend(int(a - b) for a, b in zip(observed, expected))
        report["P " + name] = summary(err)
    for pitch, name in enumerate(("FAST", "TICK")):
        for vib in range(6):
            err = []
            for speed in range(16):
                _, bus = case(cart, code=35, pitch=pitch, vib=vib, fx="V", param=speed * 16 + 15, frames=20)
                expected = periods(bus)[1:13, 1].astype(int)
                actual = read(len(expected), tick if pitch else FAST)
                err.extend(actual - expected)
            report[f"V {name} shape {vib}"] = summary(err)
    err = []
    for ch in range(3):
        for code in (6, 13, 18, 22, 34, 52, 67, 90):
            for fine in (0, 1, 7, 8, 14, 32, 77, 126, 127, 128, 151, 195, 254, 255):
                ram = cart.reset([ch])
                ram[16 * ch] = code
                ram[0x3080 + 16 * ch + (12 if ch == 2 else 11)] = fine
                NB.prepare(ch, code, 2, 240, 0, 0, 1)
                NB.tune(fine)
                synth(1)
                _, b = cart.play(7)
                err.append(probe(1) - int(periods(b, ch)[-1, 1]))
    report["Fine tuning"] = summary(err)

    def peak(tone):
        window = tone[4900:29900] * np.hanning(25000)
        return int(abs(np.fft.rfft(window, n=44100))[25:].argmax() + 25)

    report["R peak Hz"] = []
    for ch, code in [(0, 1), (0, 13), (0, 25), (0, 34), (0, 49), (1, 25), (2, 25)]:
        for arg in (0x80, 0x82):
            x, y, _ = pair(cart, ch=ch, code=code, fx="R", param=arg)
            report["R peak Hz"].append(
                dict(ch=ch, code=code, effect=f"R{arg:02X}", tracker=peak(x), firmware=peak(y))
            )
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=("dmg", "cgb"), default="dmg")
    ap.add_argument("--out", type=Path, default=BUILD / "expressions.json")
    opt = ap.parse_args()
    report = measure(Cartridge(opt.model))
    opt.out.write_text(json.dumps({"model": opt.model, "tests": report}, indent=2) + "\n")
    for label, results in report.items():
        if isinstance(results, dict):
            print(label, results)
        else:
            print(label, sum(r["tracker"] == r["firmware"] for r in results), "of", len(results))

    for name, result in report.items():
        if name == "R peak Hz":
            assert len(result) == 14
            assert all(abs(r["tracker"] - r["firmware"]) <= 1 for r in result)
        else:
            assert result["samples"] > 0 and result["max_error"] == 0, name
