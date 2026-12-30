# SPDX-License-Identifier: MPL-2.0
"""Compare pulse arpeggios under four-track load using independent patterns.

A separate test sequence covers a repeat on the other pulse. Compare the
actual pitch register after its writes settle. The timing estimate covers
only the updates between attacks. The waveform includes every attack.
"""

import argparse
import ctypes as ct
import hashlib
import json
import random
from pathlib import Path

import numpy as np
from bench import ROM, Cartridge, backend
from busy_test import audio_pair, from_tracker, key, sound_report, time_report
from formats import FX, NB, periods
from startup_test import tempo

SEED = 176920480
REPEATS = 248176801
TEMPOS = (125, 103, 157)


# The first 96 cases at each tempo alternate between pulses. Of each
# six, two leave the other channels blank, two use unmodulated notes,
# and two mix commands including vibrato, pitch slides and gated noise.
def chord(rng, index):
    c = index % 2
    variant = index // 2 % 3
    step = rng.choice([3, 4, 6, 6, 6, 7])
    p = {
        "groove": step,
        "target": c,
        "env": [0xE0, 0x70, 0, 0x81],
        "length": [0, 0, 0, rng.choice([0, 0, 6, 24])],
    }
    p["env"][c] = rng.choice([0xF0, 0xA0, 0x93, 0xC2, 0xB1])
    p["duty"] = index // 6 % 4
    p["fine"] = rng.choice([0, 0, 0, 0, 1, 8, 32, 64, 130])
    repeat = rng.choice([2, 3, 4, 4, 6, 8, 8, 16])
    when = rng.randint(0, min(2, repeat - 1))
    cells = np.zeros((4, 16, 3), np.uint8)
    for row in range(16):
        flag = rng.randint(0, 15)
        if not row:
            flag = rng.choice([4, 15, 8, 1, 2, 13, 9, 5, 7])
        mask = (flag & ~(1 << c)) if variant else 0
        if not row and not mask:
            when = 0
        if row % repeat == when:
            mask |= 1 << c
        for k in range(4):
            if not mask >> k & 1:
                continue
            note = (
                rng.choice([13, 16, 19, 22, 25, 27, 29, 32, 34, 41, 46, 52, 58, 63])
                if k < 3
                else rng.choice([49, 52, 55, 60])
            )
            fx = (
                "C"
                if c == k
                else (
                    "-"
                    if variant == 1
                    else rng.choice(["-", "-", "V", "P", "C", "K", "W"])
                    if k < 2
                    else rng.choice(["-", "K"])
                    if k == 2
                    else rng.choice(["-", "-", "K", "E", "E"])
                )
            )
            val = {
                "C": rng.choice([0x35, 0x37, 0x47, 0x40, 0x70, 0x73, 0x59]),
                "K": 5,
                "V": 0x42,
                "P": 1,
                "W": 1,
                "E": 0x61,
            }.get(fx, 0)
            cells[k, row] = note, FX.index(fx), val
    p["cells"] = cells.tolist()
    return p


# For the remaining 32, play the other pulse once, then give it new
# R commands at rows 4, 8 and C. Vary all four pulse widths.
def repeats(rng, index):
    c = index % 2
    step = rng.choice([4, 5, 6, 6, 6, 7])
    p = {
        "groove": step,
        "target": c,
        "env": [0xA2, 0xE1, 0, 0xF1],
        "length": [0, 0, 0, rng.choice([0, 0, 5, 8, 12, 26, 38])],
    }
    p["duty"] = index // 2 % 4
    p["fine"] = rng.choice([0, 0, 3, 8, 15, 38, 70])
    cycle = rng.choice([4, 6, 7, 8, 16])
    cells = np.zeros((4, 16, 3), np.uint8)
    for row in range(16):
        mask = (rng.randrange(16) & ~(1 << c)) if row else 15
        if row % cycle == 0:
            mask |= 1 << c
        mask = (mask & ~(1 << (c ^ 1))) | ((1 << (c ^ 1)) if row % 4 == 0 else 0)
        for k in range(4):
            if not mask >> k & 1:
                continue
            note = (
                rng.choice([13, 16, 19, 22, 25, 27, 31, 32, 34, 41, 46])
                if k < 3
                else rng.choice([49, 52, 55, 60])
            )
            fx = (
                "C"
                if c == k
                else "-"
                if k < 2
                else rng.choice(["-", "K", "K", "K"])
                if k == 2
                else rng.choice(["-", "E", "E", "E", "E"])
            )
            val = {
                "C": rng.choice([0x35, 0x37, 0x47, 0x40, 0x70, 0x39, 0x4B]),
                "K": rng.choice([2, step, step * 2, step * 3, step + 1, step + 3]),
                "V": 0x42,
                "W": 1,
                "E": rng.choice([0x61, 0xB2, 0x30, 0x72]),
            }.get(fx, 0)
            if k == (c ^ 1) and row % 4 == 0 and row:
                fx = "R"
                val = rng.choice([0xE2, 0x51, 0x53, 0x32, 0x02, 0x04, 0x06])
                note = 0
            cells[k, row] = note, FX.index(fx), val
    p["cells"] = cells.tolist()
    return p


def firmware(p, model):
    n = int(16 * p["groove"] * 60 / p["tempo"] / 24 * 44100) + 241
    logs = np.full((128, 4), -1, np.int32)
    NB.arp_play.restype = ct.c_void_p
    ptr = NB.arp_play(
        key(p),
        1 if model == "dmg" else 2,
        n,
        p["target"],
        p["duty"],
        p["fine"],
        ct.c_void_p(logs.ctypes.data),
    )
    assert ptr
    pcm = np.frombuffer(ct.string_at(ptr, n * 8), "<i4").reshape(-1, 2)
    return logs[: 16 * p["groove"]], pcm[:-700, 0].astype(float) / 256


def check_ticks(bus, p, index, logs, errors, disagreements):
    # 400 samples is after both frequency writes but before the next
    # sequencer tick, even at the fastest tempo used here.
    ch = p["target"]
    reg = periods(bus, ch)
    n = 0
    for k, (at, div, scheduled, attack) in enumerate(logs):
        if not div:
            continue
        n += 1
        row = k // p["groove"]
        j = reg[:, 0].searchsorted(at + 400, side="right") - 1
        item = {
            "bpm": p["tempo"],
            "pattern": index,
            "row": row,
            "tick": k % p["groove"],
            "lane": "PU2" if ch else "PU1",
        }
        if j < 0 or reg[j, 1] != div or reg[j, 0] < at - 120:
            disagreements.append(dict(**item, actual=int(div), expected=int(reg[j, 1]) if j >= 0 else None))
        elif not attack:
            errors.append(dict(**item, difference=int(reg[j, 0] - scheduled)))
    return n


def study(model):
    cart = Cartridge(model)
    stream = random.Random(SEED)
    repeated = random.Random(REPEATS)
    errors = []
    disagreements = []
    digest = hashlib.sha256()
    results = [[] for _ in range(4)]
    signals = [[], []]
    checked = 0
    for bpm in TEMPOS:
        tempo(cart, bpm)
        for i in range(128):
            case = chord(stream, i) if i < 96 else repeats(repeated, i - 96)
            case["tempo"] = bpm
            ch = case["target"]
            digest.update(key(case) + bytes([ch, case["duty"], case["fine"]]))
            bus, x = from_tracker(cart, case)
            logs, y = firmware(case, model)
            checked += check_ticks(bus, case, i, logs, errors, disagreements)
            assert len(x) >= len(y) and min(y.std(), x.std()) > 10
            metrics = audio_pair(x[: len(y)], y)
            results[i // 2 % 3 if i < 96 else 3].append(metrics)
            signals[ch].append(metrics)
        print(bpm, checked, len(errors), len(disagreements), flush=True)
    backend.gb_solo(-1)
    return {
        "model": model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "pattern_sha256": digest.hexdigest(),
        "tempos": TEMPOS,
        "seeds": [SEED, REPEATS],
        "tests": {
            "pitches": {"tested": checked, "mismatches": len(disagreements), "examples": disagreements[:8]},
            "updates": time_report(errors),
        },
        "audio": {
            label: sound_report(values)
            for label, values in zip(["pulse", "plain", "mixed", "repeat", "PU1", "PU2"], results + signals)
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = study(args.model)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(args.model, result["tests"], flush=True)
    assert not result["tests"]["pitches"]["mismatches"]
