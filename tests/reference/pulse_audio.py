# SPDX-License-Identifier: MPL-2.0
"""Check pitch changes at the DAC and on the bus. All stimuli are isolated test tones."""

import argparse
import hashlib
import json
import random
from pathlib import Path

import numpy as np

from bench import Cartridge, ROM, backend
from formats import FX, FAST, NB, case, rows, periods, synth
from motion import metrics
from startup_test import tempo

FRAMES = 16384
TRAIN = 38600
NAMES = ("PU1", "PU2", "WAV")
GRID = (13, 21, 25, 28, 34, 37, 40, 46, 49, 56, 61, 70)


def signals():
    # The same registers at multiple notes, plus a second set at unused notes.
    for ch in (0, 1, 2):
        for code in GRID:
            for fx, param in (
                ("C", 0x37),
                ("C", 0x35),
                ("C", 0x70),
                ("V", 0x15),
                ("V", 0x36),
                ("V", 0xA3),
                ("P", 2),
                ("P", 252),
                ("P", 16),
                ("R", 0x83),
            ):
                yield "wave" if ch == 2 else "grid", ch, code, fx, param
    rng = random.Random(408238)
    for ch in (0, 1):
        for code in rng.sample([n for n in range(7, 80) if n not in GRID], 20):
            for fx, param in (
                ("C", rng.randrange(1, 256)),
                ("V", rng.randrange(1, 256)),
                ("P", rng.choice([1, 6, -4, -1, 28, -8, -10, 37, 9]) & 255),
                ("R", 0x80 + rng.randrange(15)),
            ):
                yield "extra", ch, code, fx, param


def measure(x, y):
    assert len(x) == len(y)
    # Every signal gets the same single-sample alignment. No search for a
    # favourable phase. Include the raw value at the trigger as a control.
    s = metrics(x, y)
    result = dict(
        waveform=float(np.corrcoef(x, y)[0, 1]),
        fixed_lag=float(np.corrcoef(x[1:], y[:-1])[0, 1]),
        spectrum=s["spectral_cosine"],
        db=s["level_difference_db"],
    )
    assert np.all(np.isfinite(list(result.values())))
    return {key: round(v, 6) for key, v in result.items()}


def render_note(cart, ch, code, fx, param):
    a, b = case(cart, frames=29, ch=ch, code=code, fx=fx, param=param)
    r = rows(b, 0x14 + 5 * ch)
    first = int(r[r[:, 2] >= 128][0, 0])
    x = a[first : first + FRAMES, 0].astype(float)
    NB.player_model(1 if cart.model == "dmg" else 2, 0)
    out = []
    seen = []
    if fx in "VP":
        # Read at the midpoint of each interrupt, including the initial
        # hold. Comparing only the list of values can miss a whole LFO step.
        pairs = periods(b, ch)
        at = 0
        for i in range(64):
            stop = round((i + 0.5) * FAST)
            out.append(synth(stop - at)[:, 0])
            at = stop
            expect = int(pairs[pairs[:, 0] < first + stop, 1][-1])
            actual = NB.probe(1)
            if expect != actual:
                seen.append([i, expect, actual])
        out.append(synth(FRAMES - at)[:, 0])
    else:
        out.append(synth(FRAMES)[:, 0])
    y = np.concatenate(out).astype(float) / 256
    return dict(
        voice=NAMES[ch],
        code=code,
        command=f"{fx}{param:02X}",
        observed=64 if fx in "VP" else 0,
        differences=seen,
        **measure(x, y),
    )


def trains():
    for ch in (0, 1):
        for code in (13, 28, 34, 42, 49, 56, 61):
            for group, sequence in enumerate(
                ([4, 0] * 8, [0, 4] * 8, [4, 8, 6, 0] * 4, [15, 8, 12, 3, 15, 4, 6, 9] * 2)
            ):
                yield ch, code, bytes(m | (1 << ch) for m in sequence), max(0, group - 1)


def train(cart, ch, code, masks, test):
    # Other lanes affect register scheduling but stay muted at the mixer.
    # The pulse under test plays the same pitch at every three-tick row.
    d = cart.reset(range(4))
    d[0x1090:0x1092] = [3, 0]
    for j in range(4):
        if j < 2:
            d[0x3087 + 16 * j] = 0x83
        if j != 2:
            d[0x3081 + 16 * j] = 0xF0
        for r, mask in enumerate(masks):
            i = j * 16 + r
            active = mask & (1 << j)
            d[i] = (code if j == ch else (34, 34, 13, 58)[j]) if active else 0
            d[0x7000 + i] = j if active else 255
            if j == 2 and test and active:
                d[0x4000 + i] = FX.index("K")
                d[0x4FF0 + i] = 4
            if j == ch and test == 2 and not r % 4:
                d[0x4000 + i] = FX.index("W")
                d[0x4FF0 + i] = 1
    backend.gb_solo(ch)
    a, b = cart.play(59)
    first = min(int(t) for t, r, v in b if r in (0x14, 0x19, 0x1E, 0x23) and v >= 128)
    x = a[first : first + TRAIN, 0].astype(float)
    NB.pulse_train(ch, code, 1 if cart.model == "dmg" else 2, masks, test)
    y = synth(TRAIN)[:, 0].astype(float) / 256
    return dict(voice=NAMES[ch], code=code, masks=masks.hex(), pattern=test, **measure(x, y))


def summary(data):
    def avg(key):
        return round(float(np.mean([r[key] for r in data])), 6)

    return dict(
        cases=len(data),
        raw=avg("waveform"),
        aligned=avg("fixed_lag"),
        spectrum=avg("spectrum"),
        lowest_spectrum=min(r["spectrum"] for r in data),
        worst_db=max(abs(r["db"]) for r in data),
        checked=sum(r.get("observed", 0) for r in data),
        mismatches=sum(len(r.get("differences", [])) for r in data),
    )


def end_bend(cart):
    # Matching C fixtures in test_bend_end() and the CPU stress project.
    results = []
    for bpm in (54, 55):
        tempo(cart, bpm)
        for ch in range(3):
            data = cart.reset([ch])
            i = 16 * ch
            data[0x1090:0x1092] = [1, 0]
            data[i] = 97
            data[0x3085 + i] = 65  # DRUM
            data[0x4000 + i : 0x4002 + i] = [FX.index("P")] * 2
            data[0x4FF0 + i : 0x4FF2 + i] = [4, 0]
            _, bus = cart.play(12)
            written = periods(bus, ch)[1 if ch == 2 else 0 :]
            last = int(written[-1, 1])
            n = len(written) - 1
            assert (n, last) == ((17, 2048) if bpm == 54 else (16, 1))
            results.append(dict(bpm=bpm, lane=NAMES[ch], updates=n, final_divisor=last))
    return results


def study(cart):
    tests = {}
    for label, ch, note, fx, arg in signals():
        tests.setdefault(label + " " + fx, []).append(render_note(cart, ch, note, fx, arg))
    tests["stacked"] = [train(cart, *trial) for trial in trains()]
    backend.gb_solo(-1)
    stats = {key: summary(data) for key, data in tests.items()}
    for key, s in stats.items():
        print(key, s)
    return dict(
        model=cart.model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        sample_rate=44100,
        fixed_lag=1,
        signal_samples=FRAMES,
        stacked_samples=TRAIN,
        summary=stats,
        end_bend=end_bend(cart),
        tests=tests,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    evidence = study(Cartridge(opt.model))
    opt.out.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n")
    stats = evidence["summary"]
    assert sum(item["cases"] for item in stats.values()) == 576
    assert stats["grid V"]["aligned"] > 0.94 and stats["wave V"]["aligned"] > 0.98
    assert stats["stacked"]["aligned"] > 0.65
    assert sum(item["mismatches"] for item in stats.values()) == 0
