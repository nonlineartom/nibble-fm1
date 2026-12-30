# SPDX-License-Identifier: MPL-2.0
"""Per-row measurements for the editable 64-row test exercise."""

import ctypes as ct
import hashlib
from zlib import crc32

import numpy as np

from bench import BUILD
from formats import FX, NB, periods, rows, synth

CHANNELS = ("PU1", "PU2", "WAV", "NOI")
HI = (0x14, 0x19, 0x1E, 0x23)


def project(model):
    p = bytearray((BUILD / "output.nib").read_bytes())
    p[48] = 2 if model == "cgb" else 1
    p[4:8] = crc32(p[8:]).to_bytes(4, "little")
    return bytes(p)


def cell(p, i, ch):
    chain = p[64 + 4 * (i // 32) + ch]
    phrase = p[1120 + chain * 32 + 2 * ((i // 16) & 1)]
    j = 5216 + phrase * 64 + 4 * (i % 16)
    code, ins, fx, arg = p[j : j + 4]
    note = ct.create_string_buffer(4)
    if code:
        NB.nb_note_label(note, code, (0, 0, 1, 3)[ch])
    return {
        "phrase": phrase,
        "note": note.value.decode(),
        "instrument": None if ins == 255 else ins,
        "command": f"{FX[fx]}{arg:02X}" if fx else "",
    }


def summarize(gaps):
    return {
        "notes": len(gaps),
        "mean_absolute_samples": round(float(np.mean(np.abs(gaps))), 5),
        "worst_samples": int(max(abs(t) for t in gaps)),
    }


def event_log(bus, start, model):
    # Only the standard Bit Test. In this project all 104 notes have
    # explicit instruments. The four channels share a six-tick groove.
    p = project(model)
    assert NB.play_export(p, len(p))
    synth(1)
    b = bus.astype(np.int64)
    b[:, 0] -= start
    triggers = [b[(b[:, 1] == addr) & (b[:, 2] >= 128), 0] for addr in HI]
    regs = [periods(b, ch) for ch in range(3)] + [rows(b, 0x22)[:, [0, 2]]]
    listing = []
    errors = [[] for _ in range(4)]
    at = 0
    for i in range(64):
        if i:
            step = NB.until_row()
            assert 4800 < step < 5700
            at += step
        entries = []
        for ch in range(4):
            item = cell(p, i, ch)
            entries.append(item)
            if not item["note"]:
                continue
            near = triggers[ch][abs(triggers[ch] - at) < 265]
            assert 1 <= len(near) <= 2, (model, i, ch, near)
            lag = NB.strike_delay(ch)
            assert abs(lag) < 265, (model, i, ch, lag)
            delta = int(near[-1]) - at - lag
            errors[ch].append(delta)
            # Read after tuning. Register 0x22 contains the noise
            # polynomial setting and the other three contain timers.
            r = regs[ch]
            around = r[(r[:, 0] >= at - 200) & (r[:, 0] < at + 265)]
            assert len(around)
            first = int(around[-1, 1])
            second = NB.observed(ch)
            assert first == second, (model, i, ch, first, second)
            item.update(
                tracker_start=int(near[-1]),
                scheduled_start=at + lag,
                writes=len(near),
                tracker_value=first,
                nibble_value=second,
            )
        listing.append({"grid": at, "cells": entries})
    summary = {k: summarize(group) for k, group in zip(CHANNELS, errors)}
    assert sum(v["notes"] for v in summary.values()) == 104
    return {
        "model": model,
        "project_sha256": hashlib.sha256(p).hexdigest(),
        "summary": summary,
        "rows": listing,
    }
