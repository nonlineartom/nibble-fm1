# SPDX-License-Identifier: MPL-2.0
"""Exercise long WAV periods on a second bank and outside the five-tempo suite."""

from pathlib import Path
import argparse
import hashlib
import json
import numpy as np

from bench import Cartridge, ROM, run
from refresh_test import transfer, tempo, WINDOW
from wave_output import sound, summary, SETTLE

# One tick stresses the queue. The slower rates let it run dry.
SETTINGS = [
    (42, 1),
    (53, 2),
    (72, 1),
    (83, 5),
    (90, 1),
    (102, 3),
    (112, 1),
    (116, 1),
    (119, 2),
    (126, 1),
    (133, 7),
    (142, 1),
    (155, 1),
    (167, 3),
    (175, 1),
    (179, 1),
    (182, 4),
    (199, 1),
    (217, 1),
    (223, 2),
    (224, 1),
    (239, 1),
    (261, 6),
    (294, 1),
]


class DelayedStart(Cartridge):
    def play(self, frames):
        # The player can press START during any video frame. Vary this
        # delay without changing the elapsed time relative to the note.
        run("", self.delay)
        return super().play(frames)


def steps():
    # Moving from a staircase to a quarter-duty pulse. The high nibble
    # of FF30 identifies the frame, including after a skipped write.
    data = bytearray()
    for k in range(16):
        wave = [(i // 2 * (15 - k) + (15 if i < 8 else 0) * k + 7) // 15 for i in range(32)]
        data.extend(a * 16 + b for a, b in zip(wave[::2], wave[1::2]))
    return bytes(data)


def totals(cases):
    offsets = np.abs([value for c in cases for value in c["samples"]])
    return dict(
        signals=len(cases),
        paired=len(offsets),
        only_in_lsdj=sum(c["miss"] for c in cases),
        only_in_nibble=sum(c["extra"] for c in cases),
        mean_abs_samples=round(float(offsets.mean()), 3),
        median_abs_samples=float(np.median(offsets)),
        p95_abs_samples=round(float(np.percentile(offsets, 95)), 2),
        worst_abs_samples=int(offsets.max()),
        sound=summary([c["sound"] for c in cases]),
    )


def measure(model):
    cart = DelayedStart(model)
    bank = steps()
    groups = []
    cases = []
    for j, (bpm, rate) in enumerate(SETTINGS):
        tempo(cart, bpm)
        # Finish before the 96-tick empty phrase loops and retriggers.
        end = min(WINDOW, 90 * 110250 // bpm)
        for pitch in range(1, 13):
            cart.delay = 1 + (pitch * 5 + j * 7) % 19
            a, b, x, y = transfer(cart, model, pitch, rate, bpm, bank=bank)
            samples = [b[k] - v for k, v in a.items() if v < end and k in b]
            miss = sum(1 for k, v in a.items() if v < end and k not in b)
            extra = sum(1 for k, v in b.items() if v < end and k not in a)
            assert samples and len(x) >= end and len(y) >= end
            cases.append(dict(samples=samples, miss=miss, extra=extra, sound=sound(pitch, x[:end], y[:end])))
        group = dict(bpm=bpm, ticks_per_frame=rate, window=end, **totals(cases[-12:]))
        groups.append(group)
        print(
            model, bpm, rate, group["paired"], group["only_in_lsdj"], group["sound"]["mean_raw"], flush=True
        )
    return dict(
        model=model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        bank_sha256=hashlib.sha256(bank).hexdigest(),
        settle=SETTLE,
        sample_rate=44100,
        all=totals(cases),
        groups=groups,
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--model", choices=["dmg", "cgb"], required=True)
    arg.add_argument("--out", type=Path, required=True)
    opt = arg.parse_args()
    report = measure(opt.model)
    opt.out.write_text(json.dumps(report, indent=2) + "\n")
    print(opt.model, report["all"])
