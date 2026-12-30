# SPDX-License-Identifier: MPL-2.0
"""Observe real wave RAM writes and compare the frame actually sent to Nibble's DAC."""

import argparse
import ctypes as ct
import json
import hashlib
from pathlib import Path

import numpy as np

from bench import Cartridge, ROM
from startup_test import tempo
from wave_output import SETTLE, at_bus_times, report, sound, static
from formats import NB, rows

NB.wave_transfers.restype = ct.c_void_p
NB.wave_listen.restype = ct.c_void_p
WINDOW = 57330  # 1.3 seconds. Add a guard for writes on either side of the end.
GUARD = 1800


def morph_bank():
    # A hand-built triangle to square morph. The first sample of frame k
    # equals k, so the frame ID is observable at FF30 without extra markers.
    frames = bytearray()
    for k in range(16):
        wave = [(min(i, 31 - i) * (15 - k) + (15 if i < 16 else 0) * k + 7) // 15 for i in range(32)]
        frames.extend(16 * a + b for a, b in zip(wave[::2], wave[1::2]))
    return bytes(frames)


def sequence(samples, frames):
    # Keep the number of skipped frames, even when the bank loops from F to 0.
    assert frames[0] == 0
    index = np.cumsum(np.diff(frames.astype(int)) % 16)
    return dict(zip(index.tolist(), samples[1:].astype(int).tolist()))


def transfer(cart, model, note, rate, bpm=128, timing=False, bank=None):
    if bank is None:
        bank = morph_bank()
    d = cart.reset([2])
    d[32] = note
    d[0x30A9] = 2
    d[0x30AB] = (rate - 4) & 255
    d[0x30AA] = 0xD0
    d[0x6000:0x6100] = bank
    audio, bus = cart.play(86)
    regs = rows(bus, 0x30).astype(int)
    start = regs[0, 0]
    transfers = sequence(regs[:, 0] - start, regs[:, 2] >> 4)
    total = WINDOW + GUARD
    ptr = NB.wave_transfers(note, rate, 1 if model == "dmg" else 2, total, bank, bpm)
    data = np.frombuffer(ct.string_at(ptr, total), np.uint8)
    change = np.r_[0, np.flatnonzero(np.diff(data)) + 1]
    rendered = sequence(change, data[change])
    # RAM writes start before the DAC trigger. Only audio comparisons
    # use the trigger as their origin. Keep FF30 as the timing marker.
    strikes = rows(bus, 0x1E)
    trigger = strikes[strikes[:, 2] >= 128, 0].astype(int)
    x = audio[trigger[0] : trigger[0] + WINDOW, 0].astype(float)
    y = (
        np.frombuffer(ct.string_at(NB.wave_listen(), WINDOW * 8), "<i4").reshape(-1, 2)[:, 0].astype(float)
        / 256
    )
    assert len(x) == len(y)
    if timing:
        # The last video frame can end during the 16-byte transfer.
        # Require every in-window marker to have its own later trigger.
        n = len(trigger)
        if len(regs) != n:
            assert len(regs) == n + 1 and regs[-1, 0] - start >= total
        delay = trigger - regs[:n, 0]
        minimum = 3 if model == "dmg" else 1
        assert np.all((delay >= minimum) & (delay <= minimum + 1)), (model, note, rate, bpm, delay)
        z = at_bus_times(model, note, bank, trigger, regs[:n, 2] >> 4, len(x))
        return transfers, rendered, x, y, z
    return transfers, rendered, x, y


def compare_transfers(cart, model, rate, bpm=128):
    direct = []
    aligned = []
    offsets = []
    missed = extras = 0
    examples = []
    for k in range(1, 98):
        reference, actual, x, y, z = transfer(cart, model, k, rate, bpm, True)
        direct.append(sound(k, x, y))
        aligned.append(sound(k, x, z))
        for i, t in reference.items():
            if t >= WINDOW:
                continue
            if i in actual:
                offsets.append(actual[i] - t)
            else:
                missed += 1
        extras += sum(t < WINDOW and i not in reference for i, t in actual.items())
        if k in (1, 13, 34, 49, 97):
            examples.append(
                dict(note=k, lsdj=list(reference.items())[:16], firmware=list(actual.items())[:16])
            )
    delta = np.abs(offsets)
    return dict(
        pitches=97,
        tempo=bpm,
        speed=rate,
        firmware=report(direct),
        bus_clock=report(aligned),
        reference_transfers=len(offsets) + missed,
        paired=len(offsets),
        only_in_lsdj=missed,
        only_in_nibble=extras,
        mean_abs_samples=round(float(delta.mean()), 3),
        median_abs_samples=float(np.median(delta)),
        p95_abs_samples=round(float(np.percentile(delta, 95)), 2),
        worst_abs_samples=int(delta.max()),
        examples=examples if bpm == 128 else [],
    )


def envelope(cart):
    mismatches = []
    total = 0
    # Every high nibble, with the four initial NR32 volume settings and
    # several durations. The envelope clock repeats across the end of the table.
    for level in range(4):
        for duration in (1, 2, 3, 7):
            for direction in (1, -1):
                values = [duration + 16 * (i if direction == 1 else 15 - i) for i in range(16)]
                data = cart.reset([2])
                data[32] = 34
                data[0x30A6] = 32
                data[0x30A1] = (data[0x30A1] & 159) | (((4 - level) & 3) << 5)
                data[0x1690:0x16A0] = values
                _, bus = cart.play(56)
                log = rows(bus, 0x1C).astype(int)
                pos = log[:, 0] - log[0, 0]
                NB.wavetable_setup(level, bytes(values))
                for tick in range(40):
                    value = int(log[pos < (tick + 0.5) * 44100 * 60 / (24 * 128), 2][-1])
                    target = [0, 3, 2, 1][(value >> 5) & 3]
                    current = NB.wavetable_level()
                    if target != current:
                        mismatches.append([level, duration, direction, tick, target, current])
                    total += 1
    return dict(ticks=total, failed_ticks=len(mismatches), examples=mismatches[:6])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    parser.add_argument("--out", required=True, type=Path)
    opt = parser.parse_args()
    cart = Cartridge(opt.model)
    tests = {}
    for speed in (1, 4):
        group = compare_transfers(cart, opt.model, speed)
        print(
            speed,
            {k: v for k, v in group.items() if k not in ("examples", "firmware", "bus_clock")},
            flush=True,
        )
        tests[f"LOOP speed {speed}"] = group
    tests["NR32"] = envelope(cart)
    print(tests["NR32"], flush=True)
    tests["single_wave"] = static(Cartridge(opt.model), opt.model)
    print("held", tests["single_wave"]["all"], flush=True)
    # Start a fresh checkpoint and change the running timer using the
    # real Project controls. Editing the saved byte alone is insufficient.
    cart = Cartridge(opt.model)
    for bpm, rate in [(96, 1), (96, 3), (125, 1), (125, 4), (152, 1), (152, 2), (164, 1), (164, 6)]:
        tempo(cart, bpm)
        group = compare_transfers(cart, opt.model, rate, bpm)
        tests[f"{bpm} speed {rate}"] = group
        print(
            bpm,
            rate,
            group["paired"],
            group["p95_abs_samples"],
            group["firmware"]["all"],
            group["bus_clock"]["all"],
            flush=True,
        )
    opt.out.write_text(
        json.dumps(
            dict(
                model=opt.model,
                reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
                sample_rate=44100,
                window=WINDOW,
                settling_samples=SETTLE,
                tests=tests,
            ),
            indent=2,
        )
        + "\n"
    )
    assert not tests["NR32"]["failed_ticks"]
    assert tests["single_wave"]["all"]["mean_raw"] > 0.95
    for group in tests.values():
        if "paired" not in group:
            continue
        assert group["firmware"]["all"]["mean_spectrum"] > 0.98
        assert group["bus_clock"]["all"]["mean_raw"] > 0.995
        assert group["bus_clock"]["all"]["worst_raw"] > 0.98
        assert group["paired"] > group["reference_transfers"] * 0.99
        assert group["mean_abs_samples"] < 24 and group["p95_abs_samples"] < 50
