# SPDX-License-Identifier: MPL-2.0
"""Regenerate a wave on the SYNTH screen, then compare 32 4-bit DAC levels."""

import argparse
import ctypes as ct
import json
from pathlib import Path

import numpy as np
from bench import BUILD, Cartridge, backend, navigate, restore, run, tap
from formats import NB
from expressions import summary

NB.generate_bank.restype = ct.c_void_p
NB.custom_bank.restype = ct.c_void_p


def oscillator(cart):
    tap("l")
    for d in "rrru":
        navigate(d)
    backend.gb_mark()


def compare(osc=0, filter=0, dist=0, phase=0, gain=16, cut=255, q=0, bias=0, limit=15, depth=0):
    restore()
    ram = (ct.c_ubyte * 131072).from_address(backend.gb_ram())
    # In v22 the limit parameter is stored relative to F. Use equal endpoints
    # so that we can test synthesis independently of morph interpolation.
    endpoint = [gain, cut, depth, bias]
    limit_byte = (limit - 15) & 255
    ram[0x3EB2:0x3EC2] = (
        [osc - 1 if osc else 1, filter, q * 17, dist, phase] + endpoint * 2 + [limit_byte, limit_byte, 0]
    )
    run("a", 5)
    run("al" if osc == 0 else "ar", 4)
    run("a", 4)
    run("", 22)
    assert ram[0x3EB2] == osc
    expected = bytes(ram[0x6000:0x6010])
    settings = bytes([[1, 0, 2][osc], filter, dist, phase] + [gain, cut, q, bias, limit, depth] * 2)
    observed = ct.string_at(NB.generate_bank(settings), 16)

    def unpack(data):
        return np.array([int(v, 16) for v in data.hex()])

    return unpack(observed) - unpack(expected)


def compare_custom(bank=0, phase=0, depth=0, gain=16, limit=15, bias=0, dist=0):
    """Select W.F0 or W.F1 by pressing A+RIGHT on the SIGNAL field."""
    restore()
    ram = (ct.c_ubyte * 131072).from_address(backend.gb_ram())
    if bank:
        run("b", 5)
        run("br", 4)
        run("b", 4)
        run("", 16)
    endpoint = [gain, 255, depth, bias]
    ceiling = (limit - 15) & 255
    off = 0x3EB2 + 16 * bank
    ram[off : off + 16] = [2, 0, 0, dist, phase] + endpoint * 2 + [ceiling, ceiling, 0]
    source = bytes.fromhex("035f2398016abc74edcba9876543210f")
    p = 0x6F00 + 16 * bank
    ram[p : p + 16] = source
    run("a", 5)
    run("ar", 4)
    run("a", 4)
    run("", 22)
    assert ram[off] == 3
    start = 0x6000 + 256 * bank
    expected = bytes(ram[start : start + 16])
    settings = bytes([3, 0, dist, phase] + [gain, 255, 0, bias, limit, depth] * 2)
    observed = ct.string_at(NB.custom_bank(bank, source, settings), 16)
    return np.array([int(x, 16) - int(y, 16) for x, y in zip(observed.hex(), expected.hex())])


def compare_bank(osc, phase, dist, filt, left, right, source):
    """Measure all 512 values in a new, mixed-parameter 16-frame bank."""
    restore()
    ram = (ct.c_ubyte * 131072).from_address(backend.gb_ram())

    def endpoint(values):
        return [values[0], values[1], values[5], values[3]]

    ram[0x3EB2:0x3EC2] = [
        osc - 1 if osc else 1,
        filt,
        (left[2] << 4) | right[2],
        dist,
        phase,
        *endpoint(left),
        *endpoint(right),
        (left[4] - 15) & 255,
        (right[4] - 15) & 255,
        0,
    ]
    ram[0x6F00:0x6F10] = source
    # Some combinations take over 100 video frames on DMG. Wait for the
    # last frame of the bank to change, then let the editor finish the draw.
    marker = bytes.fromhex("0123456789abcdef02468ace13579bdf")
    ram[0x60F0:0x6100] = marker
    run("a", 5)
    run("al" if osc == 0 else "ar", 4)
    run("a", 4)
    for _ in range(80):
        run("", 8)
        if bytes(ram[0x60F0:0x6100]) != marker:
            break
    else:
        raise AssertionError("Unfinished synth bank")
    run("", 12)
    assert ram[0x3EB2] == osc
    settings = bytes([[1, 0, 2, 3][osc], filt, dist, phase] + left + right)
    pointer = NB.custom_bank(0, source, settings) if osc == 3 else NB.generate_bank(settings)
    actual = ct.string_at(pointer, 256)
    expected = bytes(ram[0x6000:0x6100])
    return np.array([int(x, 16) - int(y, 16) for x, y in zip(actual.hex(), expected.hex())])


def mixed_banks(n, seed, extreme=False):
    rng = np.random.default_rng(seed)
    limits = [256, 256, 16, 256, 256, 32] if extreme else [64, 256, 16, 32, 32, 32]
    errors = []
    for i in range(n):
        l, r = rng.integers([0] * 6, limits, size=(2, 6)).tolist()
        errors.append(compare_bank((i // 4) % 4, i % 4, i % 3, (i // 16) % 4, l, r, rng.bytes(16)))
    return result(errors)


def result(errors):
    return dict(summary(errors), mean_absolute_error=round(float(np.abs(errors).mean()), 5))


def measure(cart):
    oscillator(cart)
    report = {}
    group = []
    for osc, name in enumerate(("saw", "square", "triangle")):
        errors = [
            compare(osc, f, cut=cut, q=q)
            for f in range(4)
            for cut in (0, 16, 32, 64, 72, 128, 178, 244, 255)
            for q in (0, 2, 8, 15)
        ]
        group.extend(errors)
        report[name] = result(errors)
        print(name, report[name], flush=True)
    report["all filters"] = result(group)
    for phase, name in enumerate(("pinch", "warp", "sync", "sync2")):
        report[name] = result(
            [compare(o, phase=phase, depth=d) for o in range(3) for d in (0, 1, 2, 4, 8, 12, 16, 24, 28, 31)]
        )
    for dist, name in enumerate(("clip", "fold", "wrap")):
        report[name] = result(
            [
                compare(o, dist=dist, gain=g, limit=l)
                for o in range(3)
                for g in (8, 16, 24, 32, 55)
                for l in (8, 15, 22)
            ]
        )
    report["W.F0 phase"] = result([compare_custom(0, m, d) for m in range(4) for d in range(32)])
    report["W.F0 distortion"] = result(
        [
            compare_custom(0, dist=dist, gain=g, limit=l)
            for dist in range(3)
            for g in (0, 1, 8, 16, 20, 24, 32, 64, 255)
            for l in (0, 1, 2, 7, 8, 15, 16, 22, 255)
        ]
    )
    report["W.F1"] = result([compare_custom(1, gain=g) for g in range(1, 32)])
    report["Mixed banks"] = mixed_banks(128, 7291)
    report["Extreme banks"] = mixed_banks(64, 11881, True)
    for k, v in report.items():
        print(k, v)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=("dmg", "cgb"), default="dmg")
    ap.add_argument("--out", type=Path, default=BUILD / "synth.json")
    opt = ap.parse_args()
    report = measure(Cartridge(opt.model))
    opt.out.write_text(json.dumps({"model": opt.model, "tests": report}, indent=2) + "\n")
    for name in report:
        assert report[name]["max_error"] == 0, name
