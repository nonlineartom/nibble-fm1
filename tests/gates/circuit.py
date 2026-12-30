# SPDX-License-Identifier: MPL-2.0
"""Record numerical test results from an independent DMG-CPU B gate model.

Only the --simulate command needs Icarus Verilog and the model sources.
The stimulus programs use no cartridge, boot firmware, samples or music.
"""

import base64
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REV = "786f8c8aaac7ae507eac2a59f2a7d3d5e91dfe66"
DIGEST = "8348836e9d0cc429ee102e3894b3d53e44f3eeeda501af892a01f67e9ac047c0"
UPSTREAM = "https://github.com/msinger/dmg-sim/tree/" + REV
URL = "https://codeload.github.com/msinger/dmg-sim/tar.gz/" + REV
RATE = 4194304
RUNS = {5: "0.630", 13: "0.045", 0: "0.067"}

# Matching the seven signal buttons plus both shapes of Key Waves.
# name, NR43 of the concurrent noise test, DAC number, cycles per repeat, repeats.
CASES = [
    ("Square", 0, 1, 9536, 24),
    ("Narrow pulse", 13, 1, 9536, 16),
    ("Second pulse", 0, 2, 9536, 24),
    ("Four-bit wave", 0, 3, 19072, 12),
    ("Long noise", 5, 4, 32767 * 80, 1),
    ("Short noise", 13, 4, 127 * 80, 16),
    ("Fast noise", 0, 4, 32767 * 8, 1),
    ("Triangle 00", 5, 3, 9536, 16),
    ("Ramp 01", 13, 3, 9536, 16),
]


def stimulus(noise):
    """A tiny original SM83 test, run in the low 256 bytes after reset."""
    program = bytearray([0xF3])  # DI

    def write(reg, value):
        program.extend([0x3E, value, 0xE0, reg])  # LD A,value and LDH (FF00+reg),A

    write(0x26, 0)
    write(0x26, 128)
    write(0x24, 0x77)
    write(0x25, 0xFF)
    ramp = noise == 13
    octave_up = noise != 0
    wave = "00112233445566778899aabbccddeeff" if ramp else "0123456789abcdeffedcba9876543210"
    for i, value in enumerate(bytes.fromhex(wave)):
        write(0x30 + i, value)
    for reg, value in [
        (0x11, 0 if ramp else 0x80),
        (0x12, 0xF8),
        (0x13, 0xD6),
        (0x16, 0x40),
        (0x17, 0xF8),
        (0x18, 0xD6),
        (0x1C, 0x20),
        (0x1A, 0x80),
        (0x1D, 0x6B if octave_up else 0xD6),
        (0x21, 0xF8),
        (0x22, noise),
        (0x14, 0x86),
        (0x19, 0x86),
        (0x1E, 0x87 if octave_up else 0x86),
        (0x23, 0x80),
    ]:
        write(reg, value)
    program.extend([0x76, 0x18, 0xFD])  # HALT, JR back to HALT
    assert len(program) <= 256
    return bytes(program).ljust(256, b"\0")


def signature():
    return {
        "model": UPSTREAM,
        "tar_sha256": DIGEST,
        "clock_hz": RATE,
        "stimuli_sha256": {f"{k:02x}": hashlib.sha256(stimulus(k)).hexdigest() for k in RUNS},
        "probe_sha256": hashlib.sha256((HERE / "probe.sv").read_bytes()).hexdigest(),
        "timing": "default",
        "simplified_oam": True,
        "simplified_wave_ram": False,
    }


def source(folder, probe):
    # Only extract the simulator source files. No third-party boot code.
    cached = os.getenv("DMG_SIM_TGZ")
    if cached:
        blob = Path(cached).read_bytes()
    else:
        with urlopen(URL, timeout=45) as resp:
            blob = resp.read()
    if hashlib.sha256(blob).hexdigest() != DIGEST:
        raise ValueError("Unexpected dmg-sim source archive")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        for item in tar:
            if not item.isfile():
                continue
            rel = Path(item.name).relative_to("dmg-sim-" + REV)
            if ".." in rel.parts or (rel.suffix != ".sv" and str(rel) not in ("Makefile", "timescale.f")):
                continue
            target = folder / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(item) as raw:
                target.write_bytes(raw.read())
    top = folder / "dmg_cpu_b_gameboy.sv"
    # Icarus 13 lacks String.tolower. We do not give the model an event
    # file. Skip this string operation in the unused event-file parser.
    testbench = top.read_text()
    assert testbench.count("cmd = cmd.tolower();") == 1
    top.write_text(testbench.replace("cmd = cmd.tolower();", "// No event input."))
    shutil.copyfile(HERE / probe, folder / "nibble_sample.sv")


def run(folder, command, log):
    dest = folder / log
    with dest.open("wb") as out:
        result = subprocess.run(command, cwd=folder, stdout=out, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(command[0] + " failed\n" + dest.read_text()[-2200:])
    return dest


def compile_model(folder, probe="probe.sv"):
    source(folder, probe)
    lib = os.getenv("IVERILOG_LIB")
    compiler, vvp = "iverilog", ["vvp", "-N"]
    if lib:
        if not re.fullmatch(r"/[A-Za-z0-9_./+:-]+", lib):
            raise ValueError("Use a plain absolute path for IVERILOG_LIB")
        compiler += " -B " + lib
        vvp.append("-M" + lib)
    binary = "dmg_cpu_b_gameboy.vvp"
    run(
        folder,
        [
            "make",
            "IVERILOG=" + compiler,
            "SIMPLIFIED_WAVERAM=",
            "IVERILOG_FLAGS=-g2012 -gspecify -f timescale.f -gsupported-assertions",
            "AV_DUMP=snd_dump.sv vid_dump.sv nibble_sample.sv",
            binary,
        ],
        "make.log",
    )
    return [*vvp, binary, "-none"]


def capture(folder):
    runner = compile_model(folder)
    records = {}
    for reg, limit in RUNS.items():
        print(f"DMG-B gates with NR43={reg:02X}, {limit} seconds of chip time", flush=True)
        (folder / "stimulus.bin").write_bytes(stimulus(reg))
        path = run(folder, [*runner, "+BOOTROM=stimulus.bin", "+SECS=" + limit], f"{reg:02x}.log")
        records[reg] = collect(path)
    return records


def collect(path):
    rows = []
    previous = 0
    for line in path.read_text().splitlines():
        if line.startswith("DAC "):
            _, clock, value = line.split()
            assert len(value) == 4 and int(clock) > previous
            previous = int(clock)
            rows.append((previous, int(value, 16)))
    assert rows and rows[0][1] == 0
    return rows


def trace(rows, channel, span):
    old = 0
    edges = bytearray()
    start = None
    for t, word in rows:
        level = word >> (4 * (4 - channel)) & 15
        if old == level:
            continue
        old = level
        if start is None:
            start = last = t
        if t - start > span:
            break
        edges.extend(struct.pack("<HB", t - last, level))
        last = t
    # Include the closing edge of the final period as a guard.
    assert start is not None and last - start == span and edges[-1] == edges[2]
    return {"first_clock": start, "u16_delta_u8_level": base64.b64encode(edges).decode("ascii")}


def measurement():
    if not all(shutil.which(x) for x in ("iverilog", "vvp", "make")):
        raise SystemExit("Install Icarus Verilog and make for --simulate. The normal check is offline.")
    with tempfile.TemporaryDirectory(prefix="nibble-dmg-") as tmp:
        rows = capture(Path(tmp))
    traces = {}
    for name, reg, ch, period, n in CASES:
        traces[name] = trace(rows[reg], ch, period * n)
    return {"circuit": signature(), "traces": traces}
