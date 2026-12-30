# SPDX-License-Identifier: MPL-2.0
"""Observe staggered writes and repeated duty steps in the running tracker."""

import argparse
import json
import hashlib
from pathlib import Path
import numpy as np
from bench import Cartridge, ROM
from formats import FX, NB, rows, synth
from motion import metrics


def strike(cart, mask, commands):
    active = [i for i in range(4) if mask & (1 << i)]
    d = cart.reset(active)
    cmds = bytearray()
    for ch, (fx, arg) in enumerate(commands):
        i = 16 * ch
        d[i] = 34 if ch != 3 else 58
        d[0x7000 + i] = ch
        d[0x4000 + i] = FX.index(fx)
        d[0x4FF0 + i] = arg
        if ch in (0, 1):
            d[0x3087 + i] = 0x83
        if ch != 2:
            d[0x3081 + i] = 0xF0
        cmds.extend([FX.index(fx), arg])
    _, bus = cart.play(10)
    times = []
    for addr in [0x14, 0x19, 0x1E, 0x23]:
        r = rows(bus, addr)
        t = r[r[:, 2] >= 128, 0].astype(int)
        times.append(int(t[0]) if len(t) else -1)
    first = min(t for t in times if t >= 0)
    times = [t - first if t >= 0 else -1 for t in times]
    NB.chord(mask, 1 if cart.model == "dmg" else 2, bytes(cmds))
    ours = [NB.channel_start(ch) for ch in range(4)]
    assert all((a == -1) == (b == -1) for a, b in zip(times, ours)), (times, ours, mask, commands)
    return dict(
        mask=mask, commands=" ".join(f"{f}{a:02X}" for f, a in commands), tracker=times, firmware=ours
    )


def summarize(records):
    delta = [abs(a - b) for r in records for a, b in zip(r["tracker"], r["firmware"]) if a >= 0]
    return dict(
        cases=len(records),
        attacks=len(delta),
        max_error_samples=max(delta),
        mean_absolute_error_samples=round(float(np.mean(delta)), 4),
        p95_samples=float(np.percentile(delta, 95)),
        worst=max(records, key=lambda r: max(abs(a - b) for a, b in zip(r["tracker"], r["firmware"]))),
        examples=records[:15],
    )


def timings(cart):
    blank = [("-", 0)] * 4
    plain = [strike(cart, m, blank) for m in range(1, 16)]
    effects = []
    for i in range(4):
        for cmd in [
            ("K", 9),
            ("O", 3),
            ("C", 0x35),
            ("V", 0x42),
            ("P", 3),
            ("S", 0x80),
            ("E", 3 if i == 2 else 0x92),
            ("W", 2),
            ("F", 6),
            ("M", 0x77),
            ("G", 0),
            ("T", 125),
        ]:
            cmds = blank.copy()
            cmds[i] = cmd
            effects.append(strike(cart, 15, cmds))
    combos = []
    for i in range(4):
        cmds = [("K", 9), ("C", 0x35), ("W", 2), ("E", 0x72)]
        cmds = cmds[i:] + cmds[:i]
        for mask in (3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15):
            combos.append(strike(cart, mask, cmds))
    return plain, effects, combos


def repeated(cart, ch, code, duty, groove):
    # A single track striking the same note on every row. No FX.
    d = cart.reset([ch])
    i = ch * 16
    d[i : i + 16] = [code] * 16
    d[0x7000 + i : 0x7010 + i] = [ch] * 16
    d[0x3081 + i] = 240
    d[0x3087 + i] = (duty << 6) | 3
    d[0x1090:0x1092] = [groove, 0]
    a, bus = cart.play(43)
    r = rows(bus, [0x14, 0x19][ch])
    tr = r[r[:, 2] >= 128, 0].astype(int)
    start = tr[0]
    NB.repeated(ch, code, duty, groove, 1 if cart.model == "dmg" else 2)
    size = 26000
    x = a[start : start + size, 0].astype(float)
    y = synth(size)[:, 0].astype(float) / 256
    m = metrics(x, y)
    corr = np.fft.irfft(np.fft.rfft(x, 65536) * np.fft.rfft(y, 65536).conj()) / (
        np.linalg.norm(x) * np.linalg.norm(y)
    )
    return dict(
        ch=ch,
        note=code,
        duty=duty,
        groove=groove,
        triggers=int(np.sum(tr - start < size)),
        cosine=m["spectral_cosine"],
        db=m["level_difference_db"],
        correlation=round(float(max(corr[:45])), 6),
        lag=int(corr[:45].argmax()),
    )


def analyse(cart):
    plain, effects, combos = timings(cart)
    result = dict(
        model=cart.model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        tests=dict(plain=summarize(plain), single=summarize(effects), multiple=summarize(combos)),
    )
    for k, group in result["tests"].items():
        print(
            k,
            group["cases"],
            group["max_error_samples"],
            group["mean_absolute_error_samples"],
            group["worst"],
            flush=True,
        )
    repeated_notes = [
        repeated(cart, ch, n, d, g)
        for ch in range(2)
        for n in (1, 7, 13, 19, 25, 30, 34, 37, 46, 55, 62, 73)
        for d in range(4)
        for g in (1, 6)
    ]
    for title, sub in [
        ("rapid", [r for r in repeated_notes if r["groove"] == 1]),
        ("normal", [r for r in repeated_notes if r["groove"] == 6]),
    ]:
        group = dict(
            cases=len(sub),
            triggers=sum(x["triggers"] for x in sub),
            mean_spectral_cosine=round(float(np.mean([x["cosine"] for x in sub])), 6),
            min_spectral_cosine=min(x["cosine"] for x in sub),
            median_correlation=round(float(np.median([x["correlation"] for x in sub])), 6),
            worst_level_db=max(abs(x["db"]) for x in sub),
        )
        print(title, group, flush=True)
        group["signals"] = sub
        result["tests"][title] = group
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    report = analyse(Cartridge(opt.model))
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    tests = report["tests"]
    if tests["plain"]["max_error_samples"] > 3 or tests["rapid"]["mean_spectral_cosine"] < 0.97:
        raise SystemExit("Attack timing or pulse retrigger mismatch")
