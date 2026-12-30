# SPDX-License-Identifier: MPL-2.0
"""Separate a noise clock driven by measured writes from independent tracker audio."""

import argparse
import ctypes as ct
import hashlib
import json
import random
from pathlib import Path

import numpy as np
from audio_clock import clocks
from bench import ROM, Cartridge, backend
from formats import NB, case, rows, synth
from motion import spectrum
from noise_audio import other, sweep
from noise_grid import extra_chords, representatives, timing_key
from startup_test import tempo


def divider(model, trace):
    # The emulator can have up to one audio sample of work pending at
    # a bus event. Compare the two generators at the same divider phase.
    events = trace[2:]
    if not len(events):
        return None
    send = np.ascontiguousarray(events[:, [0, 4, 2, 1]], dtype="<i4")
    result = np.zeros((len(events), 4), dtype="<i4")
    n = NB.divider_trace(
        1 if model == "dmg" else 2,
        int(trace[0, 2]),
        int((trace[1, 3] + trace[1, 4]) % 4),
        len(send),
        ct.c_void_p(send.ctypes.data),
        ct.c_void_p(result.ctypes.data),
    )
    assert n == len(events)
    diff = result != events[:, 5:9]
    return diff[:, : 4 if model == "dmg" else 3]


def pins():
    """Check CGB-E selector transitions without running any tracker."""
    src = [0, 0x7FFF, 1, 2, 3, 0x5A5A, 0x6EA6, 0x4588, 0x2404, 0x010A] + [
        (2117 * i) & 0x7FFF for i in range(1, 64)
    ]
    count = bad = 0
    mismatches = {}
    try:
        for old in range(14):
            for new in range(14):
                transient = (old & 7) | (new & 8)
                taps = [old, new, transient]
                values = sorted(
                    {
                        sum(1 << n for n in {bit for j, bit in enumerate(taps) if mask >> j & 1}) & 0x3FFF
                        for mask in range(8)
                    }
                )
                for i in values:
                    for a, z in ((0, 0), (8, 0), (8, 1)):
                        for b in (0, 8):
                            prev, next_ = (old << 4) | 7 | a, (new << 4) | 7 | b
                            for state in src:
                                args = prev, next_, i, state, z
                                x = backend.gb_pin(*args)
                                y = NB.divider_bits(*args)
                                count += 1
                                if x != y:
                                    bad += 1
                                    tag = f"{prev:02X}-{next_:02X}"
                                    entry = mismatches.setdefault(
                                        tag, dict(count=0, example=[i, state, z, x, y])
                                    )
                                    entry["count"] += 1
    finally:
        backend.gb_pin(-1, 0, 0, 0, 0)
    return dict(seeds=len(src), checks=count, differences=bad, errors=mismatches)


def expanded():
    # Isolate four pitch changes at each of the 120 starting noise notes.
    rng = random.Random(0x2243)
    for code in range(1, 121):
        yield code, "C", 0x37
        yield code, "C", rng.randrange(0x10, 256)
        yield code, "P", rng.choice([2, 4, 8, 12, -2, -4, -8, -12]) & 255
        yield code, "V", rng.randrange(1, 256)


def varied(bpm):
    rng = random.Random(bpm * 193)
    for code in (3, 12, 19, 29, 33, 48, 54, 63, 71, 74, 81, 90, 99, 102, 106, 115):
        yield code, "C", rng.randrange(1, 256)
        yield code, "V", rng.randrange(256)
        yield code, "P", rng.choice([-8, -4, -2, -1, 1, 2, 4, 8]) & 255


def acoustic(x, y, energy):
    # There is no trace input to the firmware in the audio test. Its
    # output is independently timed from a normal tracker trigger.
    assert len(x) == len(y) == 44100
    x, y = x[2048:], y[2048:]
    a, b = spectrum(x), spectrum(y)
    aa, ab, bb = (float(np.sum(t)) for t in (a * a, a * b, b * b))
    energy += aa, ab, bb
    levels = [float(s.std()) for s in (x, y)]
    silent = [v < 1 for v in levels]
    tail = [float(s[-11025:].std()) < 1 for s in (x, y)]
    db = corr = None
    if not any(silent):
        db = round(float(20 * np.log10(levels[1] / levels[0])), 5)
        corr = round(float(np.corrcoef(x, y)[0, 1]), 6)
    score = None if all(silent) else 0 if any(silent) else round(ab / (aa * bb) ** 0.5, 6)
    return [score, corr, db, *[round(v, 4) for v in levels], *silent, *tail]


def check_classes():
    expected = {tag: index for index, (tag, _) in enumerate(representatives())}
    count = 0
    for note in range(1, 121):
        for value in range(1, 256):
            assert NB.chord_group(note, value) == expected[timing_key(note, value)]
            count += 1
    return count


def test_delays(model, safe, code, arg, trace):
    strikes = trace[2:, :2]
    ticks = strikes[strikes[:, 1] == 0x22, 0]
    checked = errors = 0
    for time in ticks:
        # At 128 BPM each of these first 51 ticks spans exactly seven
        # interrupts. Recover the strobe delay relative to that grid.
        tick, latency = divmod(int(time), 5852 * 7)
        assert 1 <= tick <= 51
        predicted = NB.chord_latency(1 if model == "dmg" else 2, safe, code, arg, tick)
        checked += 1
        errors += int(predicted != latency)
    return checked, errors


def batch(cart, bpm, measurements, safe, check_chords=False):
    states = []
    records = []
    energy = np.zeros(3)
    failures = []
    checked = errors = 0
    restarts = 0
    for code, cmd, arg in measurements:
        audio, bus = case(cart, ch=3, code=code, fx=cmd, param=arg, safe=safe, frames=64)
        start = int(rows(bus, 0x23)[0, 0])
        events = bus[(bus[:, 1] == 0x22) | (bus[:, 1] == 0x23)]
        trace = clocks(bus)[events[:, 0].astype(int) - start < 44100]
        restarts += int((trace[2:, 1] == 0x23).sum())
        if check_chords:
            n, mismatch = test_delays(cart.model, safe, code, arg, trace)
            checked += n
            errors += mismatch
        diff = divider(cart.model, trace)
        if diff is not None:
            states.append(diff)
            if diff.any():
                first = int(np.flatnonzero(diff.any(axis=1))[0])
                failures.append([code, f"{cmd}{arg:02X}", first, int(diff.any(axis=1).sum())])
        NB.noise_tempo(bpm)
        NB.player_model(1 if cart.model == "dmg" else 2, safe)
        x = audio[start : start + 44100, 0].astype(float)
        y = synth(44100)[:, 0].astype(float) / 256
        records.append([code, f"{cmd}{arg:02X}", *acoustic(x, y, energy)])

    result = {}
    data = np.concatenate(states)
    result["trace"] = dict(
        with_changes=len(states),
        restarts=restarts,
        observations=len(data),
        different=int(data.any(axis=1).sum()),
        by_column=data.sum(axis=0).tolist(),
        failures=failures,
    )
    if check_chords:
        result["independent_writes"] = dict(tested=checked, differences=errors)
    aa, ab, bb = energy
    result["audio"] = dict(
        cases=len(records),
        pooled_cosine=round(float(ab / (aa * bb) ** 0.5), 6),
        mean_cosine_nonempty=round(float(np.mean([t[2] for t in records if t[2] is not None])), 6),
        mean_waveform_correlation_both_audible=round(
            float(np.mean([t[3] for t in records if t[3] is not None])), 6
        ),
        mean_abs_db_both_audible=round(float(np.mean([abs(t[4]) for t in records if t[4] is not None])), 5),
        both_quiet=sum(t[7] and t[8] for t in records),
        single_quiet=sum(t[7] != t[8] for t in records),
        tail_disagree=sum(t[9] != t[10] for t in records),
    )
    print(cart.model, bpm, safe, result, flush=True)
    result["trials"] = records
    return result


def measure(model):
    cart = Cartridge(model)
    out = dict(
        model=model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        rate_hz=44100,
        excluded_onset=2048,
        trace_columns=["counter", "countdown", "lfsr"] + (["latch"] if model == "dmg" else []),
        trial_columns=[
            "note",
            "command",
            "spectral_cosine",
            "waveform_r",
            "dB",
            "rms_LSDj",
            "rms_Nibble",
            "quiet_LSDj",
            "quiet_Nibble",
            "quiet_tail_LSDj",
            "quiet_tail_Nibble",
        ],
    )
    if model == "cgb":
        out["CGB_E_pin_probe"] = pins()
        print("Selector probe", out["CGB_E_pin_probe"], flush=True)
    out["standard"] = {
        mode: batch(cart, 128, [*sweep(), *other()], i) for i, mode in enumerate(("FREE", "SAFE"))
    }
    out["expanded"] = {mode: batch(cart, 128, expanded(), i) for i, mode in enumerate(("FREE", "SAFE"))}
    out["classifier_inputs"] = check_classes()
    out["chords"] = {
        mode: batch(cart, 128, extra_chords(), i, True) for i, mode in enumerate(("FREE", "SAFE"))
    }
    out["varied"] = {}
    for bpm in (125, 150, 116, 173):
        tempo(cart, bpm)
        out["varied"][str(bpm)] = {
            mode: batch(cart, bpm, varied(bpm), i) for i, mode in enumerate(("FREE", "SAFE"))
        }
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    result = measure(args.model)
    args.out.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n")
    for mode, expected in (("FREE", 39354), ("SAFE", 75368)):
        rows = [group[mode] for group in (result["standard"], result["expanded"], *result["varied"].values())]
        assert sum(r["trace"]["observations"] for r in rows) == expected
        for r in rows:
            assert not r["trace"]["different"]
            assert r["audio"]["pooled_cosine"] > (0.85 if mode == "FREE" else 0.94)
        extra = result["chords"][mode]
        assert extra["trace"]["different"] == 0 and extra["audio"]["cases"] == 200
        assert extra["audio"]["pooled_cosine"] > 0.99
        assert extra["independent_writes"]["tested"] > 9000
        assert not extra["independent_writes"]["differences"]
    if args.model == "cgb":
        probe = result["CGB_E_pin_probe"]
        assert probe["checks"] == 457272 and not probe["differences"]
