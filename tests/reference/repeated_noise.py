# SPDX-License-Identifier: MPL-2.0
"""Test repeated tracker hits, preserving the noise divider across attacks.

Replay is an oscillator check with the actual note times, including
the sub-sample handoff used by the firmware. Independent playback gets
just the project, never the observations. No audio is fetched.
"""

import argparse
import ctypes as ct
import hashlib
import json
import random
from pathlib import Path

import numpy as np
from audio_clock import clocks
from bench import ROM, Cartridge, backend, capture
from busy_test import (
    FX,
    NB,
    REGISTERS,
    SILENT,
    audio_pair,
    from_firmware,
    from_tracker,
    pattern,
    sound_report,
    triggers,
)
from divider_test import divider
from startup_test import tempo


def notes(gate):
    def phrase(groove, pitches):
        cells = np.zeros((4, 16, 3), np.uint8)
        cells[3, :, 0] = pitches
        return {
            "env": [240, 240, 0, 240],
            "length": [0, 0, 0, gate],
            "tempo": 128,
            "groove": groove,
            "target": 3,
            "cells": cells.tolist(),
        }

    for groove in (1, 2, 4):
        for pitch in (60, 59, 58, 57, 56, 55, 50, 48, 42, 26, 15, 61, 110, 118, 119, 120):
            yield phrase(groove, [pitch] * 16)
    for groove in (1, 2):
        for pitch in range(1, 121):
            yield phrase(groove, [n for other in (46, 48, 50, 55, 57, 58, 59, 60) for n in (pitch, other)])


def handoff(model, x, gate):
    send = np.ascontiguousarray(
        np.column_stack([x[1:-1:2, 0], x[:-2:2, 2], x[2::2, 0] - x[2::2, 4]]), dtype="<i4"
    )
    result = np.zeros((len(send), 4), dtype="<i4")
    n = NB.repeat_trace(
        1 + int(model == "cgb"),
        int((x[1, 3] + x[1, 4]) % 4),
        int(gate != 0),
        len(send),
        ct.c_void_p(send.ctypes.data),
        ct.c_void_p(result.ctypes.data),
    )
    assert n == len(send)
    width = 2 if gate else 3 if model == "cgb" else 4
    return result[:, :width] != x[2::2, 5 : 5 + width]


def replay(model):
    cart = Cartridge(model)
    tempo(cart, 128)
    summary = {}
    for gate in (0, 2):
        sample = []
        writes = []
        repeats = 0
        for p in notes(gate):
            from_tracker(cart, p)
            trace = clocks(capture()[1])
            x = trace[trace[:, 0] < 4_000_000]
            assert len(x) >= 32 and len(x) % 2 == 0
            assert np.all(x[::2, 1] == 0x22) and np.all(x[1::2, 1] == 0x23)
            assert np.all(x[1::2, 2] == (0xC0 if gate else 0x80))
            assert np.all(x[1::2, 0] - x[::2, 0] == (15 if model == "cgb" else 30))
            # Even the shortest groove leaves more than two length clocks.
            assert np.min(np.diff(x[1::2, 0])) > 2 * 8192
            repeats += int(np.sum(np.diff(x[::2, 2]) == 0))
            sample.append(handoff(model, x, gate))
            if not gate:
                writes.append(divider(model, x))
        diff = np.vstack(sample)
        r = {
            "phrases": len(sample),
            "length": gate,
            "same_pitch": repeats,
            "checkpoints": len(diff),
            "mismatches": int(np.any(diff, axis=1).sum()),
            "by_field": {k: int(v) for k, v in zip(("counter", "countdown", "lfsr", "latch"), diff.sum(0))},
        }
        if writes:
            z = np.vstack(writes)
            r.update(bus_checkpoints=len(z), bus_mismatches=int(np.any(z, axis=1).sum()))
        summary["gated" if gate else "held"] = r
    return summary


def noisy(rng, i, bpm):
    p = pattern(rng, i)
    p.update(tempo=bpm, target=3, groove=rng.choice((3, 4, 5, 6)))
    p["length"] = [0, 0, 0, rng.choice((0, 0, 9, 12, 17, 22))]
    p["env"][3] = rng.choice((0xD2, 0x70, 0xF0, 0x81))
    for j in range(16):
        if rng.random() < 0.66 or j == 0:
            cmd = rng.choice(("-", "-", "E", "E", "E", "K")) if i % 4 else "-"
            n = rng.choice((44, 47, 48, 50, 55, 56, 60))
            arg = rng.choice((0x71, 0xC0, 0x83, 0x61)) if cmd == "E" else 4 if cmd == "K" else 0
            p["cells"][3][j] = [n, FX.index(cmd), arg]
    return p


def writes(bus):
    # The first attack is the common origin. Resolve the wrapping
    # 2 MHz phase using the output sample stamp from the same callback.
    first = bus[np.isin(bus[:, 1], REGISTERS) & (bus[:, 2] >= 128)][0]
    assert first[0] == 0
    origin = None
    for j in (REGISTERS.index(first[1]), 3):
        high = triggers(bus, j)
        raw = np.zeros(4096, np.uint8)
        n = backend.gb_nr4_times(j, ct.c_void_p(raw.ctypes.data), raw.size)
        assert len(high) == n and n > 0
        if origin is None:
            origin = int(raw[0])
    coarse = (high * 2097152 + 22050) // 44100
    offset = (raw[:n].astype(np.int64) - origin - coarse + 128) % 256 - 128
    assert np.abs(offset).max() <= 49
    return (coarse + offset) * 44100 / 2097152


def independent(model, bpms, seed):
    rows = []
    samples = []
    gated = []
    groups = {}
    worst = None
    examples = {}
    for bpm in bpms:
        cart = Cartridge(model)
        tempo(cart, bpm)
        rng = random.Random(seed + bpm)
        for i in range(96):
            p = noisy(rng, i, bpm)
            bus, a = from_tracker(cart, p)
            ref = writes(bus)
            when, pcm = from_firmware(p, model)
            active = np.asarray(p["cells"][3])[:, 0] > 0
            assert np.array_equal(active, when[:, 3] != SILENT)
            for row in np.flatnonzero(active):
                t = int(when[row, 3])
                close = ref[np.abs(ref - t) < 329]
                assert len(close) > 0
                gap = float(t - close[-1])
                if worst is None or abs(gap) > abs(worst["delta"]):
                    worst = {"tempo": bpm, "phrase": i, "row": int(row), "delta": gap}
                rows.append(abs(gap))
                # A 1024-sample window begins at the final tracker write.
                # Compare the same absolute frames without phase matching.
                start = max(0, round(float(close[-1])))
                x, y = a[start : start + 1024], pcm[start : start + 1024]
                assert min(len(x), len(y)) == 1024
                if min(x.std(), y.std()) > 100:
                    score = float(np.corrcoef(x, y)[0, 1])
                    for label, sign in (("closest", 1), ("least_similar", -1)):
                        if label not in examples or sign * score > sign * examples[label]["waveform"]:
                            examples[label] = {
                                "tempo": bpm,
                                "phrase": i,
                                "row": int(row),
                                "waveform": score,
                                "delta": gap,
                                "noise": p["cells"][3][row],
                            }

            n = int(44100 * 40 * p["groove"] / bpm) - 499
            assert min(len(a), len(pcm)) >= n and min(a[:n].std(), pcm[:n].std()) > 100
            entry = audio_pair(a[:n], pcm[:n])
            samples.append(entry)
            if p["length"][3]:
                gated.append(entry)
        groups[bpm] = sound_report(samples[-96:])
    delta = np.asarray(rows)
    return {
        "seed": seed,
        "triggers": len(rows),
        "within_two": int(np.sum(delta <= 2)),
        "mean_abs_samples": round(float(delta.mean()), 6),
        "max_abs_samples": round(float(delta.max()), 6),
        "worst": worst,
        "hit_examples": examples,
        "all": sound_report(samples),
        "gated": sound_report(gated),
        "tempos": groups,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    r = {
        "model": args.model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "replay": replay(args.model),
    }
    print("Noise replay", args.model, r["replay"], flush=True)
    for name, bpms, seed in (("development", (131, 168, 99), 75631), ("withheld", (107, 137, 157), 613773)):
        block = independent(args.model, bpms, seed)
        print(
            name,
            block["all"],
            "triggers",
            block["triggers"],
            "mean",
            block["mean_abs_samples"],
            "max",
            block["max_abs_samples"],
            flush=True,
        )
        r[name] = block
    args.out.write_text(json.dumps(r, indent=2) + "\n")
    for group in r["replay"].values():
        assert not group["mismatches"] and not group.get("bus_mismatches")


if __name__ == "__main__":
    main()
