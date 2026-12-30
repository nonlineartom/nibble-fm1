# SPDX-License-Identifier: MPL-2.0
"""Render the panel's four sweep edits in the cartridge, on C and in WebAssembly."""

import argparse
import ctypes as ct
import json
from hashlib import sha256
from pathlib import Path
from zlib import crc32

import numpy as np
from bench import ROM, ROOT, Cartridge, backend, capture, run
from formats import NB
from motion import metrics
from save_boot_test import boot
from sweep_test import transitions

WORK = ROOT / "build/pulsesweep"
FRAMES = 82000


def prepare(data, model):
    p = bytearray(data)
    p[48] = 1 if model == "dmg" else 2
    p[4:8] = crc32(p[8:]).to_bytes(4, "little")
    assert NB.play_export(bytes(p), len(p))


def roll(model, data):
    prepare(data, model)
    NB.pulse_timers.restype = ct.c_void_p
    periods = np.zeros(FRAMES, "<u2")
    ptr = NB.pulse_timers(FRAMES, ct.c_void_p(periods.ctypes.data))
    assert ptr
    raw = np.frombuffer(ct.string_at(ptr, 8 * FRAMES), "<i4").astype(np.int64).reshape(-1, 2)
    audio = (raw + 128) >> 8
    return audio, periods


def corr(x, y):
    return round(float(np.corrcoef(x, y)[0, 1]), 7)


def observe(model, save):
    # Collect the PCM without register reads and use a separate boot for
    # status, then verify identical trigger times and register values.
    ram = boot(model, save)
    assert bytes(ram[:32768]) == save[:32768]
    backend.gb_zero()
    run("t", 5)
    run("", 145)
    audio, b = capture()
    starts = b[(b[:, 1] == 20) & (b[:, 2] >= 128), 0].astype(int)
    assert len(starts) >= 7
    writes = b[b[:, 1] == 16, 2][:5].astype(int) & 127
    assert writes.tolist() == [0x3C, 0x27, 0x2F, 0x27, 0]
    # Two consecutive NR14 triggers. The Color gap is 7.486 samples.
    # Depending on the sample phase at boot this spans seven or eight
    # sample boundaries. Resolve the divider wrap with the PCM time stamp
    # and check the exact interval at 2,097,152 Hz, as in spacing_test.
    ticks = np.zeros(4096, dtype=np.uint8)
    assert backend.gb_nr4_times(0, ct.c_void_p(ticks.ctypes.data), ticks.size) == len(starts)
    gap = int(starts[1] - starts[0])
    approx = round(gap * 2097152 / 44100)
    elapsed = approx + (int(ticks[1]) - int(ticks[0]) - approx + 128) % 256 - 128
    assert elapsed == (712 if model == "dmg" else 356)
    assert abs(gap * 2097152 - elapsed * 44100) < 2097152
    contact = dict(apu_hz=2097152, ticks=elapsed, sample_boundaries=gap)
    assert np.max(abs(starts[[2, 3, 4]] - starts[0] - np.arange(1, 4) * 20674)) < 12
    assert np.array_equal(audio[:, 0], audio[:, 1])
    left = starts[0]
    x = audio[left : left + FRAMES, 0].copy()
    boot(model, save)
    count = 90000
    assert backend.gb_status(count)
    _, bus = capture()
    onset = bus[(bus[:, 1] == 20) & (bus[:, 2] >= 128), 0].astype(int)
    assert np.array_equal(onset[:5], starts[:5])
    assert np.array_equal(bus[bus[:, 1] == 16, 2][:5] & 127, writes)
    clocks = np.frombuffer(ct.string_at(backend.gb_pu1_period(), 2 * count), "<u2")[left : left + FRAMES]
    return x, clocks, (starts[:5] - left), writes, contact


def measure(model):
    data = (WORK / "Pulse-Sweep.nib").read_bytes()
    save = (WORK / "Pulse-Sweep.sav").read_bytes()
    assert save[:1] == bytes([25]) and save[0x3084] == 0x43
    x, real, starts, writes, contact = observe(model, save)
    raw, ours = roll(model, data)
    y = raw[:, 0].astype("<i2")
    wasm = np.fromfile(WORK / (model + ".pcm"), "<i2").reshape(-1, 6)
    assert len(wasm) == 88200 and np.array_equal(wasm[:FRAMES, :2], raw)
    pair = np.column_stack((x, y)).astype("<i2")
    (WORK / ("compare-" + model + ".pcm")).write_bytes(pair.tobytes())
    a = transitions(real)
    b = transitions(ours)
    # Retain all readouts for the listener, including split register writes
    # around S. Check each stable plateau after the contact interval.
    rows = []
    time_errors = []
    for i, t in enumerate(starts[1:]):
        end = starts[i + 2] if i < 3 else FRAMES
        lo, hi = int(t) + 24, int(end) - 24
        assert real[lo] == ours[lo] == 501
        first = [e for e in a if lo <= e[0] < hi]
        second = [e for e in b if lo <= e[0] < hi]
        assert [e[1] for e in first] == [e[1] for e in second], (i, first, second)
        errors = [abs(u[0] - v[0]) for u, v in zip(first, second)]
        assert max(errors, default=0) <= 2
        time_errors.extend(errors)
        rows.append(
            dict(
                row=4 * i,
                command=int(save[0x4FF0 + 4 * i]),
                start=int(t),
                nr10=int(writes[i + 1]),
                steps=len(first),
                waveform=corr(x[lo:hi], y[lo:hi]),
            )
        )
    stats = metrics(x.astype(float), y.astype(float))
    stats["waveform_correlation"] = corr(x, y)
    print(
        model,
        "direct unshifted",
        stats["waveform_correlation"],
        "plateau changes",
        len(time_errors),
        "worst",
        max(time_errors),
        flush=True,
    )
    assert stats["waveform_correlation"] > 0.97 and stats["spectral_cosine"] > 0.99
    return dict(
        model=model,
        profile="DMG-B" if model == "dmg" else "CGB-E",
        reference_sha256=sha256(ROM.read_bytes()).hexdigest(),
        project_sha256=sha256(data).hexdigest(),
        save_sha256=sha256(save).hexdigest(),
        pair_sha256=sha256(pair.tobytes()).hexdigest(),
        frames=FRAMES,
        clip=[0, FRAMES],
        wasm_samples_verified=FRAMES * 2,
        stats=stats,
        trace=dict(
            initial_gap=contact,
            rows=rows,
            reference=a,
            firmware=b,
            matching_steps=len(time_errors),
            max_error_samples=max(time_errors),
        ),
    )


def family(model):
    # Independently restart the tracker at the selected tempo for each
    # pitch and direction. The whole signal is scored without realignment.
    cart = Cartridge(model)
    save = (WORK / "Pulse-Sweep.sav").read_bytes()
    data = bytearray((WORK / "Pulse-Sweep.nib").read_bytes())
    results = []
    for code in [1, 4, 9, 12, 13, 14, 16, 20, 23, 25, 27, 29, 34, 37, 44, 48, 54, 60]:
        for arg in [0x15, 0x05, 0x14, 0x65, 0x1D, 0x1C]:
            d = cart.reset()
            d[:32768] = save[:32768]
            d[0] = code
            d[0x4FF0] = arg
            last = ((0x3C - (arg & 240)) & 112) | ((0x3C - arg) & 15)
            d[0x4FFC] = last
            audio, bus = cart.play(126)
            start = bus[(bus[:, 1] == 20) & (bus[:, 2] >= 128), 0].astype(int)
            assert len(start) >= 5 and np.max(abs(start[2:5] - start[0] - np.arange(1, 4) * 20674)) < 12
            x = audio[start[0] : start[0] + FRAMES, 0].astype(float)
            data[5216] = code
            data[5219] = arg
            data[5267] = last
            prepare(data, model)
            NB.render.restype = ct.c_void_p
            y = (
                np.frombuffer(ct.string_at(NB.render(FRAMES), 8 * FRAMES), "<i4")
                .reshape(-1, 2)[:, 0]
                .astype(float)
                / 256
            )
            assert len(x) == len(y) == FRAMES
            result = metrics(x, y)
            results.append([code, arg, corr(x, y), result["spectral_cosine"], result["level_difference_db"]])
    data = np.array(results)
    out = dict(
        cases=len(data),
        mean_raw=round(float(data[:, 2].mean()), 6),
        median_raw=round(float(np.median(data[:, 2])), 6),
        minimum_raw=round(float(data[:, 2].min()), 6),
        mean_spectrum=round(float(data[:, 3].mean()), 6),
        worst_db=round(float(np.max(abs(data[:, 4]))), 4),
    )
    print(model, out, flush=True)
    return dict(**out, columns=["note", "first_command", "raw", "spectrum", "level_db"], results=results)


def example(encode):
    versions = []
    for m in ("dmg", "cgb"):
        r = json.loads((ROOT / "docs" / ("pulsesweep-" + m + ".json")).read_text())
        data = (WORK / ("compare-" + m + ".pcm")).read_bytes()
        assert sha256(data).hexdigest() == r["pair_sha256"]
        x, y = np.frombuffer(data, "<i2").astype(float).reshape(-1, 2).T
        versions.append(
            dict(
                name="Pulse Sweep",
                lane="PU1",
                tag="C4 · S15",
                mode="sweep",
                profile=r["profile"],
                rate=44100,
                channels=1,
                desc="One C, four sweep settings. Jump to a row to hear the pitch climb, fall, climb again or hold steady. The instrument starts at 43, which gives NR10 a value of 3C.",
                data=[encode(x), encode(y)],
                metric="Waveform",
                score=corr(x, y),
                db=r["stats"]["level_difference_db"],
                lag=0,
                trace=r["trace"],
            )
        )
    versions[0]["alternates"] = [versions[1]]
    return versions[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = measure(args.model)
    report["variations"] = family(args.model)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
