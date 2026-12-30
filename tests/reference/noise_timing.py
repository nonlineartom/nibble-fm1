# SPDX-License-Identifier: MPL-2.0
"""Calibrate noise command timing at 128 BPM using isolated notes in LSDj 9.4.2.

Keep only the delay between the sequencer grid and a pitch write. Neither the
commands themselves nor the pitches, audio or project data enter the header.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import median

from audio_clock import clocks
from bench import Cartridge, ROM, ROOT
from formats import case
from noise_grid import representatives


def measure(cart, code, fx, safe):
    _, bus = case(cart, ch=3, code=code, fx=fx[0], param=int(fx[1:], 16), frames=90, safe=safe)
    data = clocks(bus)
    # In this setup the first 64 tracker ticks are exactly seven IRQs apart.
    step = 5852 * 7
    result = {}
    for time, addr, *_ in data[2:].tolist():
        if addr != 0x22:
            continue
        tick, delay = divmod(time, step)
        if tick > 64:
            break
        assert tick > 0 and tick not in result and 80 <= delay < 700, (cart.model, code, fx, tick, delay)
        result[tick] = delay
    assert len(result) > 0
    return result


def calibrate(model):
    cart = Cartridge(model)
    table = []
    examples = []
    cache = {}

    def add(notes, fx, safe):
        samples = []
        for note in notes:
            key = (note, fx, safe)
            if key not in cache:
                cache[key] = measure(cart, note, fx, safe)
            samples.append(cache[key])
        # On slow bends some ticks make no write. These slots are unused for
        # that rate. Use a representative delay if a different rate lands there.
        default = round(median(samples[0].values()))
        scale = 2 if model == "dmg" else 1
        row = []
        for tick in range(1, 65):
            actual = [sample[tick] for sample in samples if tick in sample]
            delay = round(median(actual)) if actual else default
            byte = delay // scale - 100
            assert 0 <= byte <= 255
            row.append(byte)
        examples.append(dict(notes=notes, command=fx, safe=safe, ticks=[len(seq) for seq in samples]))
        table.append(row)

    # The first group is long mode. The two short groups differ in timing
    # above the signed note boundary. Sample both directions of a bend.
    bends = [(5, 56), (62, 94), (98, 114)]
    lfo = [27, 79, 104]
    for safe in (0, 1):
        for i in range(3):
            for delta in (4, -4, 2, -2, 1, -1):
                add([bends[i][int(delta < 0)]], f"P{delta & 255:02X}", safe)
            add([lfo[i]], "V47", safe)
    if model == "cgb":
        # A quarter of the possible NR44 phases can clock an audible
        # impulse at divisor zero. Use more LFO speeds in this mode.
        for code in lfo:
            for fx in ("V93", "V53", "V97", "V5B", "VCB"):
                add([code], fx, 1)
    base_rows = len(table)
    patterns = representatives()
    for safe in (0, 1):
        for _, (code, command) in patterns:
            add([code], f"C{command:02X}", safe)
    raw = bytes(byte for row in table for byte in row)
    return dict(
        model=model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        stimuli=len(cache),
        profile_rows=len(table),
        base_rows=base_rows,
        chord_keys=[key for key, _ in patterns],
        ticks_per_row=64,
        bytes=len(raw),
        table_sha256=hashlib.sha256(raw).hexdigest(),
        examples=examples,
        delays=table,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--write", action="store_true", help="Update the header using both measured reports")
    args = ap.parse_args()
    target = ROOT / "fm1/noise_timing.h"
    if args.write:
        sys.path.insert(0, str(ROOT / "tools"))
        from noise_table import header

        text = header(
            *(json.loads((ROOT / f"docs/noise-timing-{m}.json").read_text()) for m in ("dmg", "cgb"))
        )
        target.write_text(text)
        print(target)
    else:
        if not args.model or not args.out:
            ap.error("Provide --model and --out or use --write")
        r = calibrate(args.model)
        args.out.write_text(json.dumps(r, separators=(",", ":")) + "\n")
        print(r["model"], r["stimuli"], "isolated inputs", r["bytes"], "bytes", r["table_sha256"])
