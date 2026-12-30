# SPDX-License-Identifier: MPL-2.0
"""Interrupt a maximum-size USB bank upload, then inspect a separate cold boot.

Exercise both sides and each individual erase/program. The native file service
must report the complete old or new file. The reference digest is calculated
over the portable file, before flash-only spacing is inserted.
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

from usb import IMAGE, LIVE, ROOT, MODELS, file_op, sx

WORK = ROOT / "build/kit-power"
A = 0xE7000
B = 0xF2000
SIZE = 0x5000


def version(data, variant):
    # Vary data even at pages where the loader checks for a record.
    bank = bytearray(data)
    for i in range(98, 98 + 16288):
        bank[i] ^= variant
    for i in range(4):
        off = 0xF00 - 32 + i * 4088
        bank[off : off + 8] = b"123456AT"
    struct.pack_into("<I", bank, 4, zlib.crc32(bank[8:]))
    return bytes(bank)


def boot(chip, initial, payload=None, cut=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FM1_")}
    env.update(FM1_BENCH_KEYS="100:pot:430", FM1_USB_SEND="@packets.txt")
    if cut:
        env["FM1_FLASH_CUT"] = str(cut)
    packets = []
    now = 820
    if payload:
        packets.append(
            (
                now,
                file_op(
                    4,
                    sx.OP_BEGIN,
                    struct.pack("<II", len(payload), zlib.crc32(payload)),
                ),
            )
        )
        now += 200
        for off in range(0, len(payload), 512):
            packets.append(
                (
                    now,
                    file_op(
                        4, sx.OP_DATA, struct.pack("<I", off) + payload[off : off + 512]
                    ),
                )
            )
            now += 32
        packets.append((now, file_op(4, sx.OP_COMMIT)))
        now += 530
    else:
        packets.append((now, file_op(4, sx.OP_SUM)))
        now += 250
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        folder = Path(temp)
        (folder / "work").mkdir()
        path = folder / "unit.bin"
        if initial is not None:
            path.write_bytes(initial)
        (folder / "packets.txt").write_text(
            ";".join(f"{t}:{bytes(pkt).hex()}" for t, pkt in packets)
        )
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
                str(now),
                "--lcd-only",
                "--usb",
            ],
            cwd=folder,
            env=env,
            stdout=sp.PIPE,
            stderr=sp.STDOUT,
            timeout=90,
            text=True,
        )
        log = run.stdout
        assert run.returncode == 0, log[-400:]
        image = path.read_bytes()
    assert len(image) == 0x100000
    count = int(re.search(r"flash: (\d+) erases / programs", log)[1])
    value = None
    if cut:
        assert f"power cut at op {cut}" in log
    else:
        replies = [
            sx.decode(bytes.fromhex(x)) for x in re.findall(r"usb in:[ \t]*(.*)", log)
        ]
        assert len(replies) == len(packets), (len(replies), len(packets), log[-400:])
        for (_, request), (cmd, data) in zip(packets, replies):
            expected, body = sx.decode(request)
            assert (
                cmd == expected == sx.FILES
                and data[:4] == body[:1] + bytes([sx.ST_OK]) + body[1:3]
            ), data
        if not payload:
            assert image == initial and count == 0
            value = struct.unpack("<II", replies[0][1][4:])
    return image, count, value


def identical_rest(original, image, target):
    assert (
        original[:target] == image[:target]
        and original[target + SIZE :] == image[target + SIZE :]
    )
    for base in range(target, target + SIZE, 4096):
        assert image[base + 0xF00 : base + 0xF08] == b"\xff" * 8


def check(chip, all_cuts, jobs):
    b = (ROOT / "build/browser/fromcart.nbk").read_bytes()
    assert len(b) == 16392
    earlier, previous, update = (version(b, n) for n in (13, 44, 115))
    one, _, _ = boot(chip, None, earlier)
    two, _, _ = boot(chip, one, previous)
    three, operations, _ = boot(chip, two, update)
    assert b"FMF1" == one[A : A + 4] == two[B : B + 4] == three[A : A + 4]
    identical_rest(one, two, B)
    identical_rest(two, three, A)

    def verify(img, expected):
        _, _, value = boot(chip, img)
        assert value == (len(expected), zlib.crc32(expected)), (chip, value)

    verify(one, earlier)
    verify(two, previous)
    verify(three, update)
    # Simulate damaged data, then repair without erasing the good side.
    bad = bytearray(three)
    bad[A + 300] ^= 1
    verify(bad, previous)
    repaired, _, _ = boot(chip, bad, earlier)
    identical_rest(bad, repaired, A)
    verify(repaired, earlier)
    points = (
        range(1, operations + 1)
        if all_cuts
        else sorted({1, 2, 5, operations // 2, *range(operations - 3, operations + 1)})
    )
    print(chip, len(points), "of", operations, "kit cuts", flush=True)

    def interrupt(index):
        image, _, _ = boot(chip, two, update, index)
        identical_rest(two, image, A)
        committed = image[A : A + SIZE] == three[A : A + SIZE]
        verify(image, update if committed else previous)
        return index, committed

    with ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(interrupt, points))
    committed = [n for n, ok in results if ok]
    # Unlike a panel save, USB bank commit is the final flash operation.
    # The simulated cut tears the 20-byte header halfway through. Even at
    # the last cut, verify only the previous bank survives. A separate
    # uninterrupted upload above must boot to the new version.
    assert len(committed) == 0, (chip, committed)
    return dict(
        chip=chip,
        sha256=hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
        flash_operations=operations,
        tested_cuts=len(results),
        checked_old=len(results) - len(committed),
        checked_new=len(committed),
        completed_write_verified=True,
        crc_fallback=True,
        saved_after_recovery=True,
        unrelated_sectors_unchanged=True,
        guard_pages_intact=True,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--jobs", type=int, default=3)
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    rows = [check(m, args.all, max(1, min(8, args.jobs))) for m in MODELS]
    out = ROOT / "docs/kit-power.json" if args.all else WORK / "quick.json"
    out.write_text(json.dumps(rows, indent=2) + "\n")
    print(rows)
