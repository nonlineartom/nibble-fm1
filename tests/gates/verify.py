# SPDX-License-Identifier: MPL-2.0
"""Compare the real Nibble code's DAC transitions with circuit observations."""

import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import reload
import sweep
from circuit import CASES, HERE, RATE, ROOT, measurement, signature

OUT = ROOT / "build/gates"
DENSITY = 32 * 44100
COUNTS = [48, 32, 48, 360, 16384, 1024, 16384, 480, 256]
SOURCE = HERE / "dmg.json"
SWEEP = HERE / "dmg-sweep.json"
RELOAD = HERE / "dmg-reload.json"


def unpack(source):
    clock = 0
    data = base64.b64decode(source, validate=True)
    for delta, level in struct.iter_unpack("<HB", data):
        clock += delta
        yield clock, level


def encode(rows):
    data = bytearray()
    old = 0
    for t, level in rows:
        data.extend(struct.pack("<HB", t - old, level))
        old = t
    return base64.b64encode(data).decode("ascii")


def gates(case, data):
    name, _, ch, period, times = CASES[case]
    count = COUNTS[case]
    steps = list(unpack(data["u16_delta_u8_level"]))
    assert len(steps) == count + 1 and steps[0][0] == 0 and steps[-1][0] == period * times
    # Reconstruct the code presented on every duty step, wave point or
    # shift-register clock. Confirm the repeating period including wrap.
    divisions = (8, 8, 8, 32, 32767, 127, 32767, 32, 32)[case]
    assert period % divisions == 0
    step = period // divisions
    values = bytearray()
    for (start, v), (end, w) in zip(steps, steps[1:]):
        assert end > start and 0 <= v <= 15 and w != v and (end - start) % step == 0
        values.extend([v] * ((end - start) // step))
    assert values == values[:divisions] * times and steps[-1][1] == values[0]
    if ch <= 2:
        width = [4, 1, 2][case]
        assert list(values[:8]) == [15] * width + [0] * (8 - width)
    if ch == 3:
        original = [min(i, 31 - i) if case != 8 else i // 2 for i in range(32)]
        first = original.index(1)
        assert list(values[:32]) == original[first:] + original[:first]
    if ch == 4:
        assert sorted(set(values)) == [0, 15]
        # The DAC receives the inverse of the shift register's output bit.
        assert values[:divisions].count(15) == (divisions - 1) // 2
    return steps, dict(
        name=name,
        channel=ch,
        steps=divisions,
        clocks_per_step=step,
        repetitions=times,
        period_clocks=period,
        observed_clocks=period * times,
        first_clock=data["first_clock"],
        period_sha256=sha256(values[:divisions]).hexdigest(),
    )


def compile_engine(path):
    subprocess.run(
        [
            "cc",
            "-O2",
            "-std=c99",
            "-Wall",
            "-Wextra",
            "-DNB_TRACE_DAC",
            "-Ifm1",
            "-ffp-contract=off",
            "tests/gates/dac.c",
            "fm1/tone.c",
            "fm1/engine.c",
            "fm1/project.c",
            "-lm",
            "-o",
            str(path),
        ],
        cwd=ROOT,
        check=True,
    )


def replay(binary, index, dest):
    # Every case covers the complete target period and the closing edge.
    capture = 29800 if index == 4 else 47000 if index == 7 else 3200
    rows = subprocess.check_output([binary, str(index), str(capture), dest], text=True)
    data = dest.read_bytes()
    assert len(data) == (88200 if index == 7 else 53161) * 8
    trace = [tuple(map(int, row.split())) for row in rows.splitlines()]
    assert all(0 <= v <= 15 and 0 <= clock < capture * 32 + 1 for clock, v, _ in trace)
    return trace, data


def analyze(i, ref, pins):
    _, _, _, period, cycles = CASES[i]
    name = CASES[i][0]
    a, stats = gates(i, ref)
    frame = int(i == 8)
    # Key Waves changes the playing frame on row 08. A latch may carry
    # the previous level into the new frame. Start each waveform on its
    # first 0-to-1 transition, just as the independent pin test does.
    rows = [(t, v) for t, v, bank in pins if bank == frame]
    start = next(j for j, (_, v) in enumerate(rows) if v == a[0][1])
    origin = rows[start][0]
    if stats["channel"] == 3:
        assert start > 0 and rows[start - 1][1] == 0
    # Include the edge that closes the final period. Each timestamp is
    # rounded to 1/32 of an output sample. The narrowest edge is 8 DMG
    # clocks apart, so a 4-clock margin still excludes the next one.
    b = [(t - origin, v) for t, v in rows[start:] if (t - origin) * RATE < (period * cycles + 4) * DENSITY]
    assert len(a) == len(b), (name, len(a), len(b))
    assert [v for _, v in a] == [v for _, v in b], name
    # Fixed rational time bases, no fitted speed. Spread < 1 quantum
    # means a single phase explains all rounded timestamps in the run.
    residual = [t * RATE - u * DENSITY for (u, _), (t, _) in zip(a, b)]
    assert max(residual) - min(residual) < RATE, name
    assert max(map(abs, residual)) < RATE, name
    last = len(a) - 1
    worst = max(range(last), key=lambda n: abs(residual[n]))
    scale = 1_000_000 / (RATE * DENSITY)
    stats.update(
        first_subsample=origin,
        transitions=last,
        matching_codes=last,
        min_error_us=round(min(residual[:last]) * scale, 7),
        max_error_us=round(max(residual[:last]) * scale, 7),
        worst_us=round(abs(residual[worst]) * scale, 7),
        worst_index=worst,
        spread_subsamples=round((max(residual) - min(residual)) / RATE, 9),
        final_period_error_us=round(residual[-1] * scale, 7),
    )
    return stats, dict(
        name=name, first=ref["u16_delta_u8_level"], second=encode(b), period=period, steps=stats["steps"]
    )


def build(reference, attacks, triggers):
    assert reference["circuit"] == signature(), "Recheck simulator, stimulus and probe revisions."
    assert list(reference["traces"]) == [r[0] for r in CASES]
    view, rows = [], []
    audio = sha256()
    OUT.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        binary = Path(directory) / "pins"
        compile_engine(binary)
        sweeps = sweep.compare(binary, attacks)
        pulses = reload.compare(binary, triggers)
        for i, (name, *_) in enumerate(CASES):
            if i < 8:
                pins, pcm = replay(binary, i, Path(directory) / "mix.pcm")
                if i < 7:
                    audio.update(pcm)
                else:
                    waves = sha256(pcm).hexdigest()
            stats, raw = analyze(i, reference["traces"][name], pins)
            view.append(raw)
            rows.append(stats)
            print(f"{name:15} {stats['transitions']:6,} changes   max |Δ| {stats['worst_us']:.4f} µs")
    assert rows[4]["period_sha256"] == rows[6]["period_sha256"]
    result = dict(
        circuit=signature(),
        sweep_attacks=sweeps,
        pulse_strobes=pulses,
        firmware_steps_per_second=DENSITY,
        calibration_stems_sha256=audio.hexdigest(),
        keywaves_stems_sha256=waves,
        total=sum(r["transitions"] for r in rows),
        worst_us=max(r["worst_us"] for r in rows),
        tests=rows,
    )
    print(f"{result['total']:,} digital transitions, 9 signals, one origin per signal.")
    return result, view


def write(target, text):
    if target.is_file() and target.read_text() == text:
        return
    with tempfile.NamedTemporaryFile(mode="w", delete=False, dir=target.parent) as out:
        out.write(text)
    src = Path(out.name)
    src.chmod(0o644)
    src.replace(target)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument(
        "--simulate", action="store_true", help="Rerun the circuit and compare the entire reference."
    )
    mode.add_argument(
        "--refresh", action="store_true", help="Replace the bundled traces only after a passing run."
    )
    options = ap.parse_args()
    reference = measurement() if options.refresh else json.loads(SOURCE.read_text())
    if options.simulate and reference != measurement():
        raise SystemExit("The new circuit trace differs from the stored one.")
    attacks = sweep.capture() if options.refresh else json.loads(SWEEP.read_text())
    if options.simulate and attacks != sweep.capture():
        raise SystemExit("The new PU1 sweep trace differs from the stored one.")
    triggers = reload.capture() if options.refresh else json.loads(RELOAD.read_text())
    if options.simulate and triggers != reload.capture():
        raise SystemExit("The new pulse retrigger traces differ from the stored ones.")
    result, data = build(reference, attacks, triggers)
    if options.refresh:
        write(RELOAD, json.dumps(triggers, indent=2) + "\n")
        write(SWEEP, json.dumps(attacks, indent=2) + "\n")
        write(SOURCE, json.dumps(reference, indent=2) + "\n")
    write(ROOT / "docs/gates.json", json.dumps(result, indent=2) + "\n")
    write(OUT / "view.json", json.dumps(data, separators=(",", ":")))


if __name__ == "__main__":
    if sys.byteorder != "little" or not __debug__:
        raise SystemExit("Use a little-endian build host with Python assertions enabled.")
    main()
