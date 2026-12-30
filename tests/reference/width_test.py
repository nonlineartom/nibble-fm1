# SPDX-License-Identifier: MPL-2.0
"""Verify both pulses against every W argument on new and sustained notes."""

import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import numpy as np
from bench import Cartridge, ROM
from formats import NB, FX, rows


def sequence(cart, ch, duty, base, held):
    data = cart.reset([ch])
    i = ch * 16
    data[0x3081 + i] = 0xF0
    data[0x3087 + i] = duty << 6 | 3
    data[0x1090:0x1092] = [1, 0]
    for row in range(16):
        k = i + row
        data[k] = 34 if not held or row == 0 else 0
        data[0x7000 + k] = ch if data[k] else 255
        data[0x4000 + k] = FX.index("W")
        data[0x4FF0 + k] = base + row
    _, bus = cart.play(25)
    starts = rows(bus, 0x14 + 5 * ch)
    attacks = starts[starts[:, 2] >= 128, 0].astype(int)
    width = rows(bus, 0x11 + 5 * ch).astype(int)
    # A row is seven fast interrupts at 128 BPM. Capture the last duty
    # write in each row, after the instrument load and command.
    row_samples = 7 * 11704 * 44100 / 4194304

    def index(t):
        return np.rint((t - attacks[0]) / row_samples).astype(int)

    ids = index(width[:, 0])
    assert all(np.any(ids == j) for j in range(16))
    duty_read = [int(width[ids == j, 2][-1] >> 6) for j in range(16)]
    triggers = np.bincount(index(attacks), minlength=16)[:16].tolist()
    got = np.empty(32, np.uint8)
    n = NB.width_phrase(1 + (cart.model == "cgb"), ch, duty, base, held, ct.c_void_p(got.ctypes.data))
    assert n == 16, (ch, duty, base, held, n)
    errors = []
    for r in range(16):
        if duty_read[r] != got[r] or triggers[r] != got[16 + r]:
            errors.append(
                dict(
                    argument=base + r,
                    tracker=[duty_read[r], triggers[r]],
                    firmware=[int(got[r]), int(got[r + 16])],
                )
            )
    return errors, sum(triggers), duty_read


def run(cart):
    results = {}
    for ch in range(2):
        for held in [False, True]:
            cases = hits = 0
            failures = []
            for duty in range(4):
                for base in range(0, 256, 16):
                    errors, n, levels = sequence(cart, ch, duty, base, held)
                    cases += 16
                    hits += n
                    failures.extend(dict(duty=duty, **e) for e in errors)
            key = "PU" + str(ch + 1) + ("_held" if held else "_struck")
            results[key] = dict(
                cases=cases,
                high_writes=hits,
                mismatches=len(failures),
                examples=failures[:4],
                last_16_duties=levels,
            )
            print(key, cases, "writes", hits, "mismatches", len(failures), flush=True)
    return dict(
        model=cart.model, reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(), tests=results
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--model", required=True, choices=["dmg", "cgb"])
    args = p.parse_args()
    result = run(Cartridge(args.model))
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    assert all(t["mismatches"] == 0 for t in result["tests"].values())
