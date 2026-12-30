# SPDX-License-Identifier: MPL-2.0
"""Sweep the boundary between two triggers on both independent duty counters."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import tempfile

from circuit import HERE, RATE, UPSTREAM, compile_model, run

SHIFTS = range(-5, 9)
LEAD = [140, 96, 68, 0]


def strikes(offset):
    # Times in normal-speed SM83 machine cycles. PU1 and PU2 are both
    # running. The last two attacks move across timer rollovers. Each tuple
    # contains time, channel index, timer divisor and duty setting.
    return [
        (0, 0, 53, 2),
        (596, 1, 71, 2),
        (13 * 53 + offset, 0, 72, 0),
        (596 + 8 * 71 + offset, 1, 123, 3),
        (13 * 53 + 9 * 72 + 2 * offset, 0, 171, 1),
        (596 + 8 * 71 + 6 * 123 + 2 * offset, 1, 42, 1),
    ]


def program(offset):
    # A new, self-contained 256-byte diagnostic. No boot or tracker code.
    data = bytearray([0xF3])
    tick = 0

    def write(addr, v):
        nonlocal tick
        data.extend((0x3E, v, 0xE0, addr))
        tick += 5

    def wait(n):
        nonlocal tick
        assert n >= 0
        tick += n
        if n > 6:
            b = (n - 1) // 4
            assert 1 <= b <= 255
            data.extend((0x06, b, 0x05, 0x20, 0xFD))  # 4*b+1 machine cycles
            n -= 4 * b + 1
        data.extend(bytes(n))

    for reg, value in [(0x26, 0), (0x26, 128), (0x24, 0x77), (0x25, 0xFF), (0x10, 0)]:
        write(reg, value)
    first = tick + 40
    for at, ch, div, duty in strikes(offset):
        wait(first + at - 40 - tick)
        for i, b in enumerate((duty << 6, 0xF8, (2048 - div) & 255, 128 | ((2048 - div) >> 8))):
            if i:
                wait((LEAD[i - 1] - LEAD[i]) // 4 - 5)
            write(0x11 + 5 * ch + i, b)
        assert tick == first + at
    data.extend((0x76, 0x18, 0xFD))
    assert len(data) <= 256
    return bytes(data).ljust(256, b"\0")


def signature():
    return dict(
        model=UPSTREAM,
        clock_hz=RATE,
        lead_clocks=LEAD,
        probe_sha256=hashlib.sha256((HERE / "phase.sv").read_bytes()).hexdigest(),
        programs_sha256=[hashlib.sha256(program(i)).hexdigest() for i in SHIFTS],
    )


def read(path, offset):
    # Rising start and frequency-reset lines are sampled at the crystal
    # rate. A timer strobe is counted even when the DAC does not change.
    fields = [l.split() for l in path.read_text().splitlines() if l.startswith("BOTH ")]
    start = None
    rows = []
    for c in (0, 1):
        last = 0
        active = None
        events = strikes(offset)[c::2]
        count = 0
        for record in fields:
            now = int(record[1])
            pins = int(record[2 + c], 2)
            if pins & 64 and not last & 64:
                at, ch, div, width = events[count]
                if start is None:
                    start = now
                assert now - start == 4 * at and c == ch
                active = dict(channel=c, start=4 * at, divisor=div, duty=width, strobes=[])
                rows.append(active)
                count += 1
            if active and pins & 16 and not last & 16:
                assert pins & 15 in (0, 15)
                active["strobes"].append([now - start - active["start"], pins & 15])
            last = pins
        assert count == 3
    return dict(offset=offset, strikes=rows)


def capture():
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        runner = compile_model(folder, "phase.sv")
        runner[-2] = str(folder / runner[-2])

        def measure(k):
            dst = folder / str(k)
            dst.mkdir()
            (dst / "p.bin").write_bytes(program(k))
            log = run(dst, [*runner, "+BOOTROM=p.bin", "+SECS=0.003"], "phase.log")
            return read(log, k)

        with ThreadPoolExecutor(max_workers=3) as pool:
            traces = list(pool.map(measure, SHIFTS))
    return dict(circuit=signature(), columns=["clock_from_start", "level"], traces=traces)


def compare(binary, source):
    assert signature() == source["circuit"]
    total = 0
    rows = []
    assert len(SHIFTS) == len(source["traces"])
    for offset, case in zip(SHIFTS, source["traces"]):
        assert offset == case["offset"]
        for c in (0, 1):
            cols = [s for s in case["strikes"] if s["channel"] == c]
            assert len(cols) == 3
            stream = ""
            expected = []
            events = strikes(offset)[c::2]
            assert len(events) == len(cols)
            for j, (ev, item) in enumerate(zip(events, cols)):
                at, ch, div, width = ev
                assert ch == c and (4 * at, div, width) == (item["start"], item["divisor"], item["duty"])
                ref = item["strobes"]
                total += len(ref)
                # Use the observed next start or stop just beyond the final
                # strobe. No per-strike adjustment to the timer or duty state.
                if j < 2:
                    limit = cols[j + 1]["start"] - 4 * at
                    following = cols[j + 1]["duty"]
                else:
                    limit = ref[-1][0] + 1
                    following = width
                stream += f"{c} {div} {width} {limit} {following}\n"
                expected.extend(ref)
                expected.append("end")
                rows.append(
                    dict(
                        offset=offset,
                        channel=c,
                        trigger=j,
                        divisor=div,
                        duty=width,
                        first=ref[0][0],
                        last=ref[-1][0],
                        count=len(ref),
                        extra=ref[0][0] - 4 * div,
                    )
                )
            for late in (0, 1):
                raw = subprocess.check_output([str(binary), "pulses", str(late)], input=stream, text=True)
                actual = [row if row == "end" else list(map(int, row.split())) for row in raw.splitlines()]
                assert expected == actual, (offset, c, late, expected, actual)
    assert len(rows) == 84 and all(r["extra"] == (3 if r["trigger"] else 7) for r in rows)
    print(f"Both pulse timers matched at all {total:,} strobes on each side of the scheduling boundary.")
    return dict(
        reference=signature(), triggers=len(rows), strobes=total, paths=["pending", "late"], measurements=rows
    )
