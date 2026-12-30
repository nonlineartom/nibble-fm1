# SPDX-License-Identifier: MPL-2.0
"""Profile a changing WAV DAC, both pulses and the fastest noise clock together.

Only private emulator files are used. The exact update package boots for each
target. Seed the file area from a normal panel save in that same version and
flash model, then replace one project payload with a valid test exercise.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import tempfile
import zlib
from PIL import Image

import power
from power import FIRST, HEADER, LENGTH, LIVE, ROOT

OUT = ROOT / "build/stress"
FONT = (ROOT / "fm1/pixels.h").read_text()
GLYPHS = {tuple(map(int, row.split(","))): c for c, row in re.findall(r"\['(.)'\] = \{([0-9, ]+)\}", FONT)}
GLYPHS[(0,) * 7] = " "


def read_text(pic, x, y, count, large=False):
    # Same 5x7 patterns the firmware sends to the LCD.
    letters = []
    width = 8 if large else 6
    for i in range(count):
        rows = tuple(
            sum(
                16 >> c
                for c in range(5)
                if max(
                    pic.getpixel(
                        (
                            x + i * width + c + int(large and c > 0),
                            y + r + (int(r >= 2) + int(r >= 6) if large else 0),
                        )
                    )
                )
                > 90
            )
            for r in range(7)
        )
        letters.append(GLYPHS.get(rows, "?"))
    return "".join(letters)


def profile(chip, unit, pu, wave):
    song = sp.check_output([OUT / "rates", str(pu), str(wave)])
    assert len(song) == LENGTH and song[:4] == b"NIB1"
    f = bytearray(unit)
    assert f[FIRST : FIRST + 4] == b"FMF1"
    f[FIRST + HEADER : FIRST + HEADER + LENGTH] = song
    struct.pack_into("<I", f, FIRST + 12, zlib.crc32(song))
    struct.pack_into("<I", f, FIRST + 16, zlib.crc32(f[FIRST : FIRST + 16]))
    env = {k: v for k, v in os.environ.items() if not k.startswith("FM1_")}
    env["FM1_BENCH_KEYS"] = "100:pot:360,800:PLAY,920:PLAY^,1080:GLO,1190:GLO^"
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        path = d / "unit.bin"
        path.write_bytes(f)
        result = sp.run(
            [
                LIVE,
                "--fwsc",
                power.IMAGE,
                "--flash-chip",
                chip,
                "--flash",
                path,
                "--midi",
                "none",
                "--shot",
                "2010",
                "--lcd-only",
            ],
            cwd=d,
            env=env,
            stdout=sp.PIPE,
            stderr=sp.STDOUT,
            text=True,
            timeout=85,
            check=True,
        )
        assert "flash: 0 erases" in result.stdout
        assert bytes(f) == path.read_bytes()
        with Image.open(d / "work/lcd.ppm") as im:
            screen = im.convert("RGB")
        screen.save(OUT / f"{chip}-{pu}-{wave}.png")
    text = read_text(screen, 7, 199, 23)
    value = re.search(r"CPU (\d+)%   XRUN (\d+)", text)
    assert value, text
    # The default project would make this test pass spuriously.
    assert read_text(screen, 7, 27, 8, True) == "MAX RATE"
    assert screen.getpixel((165, 9))[1] > 120
    peak = int(re.search(r"audio peak over the last 0\.5 s: (\d+)", result.stdout)[1])
    assert peak > 0
    record = dict(
        pulse_divisor=pu,
        wave_divisor=wave,
        noise_register=0,
        display_cpu_pct=int(value[1]),
        xruns=int(value[2]),
        peak=peak,
    )
    print(chip, record, flush=True)
    return record


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out", type=Path, default=ROOT / "docs/stress.json")
    ap.add_argument("--quick", action="store_true")
    opt = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    power.WORK.mkdir(parents=True, exist_ok=True)
    sp.run(
        [
            "cc",
            "-std=c99",
            "-O2",
            "-ffp-contract=off",
            "-Ifm1",
            "tests/rates.c",
            "fm1/project.c",
            "fm1/engine.c",
            "fm1/tone.c",
            "-o",
            OUT / "rates",
        ],
        cwd=ROOT,
        check=True,
    )
    digest = hashlib.sha256(power.IMAGE.read_bytes()).hexdigest()
    records = []
    for chip in ["p25q80", "uc25hq80"]:
        flash = power.boot(chip, None, "D4")[0]
        power.inspect(flash, FIRST, "D4")
        cases = [(1, 1), (6, 3), (6, 15), (6, 16)] if opt.quick else [(1, 1)] + [(6, i) for i in range(1, 25)]
        with ThreadPoolExecutor(max_workers=opt.jobs) as workers:
            tests = list(workers.map(lambda case: profile(chip, flash, *case), cases))
        records.append(
            dict(
                model=chip,
                sha256=digest,
                simulated_ms_per_run=2010,
                max_display_cpu_pct=max(t["display_cpu_pct"] for t in tests),
                total_xruns=sum(t["xruns"] for t in tests),
                cases=tests,
            )
        )
    opt.out.write_text(json.dumps(records, indent=2) + "\n")
    assert all(r["total_xruns"] == 0 and r["max_display_cpu_pct"] < 90 for r in records)


if __name__ == "__main__":
    main()
