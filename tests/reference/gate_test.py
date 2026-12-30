# SPDX-License-Identifier: MPL-2.0
"""Measure the 256 Hz gate. Observe NR52 separately from the sound callback."""

import argparse
import ctypes as ct
import json
from pathlib import Path

import numpy as np

from bench import Cartridge, backend
from formats import NB

backend.gb_status.restype = ct.c_void_p
NB.gate_probe.restype = ct.c_void_p


def edges(raw, n, channel):
    assert raw
    bits = np.frombuffer(ct.string_at(raw, n), dtype="u1") >> channel & 1
    change = np.flatnonzero(np.diff(np.r_[0, bits]))
    assert len(change) > 0
    return (change - change[0]).tolist()


def compare(cart, ch, code, period, second):
    data = cart.reset([ch])
    i = 16 * ch
    data[i] = 60 if ch == 3 else 34
    if second:
        data[i + 1] = data[i]
        data[0x7001 + i] = ch
    data[0x3081 + i] = 0xF0
    data[0x3083 + i] = 128 - period if period else 0
    n = 20000 if second else 15000
    target = edges(backend.gb_status(n), n, ch)
    ours = edges(NB.gate_probe(ch, period, code, n, int(second)), n, 0)
    return target, ours


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    cart = Cartridge(args.model)
    model_id = 1 if args.model == "dmg" else 2
    results = {}
    for ch, name in [(0, "PU1"), (1, "PU2"), (3, "NOI")]:
        failures = []
        errors = []
        examples = []
        count = 0
        for second in (False, True):
            for period in range(65):
                ref, nb = compare(cart, ch, model_id, period, second)
                count += 1
                err = [abs(a - b) for a, b in zip(ref[1:], nb[1:])]
                if len(ref) != len(nb) or max(err, default=0) > 5:
                    failures.append([period, second, ref, nb])
                if period in (1, 2, 12, 64):
                    examples.append(dict(length=period, twice=second, lsdj=ref, firmware=nb))
                errors.extend(err)
        results[name] = dict(
            cases=count,
            transitions=len(errors),
            max_error_samples=max(errors),
            failed_cases=len(failures),
            failures=failures[:6],
            examples=examples,
        )
        print(
            name,
            count,
            "cases",
            len(errors),
            "edges, worst",
            max(errors),
            "samples",
            len(failures),
            "failed",
            failures[:3],
            flush=True,
        )
    report = dict(model=args.model, rate_hz=44100, bpm=128, aligned_at_first_trigger=True, tests=results)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    if any(group["failed_cases"] for group in results.values()):
        raise SystemExit("Gate mismatch")


if __name__ == "__main__":
    main()
