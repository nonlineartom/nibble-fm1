# SPDX-License-Identifier: MPL-2.0
"""Sweep and hardware length from all 256 Project clock settings."""

import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path

import numpy as np
from bench import ROM, ROOT, Cartridge, backend, capture, run
from formats import NB
from save_boot_test import boot, load
from startup_test import tempo
from sweep_test import transitions

COUNT = 20200
LENGTH = 40
CH = {0: "PU1", 1: "PU2", 3: "NOI"}
NB.tempo_gate.restype = ct.c_void_p


def measure(cart, ch):
    d = cart.reset([ch])
    j = ch * 16
    d[j] = 60 if ch == 3 else 25
    d[0x3081 + j] = 0xF0
    d[0x3083 + j] = 128 - LENGTH
    if ch == 0:
        d[0x3084] = 0x1F ^ 127
    p = backend.gb_status(COUNT)
    assert p
    mask = (np.frombuffer(ct.string_at(p, COUNT), "u1") >> ch) & 1
    _, bus = capture()
    reg = 0x14 + ch * 5
    trig = bus[(bus[:, 1] == reg) & (bus[:, 2] >= 128), 0].astype(int)
    assert len(trig) and trig[0] < COUNT - 7300
    offset = trig[0]
    if ch == 0:
        clock = np.frombuffer(ct.string_at(backend.gb_pu1_period(), COUNT * 2), "<u2")
        assert np.array_equal(mask, clock != 0)
    else:
        clock = mask
    return transitions(clock[offset : offset + 7300])


def actual(model, ch, bpm, nb=NB):
    p = nb.tempo_gate(ch, bpm, 1 if model == "dmg" else 2, 7300, LENGTH)
    assert p
    return transitions(np.frombuffer(ct.string_at(p, 14600), "<u2"))


def readback(model):
    cart = Cartridge(model)
    rows = []
    for bpm in range(40, 296):
        tempo(cart, bpm)
        for ch in CH:
            ref = measure(cart, ch)
            rows.append((bpm, ch, ref))
        if bpm % 32 == 0:
            print(model, "project", bpm, flush=True)
    return rows


def compare(model, rows, nb=NB):
    groups = {}
    for ch, name in CH.items():
        gates = []
        times = []
        values = []
        checks = 0
        for bpm, c, x in rows:
            if c != ch:
                continue
            y = actual(model, ch, bpm, nb)
            assert len(x) >= 2 and x[-1][1] == 0
            assert [a[1] for a in x] == [a[1] for a in y], (bpm, ch, x, y)
            ticks = [b[0] - a[0] for a, b in zip(x[1:-1], y[1:-1])]
            delta = y[-1][0] - x[-1][0]
            checks += len(ticks)
            gates.append(abs(delta))
            times.extend(map(abs, ticks))
            values.append(
                [
                    bpm,
                    x[-1][0],
                    delta,
                    x[1][0] if ticks else None,
                    ticks[0] if ticks else None,
                    len(ticks),
                    max(map(abs, ticks), default=0),
                ]
            )
        groups[name] = dict(
            tempos=len(gates),
            gate_mean_samples=round(float(np.mean(gates)), 5),
            gate_worst_samples=max(gates),
            timer_changes=checks,
            timer_mean_samples=round(float(np.mean(times)), 5) if times else None,
            timer_worst_samples=max(times, default=0),
            results=values,
        )
        assert len(gates) == 256 and max(gates) <= 2 and max(times, default=0) <= 2
        print(
            model,
            name,
            len(gates),
            "gates, worst",
            max(gates),
            "samples,",
            checks,
            "timer changes, worst",
            max(times, default=0),
            flush=True,
        )
    return groups


def expanded_fixture(original):
    # Split the first compressed block after its opening note. Moving the
    # rest to a free block leaves every byte of the saved project unchanged.
    altered = bytearray(original)
    assert altered[0x8200] == 25
    block = altered[0x8141:0x8200].index(255)
    assert block == 10 and altered[0x8141 : 0x8141 + block] == bytes(block)
    pos = 0x8200 + 512 * block
    altered[pos : pos + 511] = altered[0x8201:0x8400]
    altered[0x8201:0x8400] = bytes([0xE0, block + 1]) + bytes(509)
    altered[0x8141 + block] = 0
    return altered


def divider_gap(model, image):
    boot(model, image)
    backend.gb_zero()
    run("t", 5)
    run("", 25)
    gap = backend.gb_pulse_div()
    assert 0 < gap <= 16384
    return gap


def startup(model):
    # Independent of the UI pass. Start the exported working song from
    # reset each time. Set only the Project tempo byte before power-on.
    original = bytearray((ROOT / "build/pulsesweep/Pulse-Sweep.sav").read_bytes())
    control = expanded_fixture(original)
    verify = {}
    for n, image in ((10, original), (11, control)):
        ram = boot(model, image)
        # Force LOAD to replace an altered note. The working song is
        # identical in the two images even before reading back slot 00.
        ram[0] = 24
        verify[str(n)] = load(ram, 0, image[:32768])
        assert ram[0] == 25
    groups = {}
    for bpm in range(40, 296):
        original[0x3FB4] = bpm & 255
        gap = divider_gap(model, original)
        own = NB.tempo_sweep_start(bpm, 1 if model == "dmg" else 2)
        assert abs(own - gap) <= 4, (model, bpm, own, gap)
        key = str(((1834828 + (bpm + 1) // 2) // bpm) >> 11)
        if key not in groups:
            control[0x3FB4] = bpm & 255
            # Compare at the first BPM in every group. A different number
            # of directory blocks can shift the APU before song playback.
            assert original[:32768] == control[:32768]
            secondary = divider_gap(model, control)
            assert abs(secondary - gap) * 44100 < 2097152, (bpm, gap, secondary)
            groups[key] = dict(
                firmware_2mhz=own,
                observed_2mhz={},
                tempos=[],
                control_bpm=bpm,
                control_2mhz=secondary,
                difference_2mhz=secondary - gap,
            )
        group = groups[key]
        assert group["firmware_2mhz"] == own
        s = group["observed_2mhz"]
        s[str(gap)] = s.get(str(gap), 0) + 1
        group["tempos"].append(bpm)
        if bpm % 64 == 0:
            print(model, "power-on", bpm, flush=True)
    assert len(groups) == 20
    return groups, verify


def main(model):
    rows = readback(model)
    tests = compare(model, rows)
    digest = hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
    phases, loads = startup(model)
    return dict(
        model=model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        length=LENGTH,
        rate_hz=44100,
        reference_transitions_sha256=digest,
        startup=phases,
        directory_loads=loads,
        columns=[
            "bpm",
            "gate_sample",
            "gate_error",
            "first_pitch_change",
            "first_pitch_error",
            "changes",
            "max_absolute_pitch_error",
        ],
        tests=tests,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(main(args.model), indent=2) + "\n")
