# SPDX-License-Identifier: MPL-2.0
"""Observe register state by tick, including delays and independent table columns."""

import argparse
from collections import defaultdict
import json
from math import ceil
from pathlib import Path

from bench import BUILD, Cartridge
from formats import NB, FX, periods


def compare(
    cart,
    origin,
    count=40,
    notes=(13,),
    ids=(0,),
    commands=None,
    table=None,
    left=None,
    right=None,
    levels=None,
    groove=(6,),
    g1=(3,),
    step=False,
    rate=0,
):
    ram = cart.reset([0])
    ram[0x3081] = 0xF0
    ram[0x3087] = 0x83
    ram[0x3085] = 17 | (8 if step else 0)
    ram[0x3088] = rate
    enable = table is not None or left is not None or levels is not None or right is not None
    ram[0x3086] = 32 if enable else 0
    cells = bytearray([0, 255, 0, 0] * 16)
    pat = bytearray(96)
    grooves = bytearray(32)
    for i, n in enumerate(notes):
        ram[i] = cells[4 * i] = n
    for i, n in enumerate(ids):
        ram[0x7000 + i] = cells[4 * i + 1] = n
    for i, n in enumerate(table or ()):
        ram[0x3480 + i] = pat[6 * i + 1] = n & 255
    for i, n in enumerate(levels or ()):
        ram[0x1690 + i] = pat[6 * i] = n
    for fx, p, a, dest, stride, col in [
        (commands, 0x4000, 0x4FF0, cells, 4, 2),
        (left, 0x3680, 0x3880, pat, 6, 2),
        (right, 0x3A80, 0x3C80, pat, 6, 4),
    ]:
        for i, spec in (fx or {}).items():
            ram[p + i] = dest[i * stride + col] = FX.index(spec[0])
            ram[a + i] = dest[i * stride + col + 1] = int(spec[1:], 16)
    for row, g in enumerate((groove, g1)):
        for i, n in enumerate(g):
            grooves[16 * row + i] = n
    ram[0x1090:0x10B0] = grooves
    NB.sequence_setup(bytes(cells), bytes(pat), bytes(grooves), int(enable), int(step), rate)
    tick = 44100 * 60 / (128 * 24)
    _, bus = cart.play(ceil((count * tick + origin) / 730) + 5)
    # The DMG writes three NR12 values to decrease the DAC by one, or
    # a single 08 to increase it. Treat each group as a level update.
    log = defaultdict(list)
    for t, r, a in bus.astype(int):
        log[max(0, round((t - origin) / tick))].append((r, a))
    mult = 0x77
    pan = duty = amp = div = lo = 0
    errors = []
    for i in range(count):
        for r, a in log[i]:
            if r == 0x13:
                lo = a
            elif r == 0x14:
                div = 2048 - ((a & 7) << 8) - lo
            elif r == 0x24:
                mult = a & 119
            elif r == 0x11:
                duty = a >> 6
            elif r == 0x25:
                pan = ((a & 16) >> 4) + 2 * (a & 1)
            elif r == 0x12:
                if a == 0xF8:
                    amp = 15
                elif a == 9:
                    amp = (amp - 1) & 15
                elif a == 8:
                    amp = (amp + 1) & 15
        actual = NB.sequence_step()
        parts = (
            actual & 4095,
            (actual >> 12) & 15,
            (actual >> 16) & 119,
            (actual >> 24) & 3,
            (actual >> 26) & 3,
        )
        target = (div if amp else 0, amp, mult, pan, duty)
        for k in range(5 if amp else 3):
            if parts[k] != target[k]:
                errors.append(
                    dict(
                        tick=i,
                        field=("timer", "level", "master", "pan", "duty")[k],
                        tracker=int(target[k]),
                        firmware=parts[k],
                    )
                )
    return errors


def measure(cart):
    ram = cart.reset()
    ram[0] = 13
    _, bus = cart.play(8)
    t = int(periods(bus)[0, 0])
    results = {}

    def group(label, cases):
        failures = {}
        ticks = 0
        for name, case in cases:
            diff = compare(cart, t, **case)
            if diff:
                failures[name] = dict(total=len(diff), examples=diff[:3])
            ticks += case.get("count", 40)
        results[label] = dict(cases=len(cases), ticks=ticks, failures=failures)
        print(label, ticks, len(failures), "failed", str(failures)[:280], flush=True)

    phrase = dict(notes=list(range(13, 29)), ids=[0] * 16)
    group(
        "Delays and note cuts",
        [
            (str(fx), dict(phrase, commands=fx, count=48))
            for fx in (
                [{0: f"D{i:02X}"} for i in (0, 1, 3, 5, 6, 7, 8, 10, 11, 16, 22, 31, 36)]
                + [{0: "D08", 1: "D04"}, {0: "D0F", 1: "D02"}, {0: "D0F", 1: "D0F"}, {1: "D0C", 3: "D03"}]
                + [{0: f"K{i:02X}", 1: "D03"} for i in range(12)]
            )
        ],
    )
    group(
        "Hops",
        [
            (str(fx), dict(phrase, groove=(2,), commands={4: "H" + fx}, count=26))
            for fx in ("00", "01", "02", "10", "11", "12", "20", "22", "32", "43")
        ],
    )
    group(
        "Mixer",
        [(str(i), dict(commands={0: "M44", 1: f"M{i:X}{15 - i:X}", 2: "M77"}, count=14)) for i in range(16)]
        + [
            ("route", dict(commands={0: "O01", 1: "O02", 2: "O03", 3: "O00"})),
            ("duty", dict(commands={0: "W00", 1: "W01", 2: "W02", 3: "W03"})),
        ],
    )
    group(
        "Grooves",
        [
            (str(g), dict(phrase, groove=g))
            for g in ((6,), (3,), (7, 5), (7, 6, 4), (1, 8, 3, 3), (11, 5, 12, 1, 1))
        ]
        + [("change", dict(phrase, commands={2: "G01", 6: "G00"}, g1=(2, 4)))],
    )
    group(
        "Tables",
        [
            ("step", dict(phrase, step=True, groove=(2,), table=[0, 2, 4, 6], left={2: "H10"})),
            ("loop", dict(table=[0, 2, 4, 6], left={2: "H10"})),
            ("nested", dict(table=list(range(16)), left={4: "H21", 8: "H10"})),
            ("groove", dict(table=[0, 2, 4, 6], left={0: "G01", 3: "H00"})),
            ("right", dict(table=[0, 2, 4, 6], right={0: "G01", 3: "H00"})),
            ("stop", dict(table=list(range(16)), commands={1: "A20"})),
            ("restart", dict(table=list(range(16)), commands={1: "A00"})),
            (
                "both",
                dict(
                    table=[0, -5, -12, 7],
                    left={0: "O01", 1: "O02", 2: "O03"},
                    right={0: "W00", 1: "W03", 2: "W02", 3: "H00"},
                ),
            ),
            ("slide", dict(table=[0, 7] + [0] * 14, left={1: "L05"})),
            ("arpeggio", dict(table=[0, 4, 7], right={3: "H00"})),
        ],
    )
    levels = [0x82, 0x41, 0x71, 0x0F]
    group(
        "Table envelope",
        [
            (str(l), dict(levels=l))
            for l in (
                levels,
                [0x81, 0x41, 0x61, 0x0F],
                [0x83, 0x71, 0x81],
                [0x80, 0x00, 0x51, 0x01],
                [0xF2, 0x81, 0x0F],
                [0x81, 0, 0xC1, 0x0F],
            )
        ]
        + [
            ("step", dict(phrase, levels=levels, groove=(5,), step=True)),
            ("another groove", dict(levels=levels, left={0: "G01", 3: "H00"}, g1=(2, 3, 2, 3))),
            ("stop", dict(levels=levels, commands={1: "A20"})),
            ("restart", dict(levels=levels, commands={1: "A00"})),
        ],
    )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", choices=("dmg", "cgb"), default="dmg")
    p.add_argument("--out", type=Path, default=BUILD / "sequences.json")
    opt = p.parse_args()
    results = measure(Cartridge(opt.model))
    opt.out.write_text(json.dumps({"model": opt.model, "tests": results}, indent=2) + "\n")
    assert not any(row["failures"] for row in results.values())
