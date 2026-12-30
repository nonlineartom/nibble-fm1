# SPDX-License-Identifier: MPL-2.0
"""Additional listening comparisons for single-note modulation tests."""

import numpy as np
from formats import NB, case, rows, synth

# Isolated tones. Only one command or wave progression per test.
EXERCISES = [
    (
        "Pitch sweep",
        "PU1",
        "S19",
        "A rising hardware sweep. Each register step shortens the pulse period.",
        dict(ch=0, code=25, duty=2, fx="S", param=0x19),
    ),
    (
        "Vibrato",
        "PU2",
        "V16",
        "A triangular pitch wobble at FAST speed on the second pulse. Listen for the turning points.",
        dict(ch=1, code=34, duty=1, fx="V", param=0x16),
    ),
    (
        "Wave morph",
        "WAV",
        "LOOP 1",
        "A3 swaps between sixteen frames from triangle to square. The frame number advances once per tick.",
        dict(ch=2, code=34),
    ),
    (
        "Noise ramp",
        "NOI",
        "P04",
        "A climb from long to short noise, one step per tick. The change of register width makes the last part pitched.",
        dict(ch=3, code=25, fx="P", param=4),
    ),
]
SIZE = 1024
HOP = 256


def spectrum(x):
    frames = np.lib.stride_tricks.sliding_window_view(x, SIZE)[::HOP]
    # Remove DC per window so that a DC offset cannot dominate a comparison.
    centered = frames - frames.mean(axis=1, keepdims=True)
    return np.abs(np.fft.rfft(centered * np.hanning(SIZE), axis=1))[:, 1:]


def metrics(x, y):
    f, g = spectrum(x), spectrum(y)
    cosine = (f * g).sum(axis=1) / np.maximum(1e-8, np.linalg.norm(f, axis=1) * np.linalg.norm(g, axis=1))
    # Compare the concatenated magnitude vectors. Weighting by spectral
    # energy keeps near-silent windows from dominating the result.
    score = float(np.sum(f * g) / np.sqrt(np.sum(f * f) * np.sum(g * g)))
    return dict(
        spectral_cosine=round(score, 6),
        windows=len(f),
        mean_per_window_cosine=round(float(np.mean(cosine)), 6),
        p05_per_window_cosine=round(float(np.percentile(cosine, 5)), 6),
        level_difference_db=round(float(20 * np.log10(y.std() / x.std())), 4),
        peak_a=int(max(abs(x))),
        peak_b=int(max(abs(y))),
        dominant_bin_matches=int(np.sum(f.argmax(axis=1) == g.argmax(axis=1))),
    )


def lockup(model, safe=0):
    """One identical short-noise input, recorded separately for two APU revisions."""
    name = "Short " + model.upper()
    if model == "dmg":
        desc = (
            "On DMG-B both noise registers lock and the sound dies away around 0.45 s. "
            "Compare Short CGB to hear this same C37 test with a later chip."
        )
    else:
        desc = (
            "On CGB-E both voices continue. The note and C37 command are the same "
            "as in Short DMG. Only the emulated chip and Nibble clock profile change."
        )
    if safe:
        name += " SAFE"
        desc = (
            "SAFE restarts the noise generator when the pitch changes. Both voices keep playing. "
            "On NOI, open ENV and set PITCH with K2 on the first row."
        )
    return (name, "NOI", "C37", desc, dict(ch=3, code=106, fx="C", param=0x37, safe=safe))


def exercises(cart, model, tests=None):
    from refresh_test import transfer

    for name, lane, tag, desc, setup in EXERCISES if tests is None else tests:
        ch = setup["ch"]
        if ch == 2:
            _, _, x, y = transfer(cart, model, setup["code"], 1)
        else:
            a, b = case(cart, frames=75, **setup)
            if "safe" not in setup:
                NB.player_model(1 if model == "dmg" else 2, 0)
            regs = rows(b, (0x14, 0x19, 0x1E, 0x23)[ch])
            start = int(regs[regs[:, 2] >= 128][0, 0])
            x = a[start : start + 44100, 0].astype(float)
            y = synth(44100)[:, 0].astype(float) / 256
        x = x[:44100]
        y = y[:44100]
        assert len(x) == len(y) == 44100
        yield name, lane, tag, desc, x, y, metrics(x, y)
