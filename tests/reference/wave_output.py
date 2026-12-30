# SPDX-License-Identifier: MPL-2.0
"""Separate the wave DAC, the clock that selects a new frame and the combined signal."""

import ctypes as ct
import numpy as np

from bench import backend
from formats import NB, periods, rows, synth
from motion import metrics

NB.wave_bus.restype = ct.c_void_p
SETTLE = 1200


def sound(note, x, y):
    # Use one fixed window. No lag search, level fit, phase rotation or
    # time stretching. The first 1200 samples include initial DAC charging.
    assert len(x) == len(y) and len(x) >= 12288
    a, b = x[SETTLE:], y[SETTLE:]
    values = metrics(a, b)
    return dict(
        note=note,
        raw=round(float(np.corrcoef(a, b)[0, 1]), 7),
        spectrum=values["spectral_cosine"],
        db=values["level_difference_db"],
    )


def summary(cases):
    raw = [c["raw"] for c in cases]
    spec = [c["spectrum"] for c in cases]
    level = [abs(c["db"]) for c in cases]
    return dict(
        cases=len(cases),
        mean_raw=round(float(np.mean(raw)), 7),
        worst_raw=min(raw),
        mean_spectrum=round(float(np.mean(spec)), 7),
        worst_spectrum=min(spec),
        mean_abs_db=round(float(np.mean(level)), 5),
        worst_abs_db=max(level),
    )


def report(cases):
    return dict(all=summary(cases), upper=summary([c for c in cases if c["note"] >= 86]), trials=cases)


def static(cart, model):
    levels = list(range(16))
    patterns = [
        ("triangle", levels + levels[::-1]),
        ("saw", [i // 2 for i in range(32)]),
        ("square", [15] * 16 + [0] * 16),
        ("narrow", [15] * 4 + [0] * 28),
    ]
    results = []
    for shape, points in patterns:
        packed = bytes(16 * a + b for a, b in zip(points[::2], points[1::2]))
        for note in range(1, 98):
            d = cart.reset([2])
            d[32] = note
            d[0x6000:0x6010] = packed
            d[0x30A1] = (d[0x30A1] & 0x9F) | 32  # maximum NR32
            audio, bus = cart.play(24)
            changes = periods(bus, 2)
            start = int(changes[0, 0])
            assert changes[0, 1] == 32
            NB.prepare(2, note, 2, 0xF0, 0, 0, 1)
            NB.custom_wave(packed, 3)
            NB.player_model(1 if model == "dmg" else 2, 0)
            x = audio[start : start + 12288, 0].astype(float)
            y = synth(len(x))[:, 0].astype(float) / 256
            assert NB.probe(1) == changes[1, 1]
            results.append(dict(shape=shape, divisor=int(changes[1, 1]), **sound(note, x, y)))
    return report(results)


def at_bus_times(model, note, bank, trigger, frames, length):
    # The reference supplies time and the marker ID from the caller's
    # test bank only. Never transfer sound samples or oscillator state.
    n = len(trigger)
    parts = np.zeros(n, np.uint32)
    assert backend.gb_wave_starts(ct.c_void_p(parts.ctypes.data), n) == n
    assert n == len(frames)
    events = np.column_stack([trigger - trigger[0], frames, parts]).astype(np.int32)
    ptr = NB.wave_bus(note, 1 if model == "dmg" else 2, length, bank, n, ct.c_void_p(events.ctypes.data))
    assert ptr, (model, note, n)
    return np.frombuffer(ct.string_at(ptr, length * 8), "<i4").reshape(-1, 2)[:, 0].astype(float) / 256
