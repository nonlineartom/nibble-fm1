# SPDX-License-Identifier: MPL-2.0
"""Noise pitch modes in the tracker. Use only isolated register stimuli."""

import argparse
import json
from pathlib import Path

import numpy as np

from bench import Cartridge
from formats import case, rows, synth
from motion import spectrum
from noise_audio import sweep, other


def noise(cart, code, fx, value, safe, idle=0):
    sound, bus = case(cart, ch=3, code=code, fx=fx, param=value, frames=75, safe=safe, idle=idle)
    strikes = rows(bus, 0x23)
    start = int(strikes[0, 0])
    regs = strikes[(strikes[:, 2] >= 128) & (strikes[:, 0] < start + 44100)]
    x = sound[start : start + 44100, 0].astype(float)
    y = synth(44100)[:, 0].astype(float) / 256.0
    return x, y, (regs[:, 0].astype(int) - start).tolist()


def phases(cart, safe):
    # Start the reference after 0..31 extra video frames. The new
    # firmware starts its own timer from a defined cold state each time.
    # Count loss of the audible, sustained tone separately from its onset.
    trials = []
    for delay in range(32):
        x, y, shots = noise(cart, 106, "C", 0x37, safe, delay)
        assert min(np.std(x[:16000]), np.std(y[:16000])) > 3000
        assert len(shots) > 40 if safe else len(shots) == 1
        reach = [int(np.where(abs(s) > 450)[0][-1]) for s in (x, y)]
        trials.append(
            dict(
                wait=delay,
                triggers=len(shots),
                last_above_450=reach,
                tail_rms=[round(float(s[-11025:].std()), 3) for s in (x, y)],
            )
        )
    locked = [sum(t["tail_rms"][i] < 1 for t in trials) for i in (0, 1)]
    return dict(trials=trials, silent_final_quarter=locked)


def evaluate(cart, safe):
    # The startup high-pass transient alone can cover most of the measured
    # energy in very low-frequency tests. Keep every test, skip a common
    # 2048-sample lead-in. A zero output has no spectral direction.
    # Give a single-sided silence a score of zero and count joint silence.
    total = np.zeros(3)
    records = []
    for k, fx, value in [*sweep(), *other()]:
        x, y, shots = noise(cart, k, fx, value, safe)
        x, y = x[2048:], y[2048:]
        levels = [float(t.std()) for t in (x, y)]
        silent = [r < 1 for r in levels]
        a, b = spectrum(x), spectrum(y)
        aa, ab, bb = float(np.sum(a * a)), float(np.sum(a * b)), float(np.sum(b * b))
        total += (aa, ab, bb)
        score = None if all(silent) else 0 if any(silent) else round(ab / (aa * bb) ** 0.5, 6)
        records.append(
            dict(
                code=k,
                command=f"{fx}{value:02X}",
                triggers=len(shots),
                rms=[round(v, 4) for v in levels],
                quiet=silent,
                spectral_cosine=score,
            )
        )
    scores = [t["spectral_cosine"] for t in records if t["spectral_cosine"] is not None]
    aa, ab, bb = total
    return dict(
        cases=len(records),
        pooled_cosine=round(float(ab / (aa * bb) ** 0.5), 6),
        mean_cosine_audible=round(float(np.mean(scores)), 6),
        both_quiet=sum(all(r["quiet"]) for r in records),
        single_quiet=sum(sum(r["quiet"]) == 1 for r in records),
        trials=records,
    )


def measure(model):
    cart = Cartridge(model)
    output = {}
    for safe, key in enumerate(("FREE", "SAFE")):
        r = phases(cart, safe)
        print(model, key, r["silent_final_quarter"], "last quarter silent /32")
        s = evaluate(cart, safe)
        print(model, key, {k: v for k, v in s.items() if k != "trials"})
        assert s["cases"] == 156 and s["pooled_cosine"] > (0.92 if safe else 0.83)
        if safe:
            assert not any(r["silent_final_quarter"])
        output[key] = dict(clocks=r, settings=s)
    return dict(model=model, order=["LSDj", "Nibble"], rate_hz=44100, excluded_onset=2048, tests=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(measure(args.model), indent=2, allow_nan=False) + "\n")
