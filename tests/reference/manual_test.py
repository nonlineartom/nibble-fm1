# SPDX-License-Identifier: MPL-2.0
"""Exercise manual frame offsets in genuine LSDj phrases and tables.

Put the index in the first byte of each test frame. Check the full 16
bytes on every copy. Compare independently scheduled writes and audio
from the first NR34 trigger, with no shifts at subsequent transitions.
"""

import argparse
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
from bench import Cartridge, ROM
from formats import NB, FX
from motion import metrics
from resync_test import timestamp
from startup_test import tempo

F = FX.index("F")
PATTERNS = ("change", "tie", "fresh", "preset", "single", "zero")
COLUMNS = (
    "left",
    "right",
    "both",
    "flip",
    "blank",
    "left-change",
    "left-tie",
    "left-fresh",
    "left-zero",
    "left-legato",
    "left-note",
    "both-change",
    "both-fresh",
    "both-tie",
    "both-note",
)
KEYS = (1, 12, 25, 34, 37, 46, 57, 62, 70, 78, 85, 93, 97)
NB.manual_test.restype = ct.c_void_p


def bank():
    b = bytearray()
    for f in range(256):
        pts = np.arange(32)
        pts = ((pts * 3 + 2 * f) & 31) if f & 2 else ((pts + 3 * f) & 31)
        pts = pts // 2 if f & 1 else np.minimum(pts, 31 - pts)
        v = 16 * pts[::2] + pts[1::2]
        v[0] = f
        b.extend(v.astype("uint8").tobytes())
    return bytes(b)


BANK = bank()


def pattern(note, kind, step):
    cell = np.zeros((16, 4), dtype="uint8")
    cell[:, 1] = 255
    cell[0] = [note, 2, 0, 0]
    table = None
    if kind in COLUMNS:
        table = np.zeros((16, 6), np.uint8)
        col, _, kind = kind.partition("-")
        if col != "right":
            table[:, 2:4] = [F, step if col != "blank" else 0]
        if col in ("both", "right", "flip"):
            table[:, 4:6] = [F, 4 if col != "flip" else (-step) & 255]
        step = 1
    for i in range(1, 16):
        if kind in PATTERNS:
            cell[i, 2:] = [F, step if kind != "zero" else 0]
        if kind in ("fresh", "tie", "note", "legato"):
            cell[i, 0] = note
        if kind in ("fresh", "note"):
            cell[i, 1] = 2
        if kind == "preset":
            cell[i, 1] = 7 if i & 1 else 2
        if kind == "single" and i != 8:
            cell[i, 2:] = (0, 0)
        if kind == "offsets":
            cell[i, 2:] = [F, (step + i - 1) & 255]
    return cell, table


def cartridge(c, cell, table, g, start, span):
    r = c.reset([2])
    r[0x1090:0x1092] = [g, 0]
    r[0x30A9] = 0
    r[0x30A3] = start
    if table is not None:
        r[0x30A6] = 32
        for k, addr in enumerate([0x1690, 0x3480, 0x3680, 0x3880, 0x3A80, 0x3C80]):
            r[addr : addr + 16] = table[:, k].tolist()
    r[0x30F0:0x3100] = r[0x30A0:0x30B0]
    r[0x30F3] = (start + 4) & 255
    for k, addr in enumerate([0, 0x7000, 0x4000, 0x4FF0]):
        r[addr + 32 : addr + 48] = cell[:, k].tolist()
    r[0x6000:0x7000] = BANK
    a, b = c.play(8 + int(span / 730))
    trigger = timestamp(b, 2)
    ram = b[(b[:, 1] >= 48) & (b[:, 1] <= 63)]
    n = len(trigger)
    assert len(ram) >= 16 * n
    visits = trigger - trigger[0]
    ram = ram[: 16 * n]
    assert np.array_equal(ram[:, 1], np.tile(np.arange(48, 64), n))
    frames = ram[:, 2].astype("uint8").reshape(-1, 16)
    for row in frames:
        idx = 16 * int(row[0])
        assert bytes(row) == BANK[idx : idx + 16]
    good = visits < span
    src = a[trigger[0] : trigger[0] + span, 0].astype(float)
    return src, visits[good], frames[good, 0]


def firmware(model, note, count, cells, table, groove, bpm, start):
    ev = np.full(128, -1, dtype="int32")
    ptr = NB.manual_test(
        note,
        1 if model == "dmg" else 2,
        bpm,
        groove,
        start,
        count,
        BANK,
        cells.tobytes(),
        ct.c_void_p(ev.ctypes.data),
        None if table is None else table.tobytes(),
    )
    assert ptr
    s = np.frombuffer(ct.string_at(ptr, count * 8), dtype="<i4")[::2].astype(float) / 256
    return s, ev[ev >= 0].reshape(-1, 2)


def compare(c, note, kind, groove=1, bpm=128, start=0, step=1):
    cell, table = pattern(note, kind, step)
    # End midway between the fifteenth and sixteenth boundaries.
    # A fixed time in seconds can cut a two-column copy in half.
    period = (1834828 + (bpm + 1) // 2) // bpm

    def edge(row):
        interrupts = (row * groove + 1) * period // 2048 - period // 2048
        return interrupts * 5852 * 44100 / 2097152

    span = round((edge(14) + edge(15)) / 2)
    if c.model == "cgb" and bpm >= 180:
        span -= 71 if bpm < 224 else 61
    assert 2048 <= span < 120000
    x, visits, frames = cartridge(c, cell, table, groove, start, span)
    y, ev = firmware(c.model, note, len(x), cell, table, groove, bpm, start)
    assert np.array_equal(ev[:, 1], frames), (c.model, kind, note, bpm, frames, ev[:, 1])
    if kind in ("zero", "blank"):
        assert len(frames) == 1
        plain = pattern(note, "rest", 0)[0]
        flat, _ = firmware(c.model, note, len(x), plain, None, groove, bpm, start)
        assert np.array_equal(y, flat)
    d = np.abs(ev[:, 0] - visits)
    # Retain the first trigger in the timing report. For timbre, skip
    # the attack shared by otherwise dissimilar phrase rows.
    first = 2000 if table is None else 0
    x, y = x[first:], y[first:]
    return dict(
        note=note,
        kind=kind,
        groove=groove,
        bpm=bpm,
        start=start,
        step=step,
        raw=round(float(np.corrcoef(x, y)[0, 1]), 6),
        spectrum=metrics(x, y)["spectral_cosine"],
        writes=len(d),
        within_two=int(np.sum(d <= 2)),
        total_error=int(d.sum()),
        worst=int(d.max()),
    )


def stats(records):
    writes = sum(x["writes"] for x in records)
    return dict(
        trials=len(records),
        writes=writes,
        within_two=sum(x["within_two"] for x in records),
        mean_error_samples=round(sum(x["total_error"] for x in records) / writes, 5),
        max_error_samples=max(x["worst"] for x in records),
        mean_raw=round(float(np.mean([x["raw"] for x in records])), 6),
        mean_spectrum=round(float(np.mean([x["spectrum"] for x in records])), 6),
        worst_waveform=min(records, key=lambda x: x["raw"]),
        worst_timing=max(records, key=lambda x: x["worst"]),
    )


def suite(model):
    c = Cartridge(model)

    def group(names, keys, **kw):
        checks = {}
        all_rows = []
        for kind in names:
            tests = [compare(c, key, kind, **kw) for key in keys]
            checks[kind] = stats(tests)
            all_rows += tests
        return dict(summary=stats(all_rows), tests=checks)

    phrase = group(PATTERNS, range(1, 98))
    print("Phrase", phrase["summary"], flush=True)
    tables = group(COLUMNS, KEYS, start=2, step=2)
    print("Table", tables["summary"], flush=True)
    offsets = [compare(c, 46, "offsets", start=253, step=n) for n in range(0, 256, 14)]
    offsets = stats(offsets)
    print("F00..FF", offsets, flush=True)
    mixed = []
    for bpm in (128, 86, 152, 196, 240):
        if bpm != 128:
            tempo(c, bpm)
        g = 6 if bpm >= 100 else 3
        for kind in ("change", "tie", "fresh", "preset", "zero"):
            for key, h in [(11, 128), (32, 4), (62, 255), (93, 225), (96, 16)]:
                mixed.append(compare(c, key + int(bpm == 152), kind, g, bpm, 253, h))
    mixed = stats(mixed)
    print("Vary tempo and amount", mixed, flush=True)
    sweep = []
    for bpm in range(40, 296):
        tempo(c, bpm)
        for column in ("left", "both"):
            sample = compare(c, 46, column, 1, bpm, 2, 2)
            assert sample["writes"] == (16 if column == "left" else 31)
            sweep.append(sample)
    sweep = stats(sweep)
    print("Single and double table, every tempo", sweep, flush=True)
    return dict(
        model=model,
        reference_sha256=sha256(ROM.read_bytes()).hexdigest(),
        phrase=phrase,
        tables=tables,
        offsets=offsets,
        mixed=mixed,
        sweep=sweep,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=("dmg", "cgb"), required=True)
    ap.add_argument("--out", type=Path, required=True)
    opt = ap.parse_args()
    result = suite(opt.model)
    opt.out.write_text(json.dumps(result, indent=2) + "\n")
