# SPDX-License-Identifier: MPL-2.0
"""Time NR14/NR24/NR34/NR44 from isolated R8x commands in LSDj 9.4.2."""

import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from bench import Cartridge, ROM, ROOT, backend
from formats import case, rows

sys.path.insert(0, str(ROOT / "tools"))
from resync_table import WINDOW, ENDS, CENTERS, digest, encode, inputs, header


def interrupts(bus, ch):
    t = rows(bus, 0x14 + ch * 5)
    samples = t[t[:, 2] >= 128, 0].astype(np.int64)
    raw = np.zeros(4096, dtype=np.uint8)
    n = backend.gb_nr4_times(ch, ct.c_void_p(raw.ctypes.data), raw.size)
    assert n == len(samples) and n > 0
    # The sound callback tells us which 44.1 kHz sample. One low byte
    # of the 2 MHz divider disambiguates the position within it.
    phase = raw[:n].astype(np.int64)
    clock = ((samples - samples[0]) * 2097152 + 22050) // 44100
    correction = (phase - phase[0] - clock + 128) % 256 - 128
    assert np.max(abs(correction)) <= 50
    return clock + correction


def measure(model):
    cart = Cartridge(model)
    rows = []
    for ch, note in inputs(model):
        result = []
        for rate in range(1, 16):
            _, bus = case(cart, ch=ch, code=note, fx="R", param=127 + rate, frames=74)
            times = interrupts(bus, ch)
            n = WINDOW // rate
            assert len(times) > n
            # Remove the ideal 358.365 Hz clock. Only write latencies
            # in machine cycles are retained. No audio or register data.
            delta = times[1 : n + 1] - 5852 * rate * np.arange(1, n + 1)
            if model == "dmg":
                assert not (delta % 2).any()
                delta //= 2
            result.extend(delta.tolist())
        assert len(result) == ENDS[-1]
        rows.append(result)
    raw = encode(model, rows)
    print(model, len(raw), "profiles", len(raw) * len(raw[0]), "write times", digest(raw), flush=True)
    return dict(
        model=model,
        reference_sha256=sha256(ROM.read_bytes()).hexdigest(),
        signals=inputs(model),
        interrupts=WINDOW,
        centers=list(CENTERS),
        latencies=raw,
        table_sha256=digest(raw),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("dmg", "cgb"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--header", action="store_true")
    options = parser.parse_args()
    if options.header:
        target = ROOT / "fm1/resync_times.h"
        target.write_text(
            header(*(json.loads((ROOT / f"docs/resync-timing-{m}.json").read_text()) for m in ("dmg", "cgb")))
        )
    elif options.model and options.out:
        options.out.write_text(json.dumps(measure(options.model), separators=(",", ":")) + "\n")
    else:
        parser.error("Use --model and --out to measure, or --header to regenerate from both measurements.")
