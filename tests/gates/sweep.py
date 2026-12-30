# SPDX-License-Identifier: MPL-2.0
"""Replay the two sets of PU1 writes made by a note with S, on the DMG-B circuit."""

import hashlib
import subprocess
import tempfile
from pathlib import Path

from circuit import HERE, RATE, UPSTREAM, compile_model, run

# note, divisor, instrument NR10, command argument, final NR10.
# Final NR10 and clock spacings checked separately against the running cartridge.
CASES = [
    (13, 1002, 0, 0, 0),
    (13, 1002, 0, 0x10, 0x70),
    (13, 1002, 0, 0x11, 0x7F),
    (13, 1002, 0, 0x18, 0x78),
    (13, 1002, 0, 0x1F, 0x71),
    (25, 501, 0, 0x1F, 0x71),
    (25, 501, 0x01, 0x01, 0),
    (25, 501, 0x19, 0x19, 0),
    (25, 501, 0x19, 0x10, 9),
    (25, 501, 0x3C, 0x21, 0x1B),
]
# Times relative to the first NR14. One unit is one crystal cycle.
TIMES = [-200, -140, -96, -68, 0, 1224, 1284, 1328, 1356, 1424]
COUNT = 24


def stimulus(div, first, last):
    """Build an original SM83 register test, without cartridge code."""
    program = bytearray([0xF3])

    def write(reg, value):
        program.extend((0x3E, value, 0xE0, reg))

    for reg, value in [(0x26, 0), (0x26, 128), (0x24, 0x77), (0x25, 0xFF)]:
        write(reg, value)
    for i, reg10 in enumerate((first, last)):
        if i:
            # LD B,n then 75 iterations of DEC B / JR NZ,-3. 1204
            # clocks plus 20 clocks for the following NR10 write.
            program.extend((6, 75, 5, 32, 253))
        for j, v in enumerate((reg10, 0, 0xF8, (2048 - div) & 255, 128 | ((2048 - div) >> 8))):
            if j:
                # Fill the space between writes with four-cycle NOPs.
                program.extend(bytes((TIMES[j] - TIMES[j - 1] - 20) // 4))
            write(0x10 + j, v)
    program.extend((0x76, 0x18, 0xFD))
    assert len(program) <= 256
    return bytes(program).ljust(256, b"\0")


def signature():
    return dict(
        model=UPSTREAM,
        clock_hz=RATE,
        times=TIMES,
        probe_sha256=hashlib.sha256((HERE / "sweep.sv").read_bytes()).hexdigest(),
        stimuli_sha256=[hashlib.sha256(stimulus(div, a, b)).hexdigest() for _, div, a, _, b in CASES],
    )


def capture():
    traces = []
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        runner = compile_model(folder, "sweep.sv")
        for note, div, first, cmd, last in CASES:
            print(f"DMG-B gates · PU1 {note:02X}, NR10 {first:02X} S{cmd:02X} → {last:02X}", flush=True)
            (folder / "pulse.bin").write_bytes(stimulus(div, first, last))
            path = run(folder, [*runner, "+BOOTROM=pulse.bin", "+SECS=0.001"], "trace.log")
            events = [
                list(map(int, s.split()[1:])) for s in path.read_text().splitlines() if s.startswith("PU1 ")
            ]
            start = [r[0] for i, r in enumerate(events) if r[4] and not events[i - 1][4]]
            assert len(start) == 2 and start[1] - start[0] == TIMES[-1], start
            clocks = [[t - start[0], s, p, on, trig] for t, s, p, on, trig in events if t >= start[0]]
            assert clocks[0][1:3] == [first, 2048 - div] and clocks[-1][1:3] == [last, 2048 - div], clocks
            traces.append(dict(note=note, divisor=div, initial=first, command=cmd, final=last, clocks=clocks))
    return dict(circuit=signature(), columns=["clock", "nr10", "frequency", "active", "start"], traces=traces)


def sampled(rows):
    # Read each frame at its midpoint relative to the start signal.
    out = []
    for i in range(COUNT):
        position = (2 * i + 1) * RATE // (2 * 44100)
        _, _, freq, active, _ = next(r for r in reversed(rows) if r[0] <= position)
        out.append(2048 - freq if active else 0)
    return out


def compare(binary, data):
    assert data["circuit"] == signature()
    result = []
    assert len(CASES) == len(data["traces"])
    for case, d in zip(CASES, data["traces"]):
        assert tuple(d[k] for k in ("note", "divisor", "initial", "command", "final")) == case
        note, _, a, arg, _ = case
        raw = subprocess.check_output([binary, "sweep", str(note), str(a), str(arg)], text=True)
        actual = list(map(int, raw.split()))
        target = sampled(d["clocks"])
        assert actual == target, (case, target, actual)
        result.append(dict(note=note, nr10=a, command=arg, active_divisor=actual))
    print(f"{len(result)} PU1 attacks · {COUNT} gated timers matched per attack.")
    return result
