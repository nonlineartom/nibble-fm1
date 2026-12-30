# SPDX-License-Identifier: MPL-2.0
"""Check power-on DAC levels and the first notes entering a running mix."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from bench import BUILD, ROM, Cartridge, backend, capture, run
from formats import NB, rows, synth
from motion import metrics
from save_boot_test import boot
from startup_test import tempo

NAMES = ["PU1", "PU2", "WAV", "NOI"]
REG = [0x14, 0x19, 0x1E, 0x23]


def strike(bus, ch):
    r = rows(bus, REG[ch])
    return int(r[r[:, 2] >= 128][0, 0])


def configure(data, ch, code, width, volume, delay):
    i = ch * 16
    data[i : i + 16] = bytes(16)
    data[i + delay] = code
    data[0x4000 + i : 0x4010 + i] = bytes(16)
    data[0x7000 + i : 0x7010 + i] = bytes([255]) * 16
    data[0x7000 + i + delay] = ch
    if ch == 2:
        data[0x30A1] = (data[0x30A1] & 0x9F) | 32
        data[0x6000:0x6010] = bytes([17 * width]) * 16
    else:
        data[0x3081 + i] = volume
        if ch < 2:
            data[0x3087 + i] = (width << 6) | 3


def cold(model, defaults):
    # A new emulator per test. Restoring a digital checkpoint alone
    # would leave charge from the preceding signal in the analog stage.
    image = (BUILD / "output.sav").read_bytes()
    tests = []
    for ch, width in [(0, 0), (0, 2), (1, 1), (1, 3), (2, 0), (2, 8), (2, 15), (3, 0)]:
        ram = boot(model, image)
        ram[0x3080:0x30C0] = defaults[0x3080:0x30C0]
        ram[0x1290:0x1294] = [ch if i == ch else 255 for i in range(4)]
        code = 21 if ch == 3 else 1
        configure(ram, ch, code, width, 240, 0)
        backend.gb_zero()
        run("t", 5)
        run("", 6)
        audio, bus = capture()
        at = strike(bus, ch)
        assert NB.onset(ch, code, width, 240, 1 if model == "dmg" else 2, -1, 0) == 0
        # The C probe has consumed the first output frame.
        x = audio[at + 1 : at + 97, 0].astype(float)
        y = synth(96)[:, 0].astype(float) / 256

        def pair(section, waves=(x, y)):
            return [round(float(np.mean(w[section])), 2) for w in waves]

        tests.append(
            {
                "lane": NAMES[ch],
                "duty_or_sample": width,
                "code": code,
                "early": pair(slice(7, 19)),
                "settled": pair(slice(44, 57)),
            }
        )
    return tests


def delayed(cart, ch, code, duty, volume, wait, other):
    # Keep a different lane playing so that the initial mixer charge
    # has decayed before we listen. Solo the output after synthesis.
    d = cart.reset([ch, other])
    backend.gb_solo(ch)
    d[0x1090:0x1092] = [3, 0]
    d[other * 16] = 32
    configure(d, ch, code, duty, volume, wait)
    a, b = cart.play(18)
    pos = strike(b, ch)
    lag = pos - strike(b, other)
    frame = NB.onset(ch, code, duty, volume, 1 if cart.model == "dmg" else 2, other, wait)
    assert frame > 0
    x = a[pos + 1 : pos + 3072, 0].astype(float)
    y = synth(3071)[:, 0].astype(float) / 256
    assert len(x) == len(y) and min(x.std(), y.std()) > 1
    m = metrics(x, y)
    return {
        "lane": NAMES[ch],
        "other": NAMES[other],
        "code": code,
        "duty": duty,
        "volume": volume,
        "rows": wait,
        "samples_from_first_lane": [lag, frame],
        "db": m["level_difference_db"],
        "raw": round(float(np.corrcoef(x, y)[0, 1]), 6),
        "fixed": round(float(np.corrcoef(x[1:], y[:-1])[0, 1]), 6),
        "spectrum": m["spectral_cosine"],
        "error_rms": round(float(np.mean((x[:1024] - y[:1024]) ** 2) ** 0.5), 3),
    }


def study(model):
    cart = Cartridge(model)
    tempo(cart, 128)
    trials = []
    for ch in (0, 1, 3):
        for other in (2, 1 - ch if ch < 2 else 0):
            notes = (
                (1, 13, 21, 34, 45, 65, 83)
                if ch < 2
                else (21, 26, 33, 38, 45, 50, 56, 59, 65, 75, 90, 101, 108, 115, 120)
            )
            for i, code in enumerate(notes):
                for width in range(4) if ch < 2 else [0]:
                    for volume in (112, 240):
                        trials.append(delayed(cart, ch, code, width, volume, 1 + (i + width) % 3, other))
    backend.gb_solo(-1)
    summary = {}
    for name in ("pulse", "noise"):
        group = [t for t in trials if (t["lane"] == "NOI") == (name == "noise")]
        level = np.abs([t["db"] for t in group])
        delta = [b - a for a, b in (t["samples_from_first_lane"] for t in group)]
        averages = {
            k: round(float(np.mean([t[k] for t in group])), 6)
            for k in ("raw", "fixed", "spectrum", "error_rms")
        }
        summary[name] = dict(
            cases=len(group),
            mean_abs_db=round(float(level.mean()), 5),
            worst_abs_db=float(level.max()),
            earliest=min(delta),
            latest=max(delta),
            **averages,
        )
        print(name, summary[name], flush=True)
    initial = cold(model, cart.defaults)
    print(model, initial, flush=True)
    return {
        "model": model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "cold": initial,
        "summary": summary,
        "trials": trials,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    data = study(args.model)
    args.out.write_text(json.dumps(data, indent=2) + "\n")
    for sample in data["cold"]:
        for key in ("early", "settled"):
            a, b = sample[key]
            assert abs(a - b) < 200, (sample, key)
    for stats in data["summary"].values():
        assert stats["mean_abs_db"] < 0.08 and stats["worst_abs_db"] < 0.3
        assert stats["spectrum"] > 0.99
