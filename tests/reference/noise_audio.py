# SPDX-License-Identifier: MPL-2.0
"""Check both noise widths at startup and throughout a changing register sequence."""

import argparse
import json
import random
from pathlib import Path

import numpy as np

from bench import Cartridge
from formats import NB, case, pair, rows, synth
from motion import metrics

THRESHOLD = -1650


def crossing(values):
    found = np.flatnonzero(values < THRESHOLD)
    return int(found[0]) if len(found) else None


def startup(cart):
    data = []
    for code in range(1, 121):
        x, y, b = pair(cart, ch=3, code=code, duty=0)
        a = crossing(x)
        n = crossing(y / 256)
        diff = a - n if n is not None and a is not None else None
        data.append(
            dict(
                code=code,
                NR43=int(rows(b, 0x22)[0, 2]),
                lsdj=a,
                nibble=n,
                difference=diff,
            )
        )
    deltas = [d["difference"] for d in data if d["difference"] is not None]
    return dict(
        cases=len(data),
        threshold=THRESHOLD,
        window_samples=44100,
        crossings=len(deltas),
        neither_crossed=sum(d["lsdj"] is None and d["nibble"] is None for d in data),
        only_one_crossed=sum(
            (d["lsdj"] is None) != (d["nibble"] is None) for d in data
        ),
        min_samples=min(deltas),
        median_samples=float(np.median(deltas)),
        max_samples=max(deltas),
        traces=data,
    )


def sweep():
    for k in (13, 25, 34, 46, 55, 73, 85, 94, 106, 115):
        for fx, value in [
            ("P", 4),
            ("P", 252),
            ("P", 2),
            ("P", 254),
            ("V", 0x35),
            ("C", 0x37),
        ]:
            yield k, fx, value


def other():
    rng = random.Random(413338)
    for k in rng.sample(range(5, 118), 48):
        yield k, "P", rng.choice([-16, -8, -4, -2, -1, 1, 2, 4, 8, 16]) & 255
        yield k, rng.choice(("V", "C")), rng.randrange(1, 256)


def moving(cart, cases):
    trials = []
    for k, fx, value in cases:
        a, b = case(cart, frames=75, ch=3, code=k, fx=fx, param=value)
        first = int(rows(b, 0x23)[0, 0])
        x = a[first : first + 44100, 0].astype(float)
        NB.player_model(1 if cart.model == "dmg" else 2, 0)
        y = synth(44100)[:, 0].astype(float) / 256
        test = metrics(x, y)
        trials.append(
            dict(
                code=k,
                command=f"{fx}{value:02X}",
                spectral_cosine=test["spectral_cosine"],
                last_quarter_std=[round(float(np.std(v[-11025:])), 2) for v in (x, y)],
                level_difference_db=test["level_difference_db"],
            )
        )
    values = np.array([r["spectral_cosine"] for r in trials])
    levels = np.abs([r["level_difference_db"] for r in trials])
    return dict(
        cases=len(trials),
        mean_spectral_cosine=round(float(values.mean()), 6),
        min_spectral_cosine=float(values.min()),
        mean_abs_level_db=round(float(levels.mean()), 4),
        worst_abs_level_db=float(levels.max()),
        trials=trials,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    parser.add_argument("--out", required=True, type=Path)
    opt = parser.parse_args()
    cart = Cartridge(opt.model)
    results = dict(
        start=startup(cart), changes=moving(cart, sweep()), other=moving(cart, other())
    )
    for label, items in results.items():
        print(
            label,
            {k: v for k, v in items.items() if not isinstance(v, list)},
            flush=True,
        )
    opt.out.write_text(
        json.dumps(dict(model=opt.model, rate_hz=44100, tests=results), indent=2) + "\n"
    )
    s = results["start"]
    assert s["crossings"] >= 100 and s["only_one_crossed"] == 0
    assert s["min_samples"] >= -2 and s["max_samples"] <= 3
    assert results["changes"]["mean_spectral_cosine"] > 0.85
    assert results["changes"]["mean_abs_level_db"] < 0.25
    assert (
        results["other"]["mean_spectral_cosine"] > 0.85
        and results["other"]["cases"] == 96
    )
