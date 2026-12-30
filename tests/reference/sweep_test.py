# SPDX-License-Identifier: MPL-2.0
"""Test PU1's hardware sweep against LSDj on both SameBoy models."""

import argparse
import ctypes as ct
import json
from pathlib import Path

import numpy as np

from bench import Cartridge, backend, capture
from formats import FX, NB, rows

backend.gb_status.restype = ct.c_void_p
backend.gb_pu1_period.restype = ct.c_void_p
NB.sweep_probe.restype = ct.c_void_p

WINDOW = 8200


def transitions(values):
    indices = np.flatnonzero(np.diff(np.r_[0, values]))
    return np.column_stack((indices, values[indices])).tolist()


def measure(cart, model, note, nr10, fx):
    data = cart.reset()
    data[0] = note
    data[0x3081] = 0xF0
    data[0x3084] = nr10 ^ 0x7F
    if fx >= 0:
        data[0x4000] = FX.index("S")
        data[0x4FF0] = fx
    count = WINDOW + 3000
    assert backend.gb_status(count)
    _, bus = capture()
    regs = rows(bus, 0x14)
    start = regs[regs[:, 2] >= 128, 0].astype(int)
    assert len(start) == 1 + int(fx >= 0)
    # Compare from the first NR14 trigger. Keep the interval before
    # a following S write, including a second-trigger overflow.
    first, last = int(start[0]), int(start[-1])
    target = np.frombuffer(ct.string_at(backend.gb_pu1_period(), count * 2), "<u2")
    target = target[first : first + WINDOW].copy()
    src = NB.sweep_probe(note, nr10, 1 if model == "dmg" else 2, WINDOW, fx)
    actual = np.frombuffer(ct.string_at(src, WINDOW * 2), "<u2")
    ref, own = transitions(target), transitions(actual)
    raw = ref[:]
    # A new timer value sometimes appears for one sample between a sweep
    # writeback and the second overflow check. Record this separately.
    pulse = (
        len(ref) > 1 and ref[-1][1] == 0 and ref[-1][0] > last - first + 1 and ref[-1][0] - ref[-2][0] == 1
    )
    if pulse:
        del ref[-2]
        if len(ref) == 1:
            ref.clear()
    errors = [abs(a[0] - b[0]) for a, b in zip(ref, own)]
    match = [a[1] for a in ref] == [a[1] for a in own] and max(errors, default=0) <= 5
    return (
        match,
        errors,
        last - first,
        pulse,
        dict(
            note=note,
            nr10=nr10,
            command=fx,
            lsdj=raw,
            firmware=own,
            attack_differences=int((target[:24] != actual[:24]).sum()),
        ),
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    cart = Cartridge(args.model)
    results = {}
    for group, inputs in [
        ("instrument", ((k, i, -1) for k in (1, 13, 25, 49) for i in range(128))),
        ("command", ((k, 0, i) for k in (13, 25) for i in range(256))),
    ]:
        failures = []
        errors = []
        offsets = set()
        examples = []
        n = pulses = early = exact = 0
        for note, nr10, fx in inputs:
            ok, delta, offset, pulse, trace = measure(cart, args.model, note, nr10, fx)
            n += 1
            early += trace["attack_differences"]
            exact += int(trace["attack_differences"] == 0)
            pulses += int(pulse)
            offsets.add(offset)
            if not ok:
                failures.append(trace)
            errors.extend(delta)
            if (fx if fx >= 0 else nr10) in (0x17, 0x20, 0x22, 0x61, 0x79):
                examples.append(trace)
        results[group] = dict(
            cases=n,
            attack_samples_compared=n * 24,
            attack_sample_mismatches=early,
            exact_attacks=exact,
            transitions=len(errors),
            max_error_samples=max(errors),
            second_trigger_offsets=sorted(offsets),
            one_sample_pre_shutdown_pulses=pulses,
            failed_cases=len(failures),
            failures=failures[:6],
            examples=examples,
        )
        print(
            group,
            n,
            "cases",
            len(errors),
            "events, worst",
            max(errors),
            "samples",
            pulses,
            "brief writes,",
            len(failures),
            "mismatches",
            flush=True,
        )
    report = dict(model=args.model, rate_hz=44100, bpm=128, samples=WINDOW, tests=results)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    if any(group["failed_cases"] for group in results.values()):
        raise SystemExit("Sweep mismatch")


if __name__ == "__main__":
    main()
