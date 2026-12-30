# SPDX-License-Identifier: MPL-2.0
"""Exercise the real packaged app across independent cold boots in fm1-live.

A private 1 MiB flash file models a unit. MIDI is disabled. Record D, A and F
into the same cell across boots. For each failure point, start with both banks
occupied (D in bank 1, A in bank 2), interrupt the overwrite of D with F, then
cold boot the result. The LCD must show the last committed note. Comparing
with known normal boots catches bad preference records and recovery logic
that a file-only CRC check would miss.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import subprocess as sp
import tempfile
import zlib
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("NIBBLE_CACHE", ROOT.parent / ".cache/nibble")).resolve()
IMAGE = ROOT / "fm1/build/nibble.fwsc"
WORK = ROOT / "build/power"
LIVE = os.environ.get("FM1_LIVE") or next((CACHE / "emu").rglob("fm1-live"))
FIRST = 0x97000
SECOND = 0x9F000
PREFS = 0xFC000
BANK = 0x8000
LENGTH = 32536
HEADER = 32
NOTES = {"D4": 27, "A4": 34, "F4": 30, "G4": 32}


def boot(chip, flash, note=None, cut=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FM1_")}
    # Override the emulator's default demo input even on a read-only boot.
    env["FM1_BENCH_KEYS"] = "100:pot:752"
    if note:
        env["FM1_BENCH_KEYS"] += (
            f",800:REC,920:REC^,1050:{note}@100,1150:{note}^,1230:REC,1330:REC^,1420:SAVE,1520:SAVE^"
        )
    if cut:
        env["FM1_FLASH_CUT"] = str(cut)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp)
        (folder / "work").mkdir()
        path = folder / "unit.bin"
        if flash:
            path.write_bytes(flash)
        run = sp.run(
            [
                LIVE,
                "--fwsc",
                IMAGE,
                "--midi",
                "none",
                "--flash-chip",
                chip,
                "--flash",
                path,
                "--shot",
                "2130" if note else "988",
                "--lcd-only",
            ],
            cwd=folder,
            env=env,
            text=True,
            stdout=sp.PIPE,
            stderr=sp.STDOUT,
            timeout=70,
        )
        assert not run.returncode, run.stdout[-1100:]
        if cut:
            assert f"power cut at op {cut}" in run.stdout, (cut, run.stdout[-250:])
        count = int(re.search(r"flash: (\d+) erases / programs", run.stdout)[1])
        data = path.read_bytes()
        assert len(data) == 1048576
        if not note:
            assert not count and data == flash, "Cold boot modified the data"
        with Image.open(folder / "work/lcd.ppm") as frame:
            lcd = frame.convert("RGB")
        assert lcd.size == (240, 240)
        return data, lcd, count


def row(lcd):
    # First two rows including the three note glyphs but excluding blink and toast.
    return lcd.crop((28, 38, 151, 59)).tobytes()


def inspect(flash, bank, expect):
    payload = flash[bank + HEADER : bank + HEADER + LENGTH]
    assert flash[bank : bank + 4] == b"FMF1" and payload[:4] == b"NIB1"
    assert zlib.crc32(payload[8:]) == int.from_bytes(payload[4:8], "little")
    assert payload[5216] == NOTES[expect]
    assert payload[8:16] == b"BIT TEST"


def stable(a, b, pref_bank=0):
    # During this overwrite the active second copy, all other files, settings
    # unrelated to Nibble and the application area must stay as they were.
    assert a[:FIRST] == b[:FIRST]
    assert a[SECOND:PREFS] == b[SECOND:PREFS]
    # The two preference sectors also alternate between saves.
    prev = PREFS + (1 - pref_bank) * 4096
    assert a[prev : prev + 4096] == b[prev : prev + 4096]
    assert a[PREFS + 8192 :] == b[PREFS + 8192 :]


def check(chip, exhaustive, jobs):
    samples = WORK / chip
    samples.mkdir(exist_ok=True)
    one, _, _ = boot(chip, None, "D4")
    inspect(one, FIRST, "D4")
    two, _, _ = boot(chip, one, "A4")
    inspect(two, SECOND, "A4")
    three, saved, operations = boot(chip, two, "F4")
    inspect(three, FIRST, "F4")
    stable(two, three)
    saved.save(samples / "saved.png")
    _, picture_a, _ = boot(chip, two)
    _, picture_f, _ = boot(chip, three)
    old, new = row(picture_a), row(picture_f)
    assert old != new
    picture_a.save(samples / "old.png")
    picture_f.save(samples / "new.png")
    broken = bytearray(three)
    broken[FIRST + HEADER + 5216] ^= 1
    _, fallback, _ = boot(chip, broken)
    assert row(fallback) == old, "Newest data damaged but old song wasn't recovered"
    fallback.save(samples / "recovered.png")
    repair, _, _ = boot(chip, broken, "G4")
    inspect(repair, FIRST, "G4")
    stable(broken, repair, pref_bank=1)
    _, restored, _ = boot(chip, repair)
    assert row(restored) not in [old, new], "Subsequent save did not survive"
    restored.save(samples / "repaired.png")

    def interrupt(n):
        data, _, _ = boot(chip, two, "F4", cut=n)
        stable(two, data)
        committed = data[FIRST:SECOND] == three[FIRST:SECOND]
        _, screen, _ = boot(chip, data)
        assert row(screen) == (new if committed else old), ("Wrong song after power loss", chip, n)
        if n in (1, operations // 2, operations):
            screen.save(samples / f"cut-{n}.png")
        return n, committed

    points = (
        range(1, operations + 1)
        if exhaustive
        else sorted(set([1, 2, 8, 9, 10, operations // 2, *range(operations - 6, operations + 1)]))
    )
    print(f"{chip}: checking {len(points)} of {operations} power cuts...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(interrupt, points))
    new_at = [n for n, updated in results if updated]
    assert 0 < len(new_at) < len(results)
    assert all(updated == (n >= new_at[0]) for n, updated in results)
    summary = dict(
        chip=chip,
        sha256=hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
        flash_operations=operations,
        tested_cuts=len(results),
        checked_old=len(results) - len(new_at),
        checked_new=len(new_at),
        first_observed_new=new_at[0],
        crc_fallback=True,
        saved_after_recovery=True,
        unrelated_sectors_unchanged=True,
    )
    print(summary, flush=True)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--all", action="store_true", help="cut every single erase and page program")
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    records = [check(chip, args.all, max(1, min(8, args.jobs))) for chip in ["p25q80", "uc25hq80"]]
    dest = ROOT / "docs/power.json" if args.all else WORK / "quick.json"
    dest.write_text(json.dumps(records, indent=2) + "\n")
