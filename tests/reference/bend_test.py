# SPDX-License-Identifier: MPL-2.0
"""Compare long, bidirectional bends across and beyond both ends of the scale."""

import argparse
import json
from pathlib import Path

import numpy as np

from bench import Cartridge
from formats import FAST, case, periods, probe, synth


def measure(cart, ch, pitch):
    failures = []
    total = cases = 0
    for code in [1, 5, 13, 25, 34, 49, 73, 85, 97]:
        for delta in [1, 4, 8, 13, 16, 30, 32, 63, 64, 125, 127, -8, -16, -64, -127, -128]:
            _, bus = case(
                cart,
                ch=ch,
                code=code,
                pitch=pitch,
                fx="P",
                param=delta & 255,
                frames=24 if pitch != 1 else 75,
            )
            target = periods(bus, ch).astype(int)
            if ch == 2:
                # WAV uploads start with a one-sample trigger at 0x7E0.
                # Check this priming event, then inspect the played pitch.
                assert target[0, 1] == 32 and target[1, 0] - target[0, 0] <= 3
                target = target[1:]
            if pitch == 2:
                target = target[-1:]
            freq = 44100 * 60 / 24 / 128 if pitch == 1 else FAST
            prev = -1
            errors = []
            limit = 100 if pitch in (0, 3) else 60 if pitch == 1 else 1
            assert len(target) >= limit
            for i, (_, want) in enumerate(target[:limit]):
                at = int(np.ceil(i * freq))
                synth(at - prev)
                prev = at
                got = probe(1)
                total += 1
                if got != want:
                    errors.append((i, int(want), got))
            if errors:
                failures.append((code, delta, len(errors), errors[:3]))
            cases += 1
    return dict(cases=cases, samples=total, failed_cases=len(failures), examples=failures[:4])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    cart = Cartridge(args.model)
    results = {}
    for k, mode in enumerate(("FAST", "TICK", "STEP", "DRUM")):
        for ch, name in enumerate(("PU1", "PU2", "WAV")):
            key = name + " " + mode
            results[key] = measure(cart, ch, k)
            print(key, results[key], flush=True)
    args.out.write_text(json.dumps(dict(model=args.model, tests=results), indent=2) + "\n")
    if any(result["failed_cases"] for result in results.values()):
        raise SystemExit("Bend mismatch")


if __name__ == "__main__":
    main()
