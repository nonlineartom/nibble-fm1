# SPDX-License-Identifier: MPL-2.0
"""Check gate expiry, pulse and noise E restarts and K followed by E.
The reference uses the real channel volume. A channel may remain powered
with its volume at zero, so NR52 alone cannot detect a K command.
"""

import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import numpy as np
from bench import Cartridge, backend, capture, ROM
from formats import NB, FX, rows

backend.gb_status.restype = backend.gb_levels.restype = ct.c_void_p
NB.strobe_probe.restype = ct.c_void_p


def edges(volume):
    times = np.flatnonzero(np.diff(volume > 0, prepend=False))
    held = times[np.diff(times, append=len(volume)) > 4]
    if not len(held):
        return []
    return held[np.diff(volume[held] > 0, prepend=False)].tolist()


def compare(c, ch, length, mode):
    data = c.reset([ch])
    i = ch * 16
    data[i] = 34
    data[0x3081 + i] = 0xF0
    data[0x3083 + i] = 128 - length if length else 0
    if mode == 2:
        data[i + 1] = 34
        data[0x7001 + i] = ch
    if mode != 3:
        data[0x4000 + i] = FX.index("K" if mode == 4 else "E")
        data[0x4FF0 + i] = 3 if mode == 4 else 0xC0
    if mode:
        data[0x4001 + i] = FX.index("E")
        data[0x4FF1 + i] = 0xC0
    n = 21900
    backend.gb_status(n)
    _, bus = capture()
    high = rows(bus, [0x14, 0x19, 0, 0x23][ch])
    strobes = high[high[:, 2] >= 128, 0].astype(int)
    initial = int(strobes[0])
    ref = np.frombuffer(ct.string_at(backend.gb_levels(), n * 4), "u1").reshape(n, 4)[initial:, ch]
    actual = np.frombuffer(
        ct.string_at(NB.strobe_probe(ch, 1 if c.model == "dmg" else 2, length, mode, n), n), "u1"
    )
    return edges(ref), edges(actual[: len(ref)]), (strobes - initial).tolist()


def measure(c, mode):
    errors = []
    diff = []
    total = 0
    records = []
    for ch in (0, 1, 3):
        for length in range(65):
            target, actual, observed = compare(c, ch, length, mode)
            total += 1
            deltas = [abs(a - b) for a, b in zip(target, actual)]
            diff.extend(deltas[1:])
            if len(actual) != len(target) or max(deltas, default=0) > (36 if mode == 4 else 15):
                errors.append([ch, length, target, actual, observed])
            if length in (0, 1, 2, 12, 64):
                records.append(
                    dict(
                        lane=ch,
                        length=length,
                        reference=target,
                        firmware=actual,
                        reference_triggers=observed,
                    )
                )
    print(mode, total, len(errors), max(diff), errors[:3], flush=True)
    return dict(
        cases=total,
        transitions=len(diff),
        max_error_samples=max(diff),
        failed_cases=len(errors),
        failures=errors[:6],
        examples=records,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    c = Cartridge(args.model)
    cases = {
        s: measure(c, i) for i, s in enumerate(["E", "E then E", "Two notes with E", "Late E", "K then E"])
    }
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
