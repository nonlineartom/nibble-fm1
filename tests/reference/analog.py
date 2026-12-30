# SPDX-License-Identifier: MPL-2.0
"""Compare one low pulse from Nibble against four published single-period plots.

These are image measurements, never raw audio. No music or third-party recordings
are downloaded by this script. A firmware render supplies every comparison signal.
"""

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

from bench import CACHE
from formats import NB, synth

SOURCE = "https://psgcabal.github.io/gbsoundcomparison/"
PLOTS = [
    ("DMG-CPU-06", "wf_dmg.png", "c569641d48901291a6387e23b546f4570abaa98bac96f4479895ae334f0902cd"),
    ("MGB-LCPU-02", "wf_pocket.png", "77f7c54f1fa88395f2f5fef1b1d7ead78004d95603dec196658e161d358c04e3"),
    ("CGB-CPU-03", "wf_gbc.png", "471cce35c3340260424a7e0518d59af63f80d5cf8114bb5494c6ad02edbeac11"),
    ("CGB-CPU-02", "wf_cgb%5B02%5D.png", "02f7ad7f707f0c2449f735b9020949e8b7e473403935f0a874c8e654a6c5d58f"),
]
AMPS = ("DMG", "Pocket", "Color")
RATE = 44100
DIVISOR = 2004
WIDTH = 337
EDGE = 6


def low_pulse(index):
    # Lowest pulse note at 50% duty, held at volume A. On 9.4.2 this is
    # the A0 envelope, which writes A8 to NR12. Never read a music file.
    NB.prepare(0, 1, 2, 0xA0, 0, 0, 1)
    NB.player_model(1, 0)
    NB.output_profile(index)
    signal = synth(RATE)[:, 0].astype(float) / 256
    assert NB.probe(1) == DIVISOR and NB.probe(6) == 10
    return signal


def read_plot(folder, name, url, digest, fetch):
    path = folder / (name + ".png")
    if not path.is_file() and fetch:
        with urllib.request.urlopen(url, timeout=30) as req:
            image = req.read(75000)
        if hashlib.sha256(image).hexdigest() != digest:
            raise ValueError("Unexpected waveform image for " + name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(image)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Wrong hash on " + name)
    with Image.open(path) as image:
        assert image.size == (WIDTH, 143) and image.mode == "RGB"
        rgb = np.asarray(image).astype(int)
    # Trace the center of the blue line in each column. The two halves
    # have opposite polarity so the subtraction cancels the plot offset.
    ink = rgb[:, :, 2] > rgb[:, :, 0] + 32
    assert np.all(ink.any(axis=0))
    y = -np.array([np.flatnonzero(column).mean() for column in ink.T])
    half = WIDTH // 2
    return (y[EDGE : half - EDGE] - y[half + EDGE : 2 * half - EDGE]) / 2


def envelope(signal):
    # One rising edge, the known oscillator frequency and 36 cycles.
    # No curve fitting of the phase or frequency to the target plot.
    start = 6000 + np.argmax(np.diff(signal[6000:6900])) + 0.5
    period = RATE * DIVISOR / 131072
    col = np.arange(EDGE, WIDTH // 2 - EDGE)
    t = np.arange(36)[:, None] + (col - 1) / WIDTH
    a = np.interp(start + t * period, np.arange(len(signal)), signal)
    b = np.interp(start + (t + 0.5) * period, np.arange(len(signal)), signal)
    return (a - b).mean(axis=0) / 2


def error(x, y):
    gain = (x @ y) / (y @ y)
    return round(float(100 * np.linalg.norm(x - gain * y) / np.linalg.norm(x)), 3)


def compare(folder, fetch):
    outputs = {name: envelope(low_pulse(i)) for i, name in enumerate(AMPS)}
    out = []
    for device, file, digest in PLOTS:
        url = SOURCE + "aquellexws/img/" + file
        x = read_plot(folder, device, url, digest, fetch)
        scores = {name: error(x, y) for name, y in outputs.items()}
        print(device, scores)
        out.append(
            dict(
                unit=device,
                source=url,
                sha256=digest,
                relative_error_pct=scores,
                use="additional comparison"
                if device.endswith("-02") and device.startswith("CGB")
                else "calibration",
            )
        )
    for i, bound in enumerate((4, 5, 6, 55)):
        assert out[i]["relative_error_pct"][AMPS[min(2, i)]] < bound
    return dict(
        source=SOURCE,
        rate_hz=RATE,
        divisor=DIVISOR,
        frequency_hz=131072 / DIVISOR,
        image_columns=WIDTH,
        edge_columns_excluded=EDGE,
        samples_per_half=WIDTH // 2 - 2 * EDGE,
        firmware_cycles=36,
        measurement="relative RMS error of the half-cycle trace, gain adjusted",
        cases=out,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--directory", type=Path, default=CACHE / "ref/low-pulse")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.write_text(json.dumps(compare(args.directory, args.fetch), indent=2, allow_nan=False) + "\n")
