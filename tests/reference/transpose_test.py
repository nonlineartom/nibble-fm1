# SPDX-License-Identifier: MPL-2.0
"""Play shifts through three pitched channels and the noise scale.
Project transpose is cached by the tracker. Change that setting using its UI.
"""

import argparse
import json
from pathlib import Path

from bench import Cartridge, backend, navigate, tap
from formats import NB, periods, rows


def project(cart, target):
    ram = cart.reset(range(4))
    navigate("u")
    tap("d")
    amount = target - int.from_bytes(bytes([ram[0x3FB5]]), "little", signed=True)
    while amount:
        button = ("u" if amount > 0 else "d") if abs(amount) >= 12 else ("r" if amount > 0 else "l")
        tap("a" + button)
        amount -= dict(u=12, d=-12, r=1, l=-1)[button]
    tap("u")
    navigate("d")
    assert ram[0x3FB5] == target & 255
    cart.defaults = bytes(ram[:0x8000])
    backend.gb_mark()


def compare(cart, shift, cases):
    channels = list(cases)
    data = cart.reset(channels)
    for ch, (note, chain, enabled) in cases.items():
        i = 16 * ch
        data[i] = note
        data[0x2880 + i] = chain & 255
        data[0x3085 + i] = 1 if enabled else 33
    _, bus = cart.play(8)
    results = []
    for ch in channels:
        note, chain, enabled = cases[ch]
        events = rows(bus, 0x22)[:, (0, 2)] if ch == 3 else periods(bus, ch)
        value = int(events[-1, 1]) if len(events) else -1
        actual = NB.transpose_probe(ch, note, chain, shift, int(enabled))
        results.append(
            dict(
                track=ch, note=note, chain=chain, project=shift, enabled=enabled, lsdj=value, firmware=actual
            )
        )
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", required=True, type=Path)
    opt = ap.parse_args()
    cart = Cartridge(opt.model)
    groups = {}
    results = []
    for code in (1, 25, 97):
        for chain in range(-128, 128):
            results.extend(compare(cart, 0, {ch: (code, chain, True) for ch in range(3)}))
    groups["chain"] = results
    results = []
    for k in (1, 61, 120):
        for dest in range(121):
            results.extend(compare(cart, 0, {3: (k, dest - k, True)}))
    groups["noise"] = results
    results = []
    # Single button changes, including steps on the way back down, avoid
    # triggering the program's double-tap shortcut.
    seen = set()
    for shift in (1, 0, 12, 24, 12, 0, -1, 0, -12, -24):
        project(cart, shift)
        if shift in seen:
            continue
        seen.add(shift)
        for enabled in (False, True):
            for k in (1, 25, 80, 97):
                for chain in (-24, -12, -1, 0, 5, 12, 24):
                    cases = {ch: (k, chain, enabled) for ch in range(3)}
                    cases[3] = (55, chain, enabled)
                    results.extend(compare(cart, shift, cases))
    groups["project and switch"] = results
    tests = {}
    for name, data in groups.items():
        bad = [row for row in data if row["lsdj"] != row["firmware"]]
        tests[name] = dict(
            cases=len(data),
            failed_cases=len(bad),
            failures=bad[:10],
            examples=data[:: max(1, len(data) // 12)],
        )
        print(name, len(data), "cases", len(bad), "failed", bad[:2], flush=True)
    report = dict(model=opt.model, tests=tests)
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    if any(group["failed_cases"] for group in tests.values()):
        raise SystemExit("Transposition mismatch")


if __name__ == "__main__":
    main()
