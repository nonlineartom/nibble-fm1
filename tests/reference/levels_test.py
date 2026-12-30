# SPDX-License-Identifier: MPL-2.0
"""Trace the amplitude actually delivered by the APU through three notes.

Use the channel volume observer after every audio sample. A sequence of
NRx2 writes can briefly expose an intermediate value. We compare every
stable step lasting over four samples, and report the discarded writes.
No resampling or frame-by-frame realignment.
"""

import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import numpy as np
from bench import Cartridge, backend, capture, ROM
from formats import rows, NB, FX

backend.gb_status.restype = backend.gb_levels.restype = ct.c_void_p
NB.level_probe.restype = ct.c_void_p


def get(c, ch, env=0xF0, fx=-1, groove=6, n=36500):
    d = c.reset([ch])
    i = ch * 16
    code = 34 if ch != 3 else 55
    d[i : i + 3] = [code] * 3
    d[0x7000 + i : 0x7000 + i + 3] = [ch] * 3
    d[0x3081 + i] = env
    if ch != 3:
        d[0x3087 + i] = 0x83
    if fx >= 0:
        d[0x4000 + i : 0x4003 + i] = [FX.index("E")] * 3
        d[0x4FF0 + i : 0x4FF3 + i] = [fx] * 3
    d[0x1090:0x1092] = [groove, 0]
    backend.gb_status(n)
    _, bus = capture()
    trig = rows(bus, [0x14, 0x19, 0x1E, 0x23][ch])
    start = int(trig[trig[:, 2] >= 128][0, 0])
    x = np.frombuffer(ct.string_at(backend.gb_levels(), n * 4), "u1").reshape(n, 4)[start:, ch]
    y = np.frombuffer(
        ct.string_at(NB.level_probe(ch, code, env, fx, 1 if c.model == "dmg" else 2, groove, n), n), "u1"
    )[: len(x)]

    def timed(a):
        t = np.where(np.diff(a, prepend=-1))[0]
        return np.stack([t, a[t]], axis=1)

    return timed(x), timed(y), trig[:, 0].astype(int) - start


def stable(transitions):
    held = transitions[np.diff(transitions[:, 0], append=100000) > 4]
    return held[np.diff(held[:, 1], prepend=-1) != 0]


def observe(c, group, ch):
    delta = []
    errors = []
    extra = total = 0
    for i in range(256):
        inst, fx = (0xF0, i) if group == "E" else (i, -1)
        first, second, _ = get(c, ch, inst, fx)
        ref = stable(first)
        real = stable(second)
        total += len(ref)
        extra += len(first) - len(ref)
        if len(real) != len(ref) or not np.array_equal(ref[:, 1], real[:, 1]):
            errors.append(dict(argument=i, reference=ref.tolist(), firmware=real.tolist()))
            continue
        differences = abs(ref[:, 0] - real[:, 0]).tolist()
        if max(differences) > 8:
            errors.append(dict(argument=i, difference=differences))
        delta.extend(differences)
    return dict(
        cases=256,
        stable_steps=total,
        reference_intermediate_changes=extra,
        max_error_samples=max(delta),
        mean_error_samples=round(float(np.mean(delta)), 4),
        failed_cases=len(errors),
        failures=errors[:4],
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    c = Cartridge(args.model)
    cases = {}
    for group in ["E", "Instrument"]:
        for ch in [0, 1, 3]:
            lane = ["PU1", "PU2", "WAV", "NOI"][ch]
            stats = observe(c, group, ch)
            cases[group + " " + lane] = stats
            print(group, lane, stats, flush=True)
    args.out.write_text(
        json.dumps(
            dict(
                model=args.model, reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(), tests=cases
            ),
            indent=2,
        )
        + "\n"
    )
    assert not any(test["failed_cases"] for test in cases.values())


if __name__ == "__main__":
    main()
