# SPDX-License-Identifier: MPL-2.0
"""Exercise KIT clocks, slicing and the mixer as a black box.

The C transport receives a constant-value dummy bank. Its hit length is the
same as the calibration hit. No cartridge sample content goes into Nibble.
The separate mixer test checks aggregate arithmetic in memory. Only counts
are retained, never hit data or recordings.
"""

import argparse
import ctypes as ct
import hashlib
import json
import random
from pathlib import Path

import numpy as np

from bench import Cartridge, ROM
from formats import periods, rows, FX, NB


def play(
    cart,
    note=0x10,
    loop=0,
    length=0,
    off=0,
    speed=0,
    tune=0,
    clip=0,
    fx="-",
    arg=0,
    frames=13,
    pitch=0,
    vib=1,
):
    data = cart.reset([2])
    data[32] = note
    data[0x7020] = 2
    data[0x4020] = FX.index(fx)
    data[0x5010] = arg
    flags = vib + (0, 16, 128, 64)[pitch] + 64 * bool(loop)
    data[0x30A0:0x30B0] = [
        2,
        0xA8,
        64 * speed + 128 * (loop == 2),
        length,
        255,
        flags,
        0,
        3,
        tune,
        0,
        0xD0 + clip,
        length,
        off,
        0,
        0,
        0,
    ]
    return cart.play(frames)[1]


def compare(
    cart,
    fx="-",
    arg=0,
    pitch=0,
    vib=1,
    speed=0,
    tune=0,
    off=0,
    length=16,
    loop=0,
    blocks=42,
    cap=50,
):
    note = 16 if blocks == 42 else 64
    bus = play(
        cart,
        fx=fx,
        arg=arg,
        pitch=pitch,
        vib=vib,
        speed=speed,
        tune=tune,
        off=off,
        length=length,
        loop=loop,
        note=note,
        frames=(cap * (1 + speed)) // 6 + 9,
    )
    # Each new block has a short priming trigger followed by the timer
    # write. Count the pairs. A large bend can set NR34's trigger bit
    # on the second write as well.
    high = rows(bus, 0x1E)
    assert len(high) % 2 == 0 and np.all(high[::2, 2] == 0x87)
    tt = high[::2, 0].astype(int)[:cap]
    if len(tt):
        tt -= tt[0]
        timers = periods(bus, 2)
        assert np.all(timers[::2, 1] == 32)
        pp = timers[1::2, 1].astype(int)[:cap]
    else:
        pp = np.zeros(0, dtype=int)
    cfg = bytes(
        [
            1 if cart.model == "dmg" else 2,
            FX.index(fx),
            arg,
            pitch,
            vib,
            speed,
            tune,
            off,
            length,
            loop,
        ]
    )
    out = (ct.c_int * cap)()
    divs = (ct.c_int * cap)()
    n = NB.kit_probe(cfg, blocks, out, divs, cap)
    assert 0 <= n <= cap
    return tt, np.array(out[:n]), pp, np.array(divs[:n])


def check(cart, cases):
    worst = tested = frames = 0
    errors = []
    for config in cases:
        t, u, p, q = compare(cart, **config)
        tested += 1
        frames += len(t)
        delta = int(np.max(abs(t - u))) if len(t) == len(u) and len(t) else 0
        worst = max(worst, delta)
        if len(t) != len(u) or not np.array_equal(p, q) or delta > 5:
            errors.append(
                dict(
                    settings=config,
                    reference_blocks=len(t),
                    firmware_blocks=len(u),
                    worst_samples=delta,
                    timer_differences=int((p != q).sum()) if len(p) == len(q) else None,
                )
            )
    stats = dict(
        cases=tested,
        reference_transfers=frames,
        max_error_samples=worst,
        failed_cases=len(errors),
        failures=errors[:5],
    )
    print(stats, flush=True)
    return stats


def mixer(cart):
    def levels(x, y, clip=0):
        writes = play(cart, note=x * 16 + y, clip=clip, length=11, frames=9)
        data = writes[writes[:, 1] >= 0x30, 2].astype(int)
        assert len(data) == 11 * 16
        return np.stack([data >> 4, data & 15], -1).ravel()

    modes = {}
    for n, name in enumerate(("HARD", "SOFT", "FOLD", "WRAP")):
        total = failed = 0
        sums = set()
        for a, b in ((1, 1), (2, 2), (1, 2), (1, 5), (4, 5), (5, 6)):
            x = levels(a, 0)
            y = levels(0, b)
            z = levels(a, b, n)
            for value, result in zip((x + y - 16).tolist(), z.tolist()):
                total += 1
                failed += NB.nb_kit_clip(value, n) != result
                sums.add(value)
        assert len(sums) == 31
        modes[name] = dict(levels=len(sums), samples=total, different=failed)
    return dict(modes=modes, failed_cases=sum(m["different"] for m in modes.values()))


def page_cases():
    """Check changes to both nibbles near low-byte wraps and the end of a sample."""
    for size in (1, 2, 4, 5, 7, 8, 10, 12, 14):
        for off in (
            0,
            1,
            4,
            8,
            9,
            10,
            11,
            12,
            14,
            16,
            17,
            19,
            21,
            22,
            23,
            24,
            25,
            26,
            28,
            30,
            32,
            35,
            36,
            37,
            38,
            39,
            40,
            41,
            42,
            43,
        ):
            for x, y in (
                (-8, 0),
                (-8, 6),
                (-8, -7),
                (-6, 2),
                (-5, -4),
                (-3, -1),
                (-2, 0),
                (-1, 1),
                (0, -6),
                (4, 3),
                (7, 0),
                (7, -6),
            ):
                yield dict(
                    fx="S", off=off, length=size, arg=(x % 16) * 16 + y % 16, cap=46
                )
    rng = random.Random(4294)
    for _ in range(2000):
        off = rng.randrange(43)
        size = rng.randrange(30)
        arg = rng.randrange(-8, 8) % 16 * 16 + rng.randrange(-8, 8) % 16
        yield dict(fx="S", off=off, length=size, arg=arg, cap=46)


def main(model):
    c = Cartridge(model)
    tests = {}
    for blocks in (42, 383):
        # Establish the available length independently with no slice.
        times, ours, _, _ = compare(c, blocks=blocks, length=0, cap=blocks + 1)
        assert len(times) == len(ours) == blocks
    tests["fine"] = check(
        c, (dict(speed=s, tune=t, length=4, cap=5) for s in (0, 1) for t in range(256))
    )
    tests["slices"] = check(
        c,
        (
            dict(fx=f, off=o, length=n, arg=a, cap=cap)
            for f, o, n, cap in [("S", 4, 8, 25), ("F", 20, 0, 45)]
            for a in range(256)
        ),
    )
    tests["motion"] = check(
        c,
        (
            dict(fx=fx, speed=s, pitch=pitch, arg=a, cap=25, length=22)
            for fx in ["V", "P"]
            for pitch in range(3)
            for s in (0, 1)
            for a in (1, 5, 9, 16, 26, 45, 55, 120, 127, 128, 144, 197, 241, 255)
        ),
    )
    tests["repeat"] = check(
        c,
        (
            dict(speed=s, length=l, off=3, loop=lp, cap=45)
            for lp in (1, 2)
            for s in (0, 1)
            for l in (2, 4, 9, 16)
        ),
    )
    tests["long_seek"] = check(
        c,
        (
            dict(fx="F", off=120, length=0, arg=a, cap=390, blocks=383)
            for a in (0, 1, 16, 17, 30, 64, 104, 127, 128, 178, 219, 255)
        ),
    )
    tests["mixer"] = mixer(c)
    # These edge cases intentionally include settings that move a
    # one-block loop before its start near a cartridge address boundary.
    boundary = check(
        c,
        (
            dict(fx=fx, off=off, length=n, arg=arg, cap=65)
            for fx in ("F", "S")
            for off, n in ((0, 0), (19, 30), (2, 2), (5, 6), (10, 1), (16, 0), (250, 0))
            for arg in range(0, 256, 7)
        ),
    )
    return dict(
        model=model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        tests=tests,
        edge_cases=boundary,
        pages=check(c, page_cases()),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    report = main(opt.model)
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    if (
        any(s["failed_cases"] for s in report["tests"].values())
        or report["edge_cases"]["failed_cases"]
        or report["pages"]["failed_cases"]
    ):
        raise SystemExit("Inspect kit clocks, arithmetic or new boundary behavior")
