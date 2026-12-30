# SPDX-License-Identifier: MPL-2.0
"""Time simultaneous starts on LSDj, the firmware scheduler and its oscillator.

Work only with saves created here. The test does not pass the observed
times to the firmware. A command pair spans the two divider phases, an
independent set of simultaneous four-channel rows tests interruptions.
"""

import argparse
import ctypes as ct
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import numpy as np
from bench import Cartridge, backend, ROM
from formats import FX, NB, rows

CHANNELS = ("PU1", "PU2", "WAV", "NOI")
ORDER = (2, 0, 1, 3)


def references(cart, mask, pattern):
    data = cart.reset([i for i in range(4) if mask & (1 << i)])
    for j, (note, cmd, value, env, length) in enumerate(pattern):
        k = 16 * j
        data[k] = note
        data[0x7000 + k] = j
        data[0x4000 + k] = cmd
        data[0x4FF0 + k] = value
        if j != 2:
            data[0x3081 + k] = env
            data[0x3083 + k] = 128 - length if length else 0
        if j < 2:
            data[0x3087 + k] = 0x83
    _, bus = cart.play(10)
    origin = None
    timeline = {}
    for j in ORDER:
        high = rows(bus, 0x14 + 5 * j)
        t = high[high[:, 2] >= 128, 0].astype(np.int64)
        raw = np.zeros(4096, dtype=np.uint8)
        n = backend.gb_nr4_times(j, ct.c_void_p(raw.ctypes.data), raw.size)
        assert n == len(t)
        if not n:
            continue
        if origin is None:
            origin = int(t[0]), int(raw[0])
        for k in range(n):
            # Resolve the wrap of the 2 MHz phase counter with the
            # coarser 44.1 kHz sample stamp from the same bus callback.
            delta = int(t[k]) - origin[0]
            # Match the firmware probe's first 208 frames exactly. A
            # later noise arpeggio can retrigger when the shape changes.
            if delta >= 208:
                break
            approx = round(delta * 2097152 / 44100)
            correction = (int(raw[k]) - origin[1] - approx + 128) % 256 - 128
            assert abs(correction) < 60
            phase = approx + correction
            if cart.model == "dmg":
                assert phase % 2 == 0
                phase //= 2
            timeline[j, k] = phase, delta
    return timeline


def measure(cart, mask, pattern):
    profile = 1 + (cart.model == "cgb")
    payload = bytes(v for row in pattern for v in row)
    steps = np.full((4, 5), -1, np.int32)
    assert NB.timing_probe(profile, mask, payload, ct.c_void_p(steps.ctypes.data))
    ours = {}
    for j in ORDER:
        if mask & (1 << j):
            for k in range(2):
                planned, switched = int(steps[j, k]), int(steps[j, k + 2])
                if planned < 0:
                    assert switched == -1
                    continue
                assert switched >= 0
                ours[j, k] = planned, switched
            assert steps[j, 4] == max(steps[j, 2:4]), (j, pattern, steps)
    observed = references(cart, mask, pattern)
    assert ours.keys() == observed.keys(), (mask, pattern, ours, observed)
    label = " ".join(
        f"{FX[f]}{a:02X}" if mask >> i & 1 else "..." for i, (_, f, a, _, _) in enumerate(pattern)
    )
    return dict(
        mask=mask,
        commands=label,
        notes=[p[0] for p in pattern],
        env=[p[3] for p in pattern],
        length=[p[4] for p in pattern],
        writes=[
            dict(
                channel=CHANNELS[j],
                index=k,
                tracker=t,
                schedule=ours[j, k][0],
                sample=s,
                switched=ours[j, k][1],
            )
            for (j, k), (t, s) in observed.items()
        ],
    )


def summarize(records):
    error = lambda r: max(abs(e["tracker"] - e["schedule"]) for e in r["writes"])
    starts = [w for r in records for w in r["writes"][1:]]
    intervals = [abs(w["tracker"] - w["schedule"]) for w in starts]
    actual = [abs(w["sample"] - w["switched"]) for w in starts]
    assert all(r["writes"][0]["tracker"] == r["writes"][0]["schedule"] == 0 for r in records)
    return dict(
        cases=len(records),
        intervals=len(starts),
        exact=intervals.count(0),
        worst_mcycles=max(intervals),
        mean_mcycles=round(float(np.mean(intervals)), 5),
        within_one=sum(v <= 1 for v in actual),
        worst_samples=max(actual),
        mean_samples=round(float(np.mean(actual)), 5),
        worst=max(records, key=error),
        examples=records[:2],
    )


def blank(env=240, gate=0):
    return [[50 if j == 3 else 34, 0, 0, 0 if j == 2 else env, 0 if j == 2 else gate] for j in range(4)]


def sweep(cart):
    for env in range(256):
        p = blank(env)
        p[0][1:3] = FX.index("S"), 0x27
        yield measure(cart, 3, p)


def envelope(cart):
    # Each PU feeds the following channel. A length produces an extra
    # NR14/NR24 strobe. Measure NR44 separately against a WAV start.
    for ch, mask in [(0, 3), (1, 10), (3, 12)]:
        for gate in (0, 12):
            for env in (0xF0, 0x82):
                for rate in range(16):
                    p = blank(env, gate)
                    p[ch][1:3] = FX.index("E"), 0x70 + rate
                    yield measure(cart, mask, p)


def pairs(cart):
    fx = {
        "-": 0,
        "A": 0,
        "B": 255,
        "C": 0x37,
        "F": 1,
        "G": 0,
        "K": 9,
        "L": 3,
        "M": 0x77,
        "O": 3,
        "P": 2,
        "S": 0x27,
        "T": 128,
        "V": 0x42,
        "W": 1,
    }
    for env in (240, 194):
        for ch, mask in [(0, 3), (1, 10), (2, 5)]:
            for cmd, arg in fx.items():
                p = blank(env)
                p[ch][1:3] = FX.index(cmd), arg
                yield measure(cart, mask, p)


def octaves(cart):
    # The order of these four writes never changes. Both K09 commands
    # make the next audio IRQ run between the PU2 and NOI triggers.
    for note in range(1, 98):
        p = blank()
        p[2][0] = note
        for j in (0, 1):
            p[j][1:3] = FX.index("K"), 9
        yield measure(cart, 15, p)


def boundary(cart):
    # Shift the write just across an audio interrupt without bending
    # pitch. Compare the spacing at the schedule and at the oscillator.
    args = {"-": 0, "O": 1, "C": 0x37, "G": 0, "W": 2, "M": 0x77, "F": 4, "E": 0x80}
    for left, right, wave in product("-GCWOMF", "-GCWOMF", "-WFOEG"):
        for h0, h1 in product((0xF0, 0xC3), repeat=2):
            p = blank()
            p[0][3] = h0
            p[1][3] = h1
            for i, fx in enumerate((left, right, wave)):
                p[i][1:3] = FX.index(fx), args[fx]
            yield measure(cart, 15, p)


def vibrato(cart):
    for ch in range(3):
        for value in range(256):
            p = blank()
            p[ch][:3] = 19, FX.index("V"), value
            yield measure(cart, 15, p)


def bends(cart):
    # Several intervals stay in the same semitone. P40 moves to the
    # next pair of register values. P80 can wrap below the lowest note.
    for ch in range(3):
        for note in range(1, 98):
            for value in (1, 2, 3, 4, 11, 31, 64, 128, 224, 255):
                p = blank()
                p[ch][:3] = note, FX.index("P"), value
                yield measure(cart, 15, p)


def rates(cart):
    # Sample each signed bend twice, once uniformly and once near a
    # register boundary or one of the two ends of the pitch range.
    rng = random.Random(44888201)
    for ch in range(3):
        for value in range(256):
            for note in (rng.randint(1, 97), rng.choice([1, 7, 8, 9, 16, 19, 25, 26, 37, 38, 69, 82, 97])):
                p = blank()
                p[ch][:3] = note, FX.index("P"), value
                yield measure(cart, 15, p)


def mixed(cart):
    # Randomly vary pitch, command, volume and length independently.
    # Keep PU1 below overflow and use one chord per state restoration.
    rng = random.Random(3940112)
    effects = {
        "-": 0,
        "C": 0x47,
        "E": 0x82,
        "F": 7,
        "G": 0,
        "K": 9,
        "M": 0x77,
        "O": 3,
        "P": 3,
        "V": 0x42,
        "W": 2,
    }
    for case in range(320):
        p = blank()
        for c in ORDER:
            fx = rng.choice(list(effects) if c != 3 else ["-", "-", "E", "E", "K", "C", "S"])
            arg = rng.randint(0x40, 0xFF) if fx == "E" else rng.randint(0, 7) if fx == "S" else effects[fx]
            if fx == "W" and c == 2:
                arg = rng.randrange(16)
            if c != 2:
                p[c][3] = rng.choice([0x80, 0x93, 0xE0, 0xF3, 0xCC])
                p[c][4] = rng.choice([0, 0, 12, 17])
            p[c][0] = rng.randint(21, 49) if c < 3 else 48
            p[c][1:3] = FX.index(fx), arg
        yield measure(cart, 15, p)


def varied_chords(cart, seed):
    # Additional pitch, parameter and length combinations. The two
    # seeds all use the same generator, including the held-back run.
    rng = random.Random(seed)
    cmds = {
        "-": [0],
        "C": [0x23, 0x35, 0x79],
        "P": [1, 4, 11],
        "V": [0x33, 0x72, 0x63],
        "G": [0],
        "F": [0x03, 0x18, 0x27],
        "K": [4, 5],
        "M": [0x53, 0x46],
        "E": list(range(0x30, 256)),
        "O": [1, 2, 3],
        "W": list(range(256)),
    }
    for _ in range(1024):
        p = blank()
        for c in ORDER:
            f = rng.choice(list(cmds) if c != 3 else ["-", "E", "E", "C", "K", "F"])
            p[c][0] = (
                rng.randrange(1, 98) if c == 2 else rng.randrange(33, 69) if c == 3 else rng.randrange(7, 68)
            )
            if c != 2:
                p[c][3] = rng.randint(0x40, 0xFF)
                p[c][4] = rng.choice([0, 0, 6, 14, 20, 26])
            p[c][1:3] = FX.index(f), rng.choice(cmds[f])
        yield measure(cart, 15, p)


def development(cart):
    return varied_chords(cart, 91067731)


def regression(cart):
    # This set exposed a sensitivity to the CPU phase at the interrupt.
    return varied_chords(cart, 2470168396)


def withheld(cart):
    return varied_chords(cart, 4018573735)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=("dmg", "cgb"), required=True)
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    cart = Cartridge(opt.model)
    result = dict(model=opt.model, reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest())
    for stream in (
        sweep,
        envelope,
        pairs,
        octaves,
        boundary,
        vibrato,
        bends,
        rates,
        mixed,
        development,
        regression,
        withheld,
    ):
        records = list(stream(cart))
        tests = result[stream.__name__] = summarize(records)
        print(
            stream.__name__,
            *[
                tests[key]
                for key in ["cases", "exact", "intervals", "worst_mcycles", "within_one", "worst_samples"]
            ],
            flush=True,
        )
        tests["largest_sample_gap"] = max(
            records, key=lambda r: max(abs(e["sample"] - e["switched"]) for e in r["writes"])
        )
    opt.out.write_text(json.dumps(result, indent=2) + "\n")
    for k in ("sweep", "envelope", "pairs", "octaves", "vibrato", "bends", "rates"):
        t = result[k]
        assert t["exact"] == t["intervals"] and t["worst_samples"] <= 1, k
    assert result["boundary"]["worst_samples"] <= 1
    if opt.model == "dmg":
        assert result["boundary"]["exact"] == result["boundary"]["intervals"]
    for k in ("mixed", "development", "regression", "withheld"):
        t = result[k]
        assert t["within_one"] >= 0.98 * t["intervals"] and t["mean_samples"] < 0.45, k


if __name__ == "__main__":
    main()
