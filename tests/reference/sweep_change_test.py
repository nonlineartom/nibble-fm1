# SPDX-License-Identifier: MPL-2.0
"""Exercise every S argument on every PU1 sweep, plus cumulative edits in a held phrase."""

import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path

import numpy as np
from bench import Cartridge, backend, capture
from formats import FX, NB

HELD = [0, 1, 0x3E, 0xEF, 3, 0x80, 0x92, 0xFC, 7, 0xE1, 0xB4, 0xA5, 0x6F, 0x40, 0x1B, 8]
backend.gb_status.restype = backend.gb_pu1_period.restype = ct.c_void_p


def cartridge(c, initial, note, args, repeat):
    d = c.reset()
    d[0x3081] = 0xF0
    d[0x3084] = initial ^ 127
    d[0x1090:0x1092] = [1, 0]
    k = 16 if repeat else 1
    d[:k] = [note] * k
    d[0x7000 : 0x7000 + k] = [0] * k
    d[0x4000:0x4010] = [FX.index("S")] * 16
    d[0x4FF0:0x5000] = args
    count = 15700
    assert backend.gb_status(count)
    _, bus = capture()
    values = bus[bus[:, 1] == 0x10, 2][: 16 + k].astype(int) & 127
    starts = bus[(bus[:, 1] == 0x14) & (bus[:, 2] >= 128), 0][: 16 + k].astype(int)
    assert len(values) == len(starts) == 16 + k, (initial, args, values, starts)
    timer = np.frombuffer(ct.string_at(backend.gb_pu1_period(), 2 * count), "<u2")
    idx = np.arange(16) * (2 if repeat else 1) + 1
    first = idx - 1 if repeat else np.where(idx == 1, 0, idx)
    return np.column_stack(
        (
            starts[first] - starts[0],
            values[first],
            timer[starts[first] + 2],
            starts[idx] - starts[0],
            values[idx],
            timer[starts[idx] + 20],
        )
    ).astype("<i4")


def firmware(model, initial, note, args, repeat):
    a = np.zeros((16, 6), "<i4")
    assert NB.sweep_rows(
        1 if model == "dmg" else 2, initial, note, repeat, bytes(args), ct.c_void_p(a.ctypes.data)
    )
    return a


def compare(c, repeat):
    mismatches = []
    examples = []
    target = hashlib.sha256()
    actual = hashlib.sha256()
    timing = []
    spacing = []
    failed_rows = 0
    for initial in range(128):
        for page in range(16) if repeat else (0,):
            args = list(range(page * 16, page * 16 + 16)) if repeat else HELD
            note = 34 if repeat else 25
            x = cartridge(c, initial, note, args, repeat)
            y = firmware(c.model, initial, note, args, repeat)
            target.update(x.tobytes())
            actual.update(y.tobytes())
            delta = np.abs(x[:, 3] - y[:, 3])
            timing.extend(delta.tolist())
            both = slice(None) if repeat else slice(1)
            spacing.extend((x[both, 3] - x[both, 0]).tolist())
            wrong = (x[:, [1, 2, 4, 5]] != y[:, [1, 2, 4, 5]]).any(axis=1)
            failed_rows += int(wrong.sum())
            for j in np.flatnonzero(wrong):
                if len(mismatches) < 6:
                    mismatches.append(
                        dict(
                            initial=initial,
                            command=args[j],
                            row=int(j),
                            reference=x[j].tolist(),
                            firmware=y[j].tolist(),
                        )
                    )
            if initial in (0, 1, 0x3C, 0x7F) and page == (2 if repeat else 0):
                j = 1 if repeat else 3
                examples.append(
                    dict(
                        initial=initial,
                        command=args[j],
                        row=j,
                        reference=x[j].tolist(),
                        firmware=y[j].tolist(),
                    )
                )
    return dict(
        commands=len(timing),
        nr10_writes=len(timing) + len(spacing),
        second_trigger_offsets=sorted(set(spacing)),
        max_time_error=max(timing),
        mean_time_error=float(np.mean(timing)),
        wrong_register_or_gate=failed_rows,
        mismatches=mismatches,
        reference_sha256=target.hexdigest(),
        firmware_sha256=actual.hexdigest(),
        examples=examples,
    )


def bursts(cart):
    """Verify all ten write times on both models. Compare the same attacks with the separate DMG trace."""
    fixture = json.loads((Path(__file__).resolve().parents[1] / "gates/dmg-sweep.json").read_text())
    examples = []
    expected = np.array(fixture["circuit"]["times"], dtype=int) // (1 if cart.model == "dmg" else 2)
    for record in fixture["traces"]:
        d = cart.reset()
        d[0] = record["note"]
        d[0x3081] = 0xF0
        d[0x3084] = record["initial"] ^ 127
        d[0x4000] = FX.index("S")
        d[0x4FF0] = record["command"]
        count = 3000
        assert backend.gb_status(count)
        _, bus = capture()
        x = bus[(bus[:, 1] >= 0x10) & (bus[:, 1] <= 0x14)][:10].astype(int)
        low = np.zeros(10, "B")
        assert backend.gb_pu1_clocks(ct.c_void_p(low.ctypes.data)) == 10
        assert x[:, 1].tolist() == list(range(0x10, 0x15)) * 2
        for i, nr in enumerate((record["initial"], record["final"])):
            values = x[5 * i : 5 * i + 5, 2].copy()
            values[0] &= 127
            freq = 2048 - record["divisor"]
            assert values.tolist() == [nr, 0, 0xF8, freq & 255, (freq >> 8) | 128]
        # Unwrap the low bits of the 2 MHz divider using the audio sample
        # counter, not the expected register times.
        phase = low.astype(int) * 2
        fine = (phase - phase[4]) % 512
        rough = (x[:, 0] - x[4, 0]) * 4194304 / 44100
        ticks = fine + np.rint((rough - fine) / 512).astype(int) * 512
        assert np.array_equal(ticks, expected), (record["note"], record["command"], ticks, expected)
        start = x[4, 0]
        real = np.frombuffer(ct.string_at(backend.gb_pu1_period(), 2 * count), "<u2")[start : start + 24]
        NB.sweep_probe.restype = ct.c_void_p
        src = NB.sweep_probe(
            record["note"], record["initial"], 1 if cart.model == "dmg" else 2, 24, record["command"]
        )
        own = np.frombuffer(ct.string_at(src, 48), "<u2")
        # The 7.49-sample Color gap can place NR10 and NR13 in different
        # frames depending on renderer phase. Report every discrepancy.
        diffs = np.flatnonzero(real != own).tolist()
        if cart.model == "dmg":
            for i, value in enumerate(real):
                pos = (2 * i + 1) * 4194304 // 88200
                _, _, freq, gate, _ = next(r for r in reversed(record["clocks"]) if r[0] <= pos)
                assert value == (2048 - freq if gate else 0), (i, record, value)
            assert not diffs, (record, real, own)
        else:
            assert all(6 <= i <= 8 for i in diffs), (record, real, own)
        examples.append(
            dict(
                note=record["note"],
                initial=record["initial"],
                command=record["command"],
                final=record["final"],
                period_or_off=real.tolist(),
                firmware_deltas=[[i, int(own[i])] for i in diffs],
            )
        )
    print(
        "PU1 clock edges:",
        len(examples) * 10,
        "matched,",
        sum(len(r["firmware_deltas"]) for r in examples),
        "sample differences in attacks",
        flush=True,
    )
    return dict(write_times=expected.tolist(), matched_writes=len(examples) * 10, examples=examples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cart = Cartridge(args.model)
    attacks = bursts(cart)
    tests = {}
    for group in ("attached", "held"):
        r = tests[group] = compare(cart, group == "attached")
        print(
            group,
            r["commands"],
            "commands,",
            r["wrong_register_or_gate"],
            "mismatches, worst onset delta",
            r["max_time_error"],
            flush=True,
        )
    data = dict(
        model=args.model,
        rate_hz=44100,
        bpm=128,
        held=HELD,
        bursts=attacks,
        columns=[
            "first_sample",
            "first_nr10",
            "first_period",
            "final_sample",
            "final_nr10",
            "settled_period",
        ],
        tests=tests,
    )
    args.out.write_text(json.dumps(data, indent=2) + "\n")
    if any(r["wrong_register_or_gate"] for r in tests.values()):
        raise SystemExit("Sweep row mismatch")


if __name__ == "__main__":
    main()
