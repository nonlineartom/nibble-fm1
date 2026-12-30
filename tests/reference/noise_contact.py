# SPDX-License-Identifier: MPL-2.0
"""Common measurement windows for the 16 HISS key contacts."""

import hashlib
import json
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[2] / "build/noise-keys"
SLOT = 14112  # The white keys go down at 320 ms intervals.
LEAD = 1102  # About 25 ms of quiet before each transient.
KEEP = 7056  # Include the length gate and the end of the filter tail.
WINDOW = 808  # First 18.32 ms, before the falling envelope reaches zero.


def digest(x):
    return hashlib.sha256(x.astype("<i2").tobytes()).hexdigest()


def contacts(model):
    folder = BASE / model
    events = json.loads((folder / "controls.json").read_text())
    web = np.fromfile(folder / "output.f32", dtype="<f4").astype(float)
    assert np.max(abs(web)) < 1 and len(events["shots"]) == 16
    return events, np.rint(web * 32768).astype("<i2")


def arrange(signals):
    assert len(signals) == 16
    y = np.zeros((16, SLOT), dtype="<i2")
    for i, s in enumerate(signals):
        assert len(s) == KEEP and np.std(s[:WINDOW]) > 200
        assert np.max(abs(s[-1000:])) < 30
        y[i, LEAD : LEAD + KEEP] = s
    return y.ravel()


def extract(wave, events):
    # The two key scanning paths can differ by over 20 ms. Locate the
    # first edge independently in a fixed window around every contact.
    gate = np.max(abs(wave)) * 0.005
    first = int(np.flatnonzero(abs(wave) > gate)[0])
    times = []
    for i, shot in enumerate(events["shots"]):
        assert shot["white"] == i and shot["down"] - events["shots"][0]["down"] == 320 * i
        j = first + SLOT * i - 2000
        assert j >= 0
        at = int(j + np.flatnonzero(abs(wave[j : j + 4000]) > gate)[0])
        times.append(at)
    return arrange([wave[n : n + KEEP] for n in times]), times


def scores(a, b):
    # Score timbre, without aligning two noise patterns by correlation.
    def windows(s):
        return s.reshape(16, SLOT)[:, LEAD : LEAD + WINDOW].astype(float)

    def bands(z):
        return abs(np.fft.rfft((z - z.mean(1, keepdims=True)) * np.hanning(WINDOW), 1024, axis=1))

    x, y = windows(a), windows(b)
    p, q = bands(x), bands(y)
    per = (p * q).sum(1) / np.sqrt((p * p).sum(1) * (q * q).sum(1))
    levels = 20 * np.log10(y.std(1) / x.std(1))
    assert np.all(np.isfinite(levels)) and np.all(np.isfinite(per))
    return {
        "cosine": per.round(7).tolist(),
        "change_db": levels.round(5).tolist(),
        "score": round(float(per.mean()), 7),
        "minimum": round(float(per.min()), 7),
        "db": round(float(20 * np.log10(b.std() / a.std())), 5),
        "mean_abs_db": round(float(abs(levels).mean()), 5),
    }
