# SPDX-License-Identifier: MPL-2.0
"""Boot the packaged pi32v2 firmware with both emulated FM-1 flash variants."""

import argparse
import hashlib
import json
import os
import re
import subprocess as sp
import wave
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("NIBBLE_CACHE", ROOT.parent / ".cache/nibble")).resolve()
IMAGE = ROOT / "fm1/build/nibble.fwsc"
CASES = {
    "p25q80": (
        5100,
        [1100, 1600, 2250, 3120, 4560, 4950],
        "250:pot:760,1200-1330:REC,1420-1560:n8,1660-1790:REC,1840:enc0:-1,"
        "2030-2160:PLAY,2520-2650:HOME,3200-3330:PLAY,3540-3660:SAVE",
    ),
    "uc25hq80": (
        10300,
        [1150, 1900, 2870, 3800, 5400, 6470, 8120, 9450, 10150],
        "300:pot:850,1250-1370:PLAY,2180-2320:FX,3500-3630:FX,4210-4330:EDIT,"
        "5200-5340:HOME,6120-6260:GLO,7380-7500:EDIT,9060-9180:PLAY,9350-9480:SAVE",
    ),
}

# Same volume and output path as the DMG speaker recording. Choose the
# Color clock with GLO, SELECT and K4 before starting the same project.
COLOR = (
    10150,
    [1830, 2200, 5800, 9900],
    "300:pot:850,1160-1290:GLO,1450:enc0:3,1670:enc5:1,1930-2090:PLAY,2640-2790:EDIT,9700-9830:PLAY",
)


def audio(path):
    with wave.open(str(path)) as wav:
        assert wav.getnchannels() == 2 and wav.getsampwidth() == 2 and wav.getframerate() == 44100
        return np.frombuffer(wav.readframes(wav.getnframes()), "<i2").reshape(-1, 2).astype(float)


def alignment(actual, ref):
    # Pick one integer lag using the first 0.79 s of the left channel.
    n = 2 ** int(np.ceil(np.log2(len(actual) + 35000)))
    prod = np.fft.rfft(actual[:, 0], n) * np.fft.rfft(ref[:35000, 0], n).conj()
    start = int(np.fft.irfft(prod, n)[: len(actual) - len(ref) + 1].argmax())
    x = actual[start : start + len(ref)]
    left, right = [round(float(np.corrcoef(x[:, i], ref[:, i])[0, 1]), 7) for i in range(2)]
    assert min(left, right) > 0.98, (start, left, right)
    return dict(lag_samples=start, samples=len(ref), left=left, right=right)


def peripheral_log(text):
    # fm1-emu v0.6.1 groups by (address, direction), not just by address.
    # The reset source is sampled by fm1_sys.h. The flash path in
    # fm1_flash.h saves, waits, disables, waits and restores SFC_CON.
    counts = re.search(r"(\d+) unknown MMIO accesses at (\d+) addresses", text)
    rows = re.findall(r"^  (read|write) +@ (0x[0-9a-f]+) first value=(0x[0-9a-f]+) x(\d+)$", text, re.M)
    assert counts and len(rows) == int(counts[2]), "Missing, changed or truncated MMIO report"
    expected = {("read", 0x100C0), ("read", 0x40200), ("write", 0x40200)}
    actual = {(op, int(addr, 16)): int(n) for op, addr, value, n in rows}
    assert len(actual) == len(rows) and set(actual) == expected, actual
    assert sum(actual.values()) == int(counts[1]) and all(int(v, 16) == 0 for _, _, v, _ in rows)
    src = actual["read", 0x100C0]
    reads = actual["read", 0x40200]
    writes = actual["write", 0x40200]
    assert src == 1 and writes > 0 and writes % 2 == 0 and 2 * reads == 3 * writes, actual
    return dict(
        unknown_mmio_accesses=int(counts[1]),
        unknown_mmio_addresses=len({a for _, a in actual}),
        unknown_mmio_operations=len(rows),
        reset_source_reads=src,
        flash_control_reads=reads,
        flash_control_writes=writes,
        flash_windows=writes // 2,
    )


def check(chip, ms, snaps, keys, inspect, *, color=False):
    dest = ROOT / "build/chips" / (chip + ("-color" if color else ""))
    dest.mkdir(parents=True, exist_ok=True)
    work = dest / "work"
    work.mkdir(exist_ok=True)
    log = dest / "cpu.log"
    wav = dest / "device.wav"
    digest = hashlib.sha256(IMAGE.read_bytes()).hexdigest()
    stamp = dest / "package.sha256"
    if not inspect:
        print(f"Booting {chip} for {ms} ms", flush=True)
        emu = os.environ.get("FM1_EMU") or next((CACHE / "emu").rglob("fm1-emu"))
        nm = Path(os.environ.get("FM1B_OPEN_TC", CACHE / "tc/bin")) / "llvm-nm"
        symbols = sp.check_output([nm, "-n", IMAGE.with_suffix(".elf")], text=True)
        ptr = re.search(r"^([\da-f]+) [a-zA-Z] fm1b_dbg$", symbols, re.M)[1]
        with log.open("w") as output:
            sp.run(
                [
                    emu,
                    "--fwsc",
                    IMAGE,
                    "--ms",
                    str(ms),
                    "--flash-chip",
                    chip,
                    "--snap",
                    ",".join(map(str, snaps)),
                    "--keys",
                    keys,
                    "--wav",
                    wav,
                    "--dump",
                    ptr,
                    "12",
                ],
                cwd=dest,
                env={**os.environ, "FM1_STRICT": "1"},
                stdout=output,
                stderr=sp.STDOUT,
                check=True,
            )
        stamp.write_text(digest)
    assert stamp.read_text() == digest, "Measurements are for a different firmware"
    text = log.read_text()
    assert "display_on=true" in text and f"time {ms} ms" in text
    dbg = [int(n, 16) for r in re.findall(r"^  0x[0-9a-f]+: ([\da-f ]+)$", text, re.M) for n in r.split()]
    assert len(dbg) == 12 and dbg[0] == 0x44424731, dbg
    for t in snaps:
        im = Image.open(work / f"lcd_{t}.bmp").convert("RGB")
        assert im.size == (240, 240) and len(im.getcolors(65536)) >= 4
        im.save(dest / f"{t}.png")
    samples = audio(wav)
    assert samples.shape[0] >= 44 * (ms - 65)
    peak = int(np.max(abs(samples)))
    assert 500 < peak < 32767
    record = {
        "model": chip,
        "sha256": digest,
        "simulated_ms": ms,
        "audio_halves": dbg[1],
        "max_render_us": dbg[2],
        "late_buffers": dbg[5],
        "ui_frames": dbg[7],
        "boots": dbg[10],
        "audio_peak_16bit": peak,
        **peripheral_log(text),
    }
    if chip == "uc25hq80":
        preview = audio(ROOT / "build/browser" / ("color.wav" if color else "four.wav"))
        record["simulator_comparison"] = alignment(samples, preview)
    print(record, flush=True)
    assert dbg[1] > 500 and dbg[7] > 50 and dbg[10] == 1 and dbg[5] == 0
    return record


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--inspect", action="store_true", help="only check existing emulator output")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/fm1.json")
    args = ap.parse_args()
    reports = [check(chip, *case, args.inspect) for chip, case in CASES.items()]
    target = next(r for r in reports if r["model"] == "uc25hq80")
    target["color"] = check("uc25hq80", *COLOR, args.inspect, color=True)
    args.out.write_text(json.dumps(reports, indent=2) + "\n")
