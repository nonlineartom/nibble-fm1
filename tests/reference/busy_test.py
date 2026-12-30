# SPDX-License-Identifier: MPL-2.0
"""Run paired four-track phrases, with no time shifting between the audio streams.

Each tempo has 80 independent 16-row patterns. These seeds were withheld
while developing the timing model. The Game Boy runs all four tracks even
when we ask the output mixer for a single channel. No song data is needed.
"""

import argparse
import ctypes as ct
import hashlib
import json
import random
from pathlib import Path

import numpy as np
from bench import ROM, Cartridge, backend
from formats import FX, NB, periods, synth
from startup_test import tempo

LABELS = ("PU1", "PU2", "WAV", "NOI")
REGISTERS = [0x14, 0x19, 0x1E, 0x23]
BLOCKS = [(4490771, (128, 125, 106, 154)), (41733, (95,))]
SILENT = -1000000


def triggers(bus, ch):
    return bus[(bus[:, 1] == REGISTERS[ch]) & (bus[:, 2] >= 128), 0]


# Generate the complete phrase before either instrument sees its inputs.
# Modes cover plain strikes, E with and without hardware length, sustained
# arpeggios with other voices active, and mixed pitch and gate commands.
def pattern(rng, index):
    mode = index % 10
    first = rng.choice([1, 4, 8, 2, 3, 5, 9, 15, 13, 11, 15, 15, 15])
    speed = rng.choice((2, 3, 4, 6, 6, 6, 7))
    target = rng.randrange(4)
    envs = [rng.choice([0xF0, 0xF0, 0xC2, 0xA1, 0x70]) for i in range(4)]
    envs[2] = 0
    lens = [0, 0, 0, rng.choice([0, 0, 8, 12, 36])]
    if mode in (2, 6, 7):
        lens[0] = rng.choice([8, 16])
    cmds = [
        ["-", "K", "V", "C", "E", "W", "P"],
        ["-", "K", "C", "C", "E", "W", "V"],
        ["-", "K", "O"],
        ["-", "E", "E", "K"],
    ]
    cells = np.zeros((4, 16, 3), np.uint8)
    for row in range(16):
        mask = first if not row else rng.randrange(1, 16)
        if mode in (1, 4):
            mask = rng.choice([12, 9, 15, 13, 11, 10, 14, 8, 8, 8]) if row else (first | 8)
        if mode in (3, 5):
            mask = (mask & 14 if mode == 3 else mask & 13) | (0 if row % 4 else (1 if mode == 3 else 2))
        for i in range(4):
            if not mask & (1 << i):
                continue
            fx = rng.choice(cmds[i])
            if mode == 0:
                fx = "-"
            if mode == 1:
                fx = "-" if i != 3 else "E"
            if mode == 4:
                fx = "K" if i != 3 else "E"
            if mode in [3, 5]:
                fx = "C" if i == (0 if mode == 3 else 1) else "-"
            if mode == 8:
                fx = (
                    rng.choice(["-", "-", "W", "K", "C", "P", "M", "V", "F", "S", "E", "O"])
                    if i < 2
                    else ("E" if i == 3 else "K")
                )
            val = {
                "C": rng.choice([0x35, 0x37, 0x47, 0x40, 0x70]),
                "K": 9,
                "V": 0x42,
                "P": 1,
                "W": 1,
                "O": 3,
                "F": 2,
                "S": 0x80,
                "E": rng.choice([0x70, 0x61, 0xB2]),
                "M": 0x77,
            }.get(fx, 0)
            note = (
                rng.choice([46, 49, 52, 55, 56, 57, 58, 60])
                if i == 3
                else rng.choice([13, 20, 25, 28, 32, 34, 37, 40])
            )
            cells[i, row] = note, FX.index(fx), val
    return {
        "tempo": 128,
        "groove": speed,
        "env": envs,
        "length": lens,
        "target": target,
        "cells": cells.tolist(),
    }


def key(p):
    header = bytes([p["tempo"], p["groove"], *p["env"], *p["length"]])
    return header + np.asarray(p["cells"], np.uint8).tobytes()


def from_tracker(cart, p):
    data = cart.reset(range(4))
    data[0x1090:0x1092] = p["groove"], 0
    for i in range(4):
        j = i * 16
        if i < 2:
            data[0x3087 + j] = 0x83
            if i == p["target"] and "duty" in p:
                data[0x3087 + j] = 3 | (p["duty"] << 6)
                data[0x308B + j] = p["fine"]
        if i != 2:
            data[0x3081 + j] = p["env"][i]
            length = p["length"][i]
            data[0x3083 + j] = 128 - length if length else 0
        for row, (n, fx, v) in enumerate(p["cells"][i]):
            k = j + row
            data[k] = n
            data[0x7000 + k] = i if n else 255
            data[0x4000 + k] = fx
            data[0x4FF0 + k] = v
    backend.gb_solo(p["target"])
    frames = int(16 * p["groove"] * 60 / p["tempo"] / 24 * 60) + 14
    audio, bus = cart.play(frames)
    bus = bus.astype(np.int64)
    start = int(bus[np.isin(bus[:, 1], REGISTERS) & (bus[:, 2] >= 128), 0][0])
    bus[:, 0] -= start
    return bus, audio[start:, 0]


def from_firmware(p, model):
    # Include enough margin for the actual interrupt grid to reach
    # the last row. Compare through 459 frames before the nominal end.
    n = int(16 * p["groove"] * 60 / p["tempo"] / 24 * 44100) + 241
    when = np.full((16, 4), SILENT, dtype=np.int32)
    NB.busy_play.restype = ct.c_void_p
    ptr = NB.busy_play(key(p), 1 if model == "dmg" else 2, n, p["target"], ct.c_void_p(when.ctypes.data))
    assert ptr
    pcm = np.frombuffer(ct.string_at(ptr, n * 8), "<i4").reshape(-1, 2)
    return when, pcm[:, 0].astype(float) / 256


def trigger_errors(p, bus, when):
    for ch in (0, 1, 3):
        wanted = np.asarray(p["cells"][ch])[:, 0] > 0
        assert np.array_equal(wanted, when[:, ch] != SILENT)
        if not np.any(wanted):
            continue
        # On a row with E and hardware length the last NR14/24/44
        # trigger reloads the oscillator. Count this row exactly once.
        offsets = triggers(bus, ch)
        assert len(offsets) >= int(wanted.sum())
        for row in np.flatnonzero(wanted):
            predicted = int(when[row, ch])
            near = offsets[abs(offsets - predicted) < 347]
            assert len(near), (ch, row, predicted, offsets, p)
            yield ch, int(row), int(near[-1]) - predicted


def bands(x):
    frames = np.lib.stride_tricks.sliding_window_view(x, 1024)[::512]
    return np.abs(np.fft.rfft((frames - frames.mean(axis=1, keepdims=True)) * np.hanning(1024)))


def audio_pair(x, y):
    u, v = bands(x), bands(y)
    return [
        np.corrcoef(x, y)[0, 1],
        np.corrcoef(x[1:], y[:-1])[0, 1],
        abs(20 * np.log10(y.std() / x.std())),
        np.sum(u * v) / np.sqrt(np.sum(u * u) * np.sum(v * v)),
    ]


def sound_report(stats):
    arr = np.array(stats)
    assert np.all(np.isfinite(arr))
    return {
        "cases": len(stats),
        "raw": round(float(arr[:, 0].mean()), 6),
        "one_sample": round(float(arr[:, 1].mean()), 6),
        "mean_abs_db": round(float(arr[:, 2].mean()), 6),
        "spectrum": round(float(arr[:, 3].mean()), 6),
        "worst_raw": round(float(arr[:, 0].min()), 6),
        "worst_abs_db": round(float(arr[:, 2].max()), 6),
    }


def time_report(errors):
    delta = np.array([r["difference"] for r in errors])
    mag = np.abs(delta)
    return {
        "triggers": len(errors),
        "mean_abs": round(float(mag.mean()), 6),
        "median": float(np.median(mag)),
        "p95": float(np.percentile(mag, 95)),
        "max": int(mag.max()),
        "within_two": int((mag <= 2).sum()),
        "worst": errors[int(mag.argmax())],
    }


def study(model):
    errors = []
    audible = [[] for _ in range(4)]
    omitted = []
    per_tempo = {}
    digest = hashlib.sha256()
    for seed, bpms in BLOCKS:
        rng = random.Random(seed)
        cart = Cartridge(model)
        for bpm in bpms:
            if bpm != 128:
                tempo(cart, bpm)
            start = len(errors)
            for i in range(80):
                p = pattern(rng, i)
                p["tempo"] = bpm
                digest.update(key(p) + bytes([p["target"]]))
                b, x = from_tracker(cart, p)
                when, y = from_firmware(p, model)
                for ch, row, err in trigger_errors(p, b, when):
                    errors.append(
                        {"bpm": bpm, "pattern": i, "row": row, "lane": LABELS[ch], "difference": err}
                    )
                n = len(y) - 700
                x, y = x[:n].astype(float), y[:n]
                assert len(x) == n
                target = p["target"]
                # Do not report correlations of near-silent solos. A
                # missing voice on just one side would be a test failure.
                if max(x.std(), y.std()) <= 100:
                    omitted.append({"bpm": bpm, "pattern": i, "lane": LABELS[target]})
                else:
                    assert min(x.std(), y.std()) > 100, (bpm, i, target, x.std(), y.std())
                    audible[target].append(audio_pair(x, y))
            per_tempo[bpm] = time_report(errors[start:])
            print(model, bpm, per_tempo[bpm], flush=True)
        backend.gb_solo(-1)
    return {
        "patterns": 80 * len(per_tempo),
        "seeds": [seed for seed, _ in BLOCKS],
        "pattern_sha256": digest.hexdigest(),
        "timing": time_report(errors),
        "tempos": per_tempo,
        "lanes": {k: time_report([r for r in errors if r["lane"] == k]) for k in ("PU1", "PU2", "NOI")},
        "audio": {k: sound_report(group) for k, group in zip(LABELS, audible)},
        "silent": omitted,
    }


def fine_checks(model):
    cart = Cartridge(model)
    measurements = {}
    mismatches = []
    checked = 0
    for ch in range(3):
        samples = []
        initial = []
        for note in (4, 13, 21, 34, 46, 57, 70):
            for fine in (8, 16, 80, 128, 254):
                for fx, arg in [("-", 0), ("C", 0x37), ("V", 0x34), ("P", 2)]:
                    data = cart.reset([ch])
                    j = ch * 16
                    data[j] = note
                    data[0x4000 + j] = FX.index(fx)
                    data[0x4FF0 + j] = arg
                    data[0x3080 + j + (12 if ch == 2 else 11)] = fine
                    data[0x3085 + j] = 1
                    if ch != 2:
                        data[0x3081 + j] = 240
                        data[0x3087 + j] = 0x83
                    else:
                        v = list(range(16)) + list(range(15, -1, -1))
                        data[0x6000:0x6010] = [16 * a + b for a, b in zip(v[::2], v[1::2])]
                    audio, bus = cart.play(31)
                    t = int(triggers(bus, ch)[0])
                    regs = periods(bus, ch)
                    if ch == 2:
                        regs = regs[1:]  # skip the WAV priming write
                    x = audio[t : t + 15800, 0].astype(float)
                    NB.prepare(ch, note, 2, 240, FX.index(fx), arg, 1)
                    NB.tune(fine)
                    NB.player_model(1 if model == "dmg" else 2, 0)
                    head = synth(1)[0, 0]
                    result = np.zeros(3, np.int32)
                    NB.reloads(ct.c_void_p(result.ctypes.data))
                    # The fast P and V handlers can issue another pitch
                    # by the second write. In that case test the onset
                    # and first write time, then compare their audio.
                    count = 1 if fx in ("P", "V") else 2
                    checked += count
                    if not np.array_equal(result[:count], regs[:count, 1]):
                        mismatches.append(
                            {
                                "lane": LABELS[ch],
                                "note": note,
                                "fine": fine,
                                "fx": fx,
                                "n": result[:count].tolist(),
                                "gb": regs[:count, 1].tolist(),
                            }
                        )
                    initial.append(int(regs[1, 0]) - t - int(result[2]) - 1)
                    y = np.r_[head, synth(len(x) - 1)[:, 0]].astype(float) / 256
                    samples.append(audio_pair(x, y))
        err = np.abs(initial)
        measurements[LABELS[ch]] = dict(
            **sound_report(samples),
            update_time_mean_abs=round(float(err.mean()), 5),
            update_time_max=int(err.max()),
        )
    return {
        "register_checks": checked,
        "differences": len(mismatches),
        "examples": mismatches[:10],
        "audio": measurements,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = {
        "model": args.model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "phrases": study(args.model),
        "fine": fine_checks(args.model),
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(args.model, report["phrases"]["timing"], report["fine"], flush=True)
    assert not report["fine"]["differences"]
