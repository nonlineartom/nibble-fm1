# SPDX-License-Identifier: MPL-2.0
"""Test the initial fractional tick for all tempos set from the Project screen.

Writing only the saved tempo byte while the tracker is running leaves the
cached clock unchanged. Use the real buttons for every Project change.
"""

import argparse
import hashlib
import json
import numpy as np
from pathlib import Path
from bench import Cartridge, backend, navigate, run, ROM
from formats import FAST, NB, rows, synth


def tempo(cart, target):
    data = cart.reset(range(4))
    navigate("u")
    run("a", 6)
    for _ in range(40):
        current = int(data[0x3FB4])
        delta = target - (current if current >= 40 else current + 256)
        if not delta:
            break
        button = ("u" if delta > 0 else "d") if abs(delta) >= 10 else ("r" if delta > 0 else "l")
        run("a" + button, 4)
        run("a", 4)
    run("", 6)
    navigate("d")
    assert data[0x3FB4] == target & 255, (target, data[0x3FB4])
    cart.defaults = bytes(data[:0x8000])
    backend.gb_mark()


def measure(cart, bpm, groove, frames):
    d = cart.reset()
    d[:16] = [34] * 16
    d[0x7000:0x7010] = [0] * 16
    d[0x1090:0x1092] = [groove, 0]
    _, bus = cart.play(frames)
    triggers = rows(bus, 0x14)
    times = triggers[triggers[:, 2] >= 128, 0].astype(np.int64)
    assert len(times) >= 10
    NB.project_tempo(bpm, 1 if cart.model == "dmg" else 2, groove)
    synth(1)
    firmware = np.array([NB.until_row() for _ in times[1:]])
    assert np.all(firmware > 0)
    return np.diff(times), firmware


def main(model, frames):
    cart = Cartridge(model)
    report = dict(model=model, reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(), tests={})
    for label, groove, count, tempos in (
        ("Project", 1, frames, range(40, 296)),
        ("Long starts", 6, 520, [40, 90, 100, 120, 125, 128, 140, 180, 220, 255, 275, 295]),
    ):
        total = wrong = worst = drift = 0
        failures = []
        for bpm in tempos:
            tempo(cart, bpm)
            ref, firmware = measure(cart, bpm, groove, count)
            # The first CGB interval above 223 BPM is almost exactly
            # half an IRQ short. Rounding each endpoint separately puts
            # sub-sample differences on opposite sides of the midpoint.
            # Compare their difference and independently bound raw errors.
            n = int(np.sum(np.rint((firmware - ref) / FAST) != 0))
            total += len(ref)
            worst = max(worst, int(np.max(abs(ref - firmware))))
            drift = max(drift, int(np.max(abs(np.cumsum(ref - firmware)))))
            if n or int(np.max(abs(np.cumsum(ref - firmware)))) > 6 or int(np.max(abs(ref - firmware))) > 6:
                failures.append(dict(bpm=bpm, errors=n, first_error_samples=int(ref[0] - firmware[0])))
                wrong += n
            if bpm % 50 == 0:
                print(label, bpm, total, wrong, worst, drift, flush=True)
        report["tests"][label] = dict(
            tempos=len(tempos),
            groove=groove,
            frames=count,
            intervals=total,
            matched_grid=total - wrong,
            failures=failures,
            max_interval_error_samples=worst,
            max_time_error_samples=drift,
        )
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--frames", type=int, default=162)
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    report = main(opt.model, opt.frames)
    print(report)
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    if any(group["failures"] for group in report["tests"].values()):
        raise SystemExit(1)
