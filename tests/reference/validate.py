# SPDX-License-Identifier: MPL-2.0
"""Measure actual playback in LSDj with SameBoy and compare with the firmware.

No ROM bytes, save files, or source sounds are placed in the resulting report.
The inputs are single-note exercises and our own four-bit triangle wave.
"""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from clock_test import firmware, intervals
from bench import BUILD, Cartridge, ROM
from formats import FAST, case, pair, periods, probe, rows, synth


def match(x, y, *, noise=False, direct=False):
    """Normalized cross correlation allowing only a short, fixed time shift.

    Ignore the first and last part of the held tone. Subsample alignment matters
    particularly for noise. Zero padding prevents match by circular wrapping.
    No stretching, EQ, polarity inversion or waveform fitting in the comparison.
    """
    x = x[5000:33000].copy()
    y = y[5000:33000] / 256
    x -= x.mean()
    y -= y.mean()
    size = 2 * len(x)
    product = np.fft.rfft(x, size) * np.fft.rfft(y, size).conj()
    ratio = 16
    ac = np.fft.irfft(product, n=size * ratio) * ratio
    # Keep the two samples either side of the trigger on all four
    # channels. Looking farther can select a later cycle. Always include
    # the raw comparison as well, even for negative correlations.
    lags = np.arange(-2 * ratio, 2 * ratio + 1)
    if direct and not noise:
        # Chip Check writes the requested period immediately. The tracker
        # starts WAV on a different period before switching it into pitch.
        lags = np.arange(-12 * ratio, 12 * ratio + 1)
    norm = len(x) * x.std() * y.std()
    corr = ac[lags] / norm
    return {
        "unshifted_correlation": round(float(ac[0] / norm), 6),
        "correlation": round(float(corr.max()), 6),
        "reference_lag_samples": int(lags[corr.argmax()]) / ratio,
        "level_difference_db": round(float(20 * np.log10(y.std() / x.std())), 3),
    }


def analyse(cart, model, fast=False):
    report = {
        "model": model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "rate_hz": 44100,
        "samples": [5000, 33000],
        "waveforms": [],
        "registers": {},
        "commands": {},
    }
    problems = []
    shapes = [(0, 34, i) for i in range(4)] + [(1, 34, 2), (2, 34, 2)]
    shapes += [(3, code, 0) for code in (49, 52, 55, 57, 60, 108, 115, 120)]
    for ch, code, duty in shapes:
        x, y, bus = pair(cart, ch=ch, code=code, duty=duty)
        stats = match(x, y, noise=ch == 3)
        label = (
            f"PU{ch + 1} A4 duty {duty}"
            if ch < 2
            else "WAV A3 triangle"
            if ch == 2
            else f"NOI {(code - 1) % 60:02X} {'7' if code > 60 else '15'}-bit"
        )
        stats["source"] = label
        report["waveforms"].append(stats)
        print(label, stats["correlation"], stats["level_difference_db"], "dB", flush=True)
        if stats["correlation"] < (0.97 if ch == 3 else 0.99) or abs(stats["level_difference_db"]) > 0.5:
            problems.append(label)

    def check(group, kind, ok, detail):
        row = report[group].setdefault(kind, dict(tested=0, matched=0))
        row["tested"] += 1
        if ok:
            row["matched"] += 1
        else:
            row.setdefault("differences", []).append(str(detail))
            problems.append(f"{kind} {detail}")

    for ch, label in enumerate(("PU1 divisor", "PU2 divisor", "WAV divisor", "NOI NR43")):
        codes = range(1, 121 if ch == 3 else 98)
        if fast:
            codes = list(codes[::12]) + [codes[-1]]
        for code in codes:
            _, bus = case(cart, ch=ch, code=code, frames=7)
            synth(1)
            their = int(rows(bus, 0x22)[0, 2] if ch == 3 else periods(bus, ch)[-1, 1])
            ours = probe(2 if ch == 3 else 1)
            check("registers", label, ours == their, (code, ours, their))
            if ch == 3:
                report.setdefault("fm1_noise", []).append(their)
            # These keys are also struck through the virtual FM-1's
            # pressure-sensitive keyboard. Keep the independent targets.
            if ch == 0 and 18 <= code <= 44:
                report.setdefault("fm1_keyboard", []).append(
                    dict(key=code - 18, midi=code + 35, divisor=their, hz=round(131072 / their, 6))
                )
    for speed in range(1, 16):
        # First two level decreases are independent of initial APU register latency.
        _, bus = case(cart, env=240 | speed, frames=52)
        synth(1)
        decreases = [int(t) for t, reg, b in bus if reg == 0x12 and b == 9]
        ticks = round((decreases[1] - decreases[0]) / FAST)
        check("commands", "ENV interval", ticks == probe(3), (speed, ticks, probe(3)))
    for arg in list(range(1, 8)) + list(range(9, 16)):
        _, bus = case(cart, fx="E", param=128 | arg, frames=22)
        synth(1)
        changes = [int(t) for t, reg, b in bus if reg == 0x12 and b == (8 if arg > 8 else 9)]
        ticks = round((changes[1] - changes[0]) / FAST)
        check("commands", "E rate", ticks == probe(3), (arg, ticks, probe(3)))
    for fx in "OSW":
        args = range(4) if fx != "S" else range(0, 256, 17)
        for arg in args:
            _, bus = case(cart, fx=fx, param=arg, frames=7)
            synth(1)
            if fx == "O":
                nr = int(rows(bus, 0x25)[-1, 2])
                their = ((nr & 16) >> 4) + (nr & 1) * 2
                ours = probe(5)
            if fx == "S":
                their = int(rows(bus, 0x10)[-1, 2]) & 127
                ours = probe(4)
            if fx == "W":
                their = int(rows(bus, 0x11)[-1, 2]) >> 6
                ours = probe(8)
            check("commands", fx, ours == their, (arg, ours, their))
    for fx, args in [
        ("C", [0x37, 0x47, 0x0C, 0xC0, 0xCC]),
        ("V", range(240, 256)),
        ("P", [1, 2, 4, 6, 8, 12, 16, 20, 24, 32, 255, 250, 240]),
    ]:
        for arg in args:
            _, bus = case(cart, code=13, fx=fx, param=arg, frames=16)
            data = periods(bus)[:, 1].astype(int).tolist()
            if fx == "C":
                expected = data[1:10]
                times = [int(np.ceil(44100 * 60 / (128 * 24) * i)) for i in range(len(expected))]
            elif fx == "V":
                expected = data[1:10]
                times = [int(np.ceil(i * FAST)) for i in range(len(expected))]
            else:
                expected = data[:10]
                times = [int(np.ceil(i * FAST)) for i in range(len(expected))]
            actual = []
            last = -1
            for t in times:
                synth(t - last)
                last = t
                actual.append(probe(1))
            diff = max(abs(i - j) for i, j in zip(actual, expected))
            check("commands", fx + " pitch within 1 timer unit", diff <= 1, (arg, actual, expected))
    # Read the repeating row triggers after the tempo change at row 0 has settled.
    report["timing"] = []
    for bpm in [40, 75, 100, 120, 125, 128, 175, 200, 255, 256, 295]:
        ref = intervals(cart, bpm, 6, 260 if bpm <= 75 else 155)
        grid = firmware(bpm, len(ref), 6, True)
        exact = firmware(bpm, len(ref), 6, False)

        def bpm_after_start(d):
            return round(float(44100 * 15 / d[1:].mean()), 3)

        def spread(d):
            return round(float(np.ptp(d[1:])) / 44.1, 3)

        report["timing"].append(
            {
                "bpm": bpm,
                "lsdj_bpm": bpm_after_start(ref),
                "dmg_grid_bpm": bpm_after_start(grid),
                "exact_bpm": bpm_after_start(exact),
                "lsdj_row_spread_ms": spread(ref),
                "dmg_grid_spread_ms": spread(grid),
                "max_error_samples": int(np.max(np.abs(ref - grid))),
            }
        )
        if np.any(np.rint(ref / FAST) != np.rint(grid / FAST)):
            problems.append(f"Tempo {bpm}")
    report["discrepancies"] = problems
    return report


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    args.add_argument("--quick", action="store_true")
    args.add_argument("--out", type=Path, default=BUILD / "measurements.json")
    opt = args.parse_args()
    report = analyse(Cartridge(opt.model), opt.model, opt.quick)
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    print(report["registers"])
    print(f"{len(report['discrepancies'])} discrepancies", *report["discrepancies"][:8], sep="\n")
    if report["discrepancies"]:
        raise SystemExit(1)
