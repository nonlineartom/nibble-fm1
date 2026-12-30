# SPDX-License-Identifier: MPL-2.0
"""Independent onset alignment for WAV key auditions and the top-octave probe."""

from pathlib import Path
import json
import numpy as np
from hashlib import sha256


def digest(x):
    return sha256(x.astype("<i2").tobytes()).hexdigest()


BASE = Path(__file__).resolve().parents[2] / "build/wave-keys"
SLOT = 66150  # 1.5 s per animated bank
LEAD = 1323  # 30 ms before the contact
KEEP = 61740  # the 1.28 s hold and 120 ms release
STEP = 1764  # 40 ms per frame at 125 BPM, speed 2
WINDOW = 1024
HIGH = 4096  # evaluate the middle of a short C9 contact
ORDER = list(range(16)) + list(range(14, -1, -1)) + [1]


def contacts(model):
    folder = BASE / model
    events = json.loads((folder / "controls.json").read_text())
    web = np.fromfile(folder / "output.f32", dtype="<f4").astype(float)
    assert np.max(abs(web)) < 1
    assert len(events["shots"]) == len(events["high"]) == 16
    return events, np.rint(web * 32768).astype("<i2")


def arrange(signals):
    assert len(signals) == 16
    y = np.zeros((16, SLOT), dtype="<i2")
    for i, s in enumerate(signals):
        assert len(s) == KEEP and np.std(s[:STEP]) > 200
        assert np.max(abs(s[-900:])) < 30, (i, np.max(abs(s[-900:])))
        y[i, LEAD : LEAD + KEEP] = s
    return y.ravel()


def extract(audio, events):
    # USB streaming starts later than reset. Calibrate that offset just once.
    # Use no correlation or time stretching. Retain the unmodified left channel.
    gate = np.max(abs(audio)) * 0.005
    first = int(np.flatnonzero(abs(audio) > gate)[0])

    def locate(s):
        j = first + round((s["down"] - events["shots"][0]["down"]) * 44.1) - 2000
        assert j > 0
        at = int(j + np.flatnonzero(abs(audio[j : j + 4000]) > gate)[0])
        assert at > j + 300 and np.max(abs(audio[j : j + 300])) <= gate
        # Remove the measured FIR pre-roll of this particular waveform, using
        # a direct sample-zero key press, never a fit to the reference.
        edge = at - 200 + int(np.flatnonzero(audio[at - 200 : at + 10])[0])
        assert 0 <= at - edge <= 24 and 0 < s["silence"] < 32
        return edge - s["silence"]

    times = [locate(s) for s in events["shots"]]
    high = [locate(s) for s in events["high"]]
    x = arrange([audio[t : t + KEEP] for t in times])
    y = np.array([audio[t + 512 : t + 512 + HIGH] for t in high], dtype="<i2")
    return x, times, y, high


def scores(a, b):
    # Thirty-two unshifted windows, one per nominal ROM update. A discrepancy
    # in the timing of a timbre change therefore affects the score.
    n = (STEP - WINDOW) // 2

    def windows(s):
        z = s.reshape(16, SLOT)[:, LEAD : LEAD + 32 * STEP].reshape(16, 32, STEP)
        return z[:, :, n : n + WINDOW].astype(float)

    def bands(z):
        return abs(np.fft.rfft((z - z.mean(2, keepdims=True)) * np.hanning(WINDOW), 2048, axis=2))

    x, y = windows(a), windows(b)
    p, q = bands(x), bands(y)
    by_frame = (p * q).sum(2) / np.sqrt((p * p).sum(2) * (q * q).sum(2))
    per = by_frame.mean(1)
    db = 20 * np.log10(y.std((1, 2)) / x.std((1, 2)))
    assert np.all(np.isfinite(db)) and np.all(np.isfinite(per))
    xx = a.reshape(16, SLOT)[:, LEAD : LEAD + 32 * STEP].astype(float)
    yy = b.reshape(16, SLOT)[:, LEAD : LEAD + 32 * STEP].astype(float)
    xx -= xx.mean(1, keepdims=True)
    yy -= yy.mean(1, keepdims=True)
    raw = (xx * yy).sum(1) / np.sqrt((xx * xx).sum(1) * (yy * yy).sum(1))
    return dict(
        raw=raw.round(7).tolist(),
        raw_mean=round(float(raw.mean()), 7),
        cosine=per.round(7).tolist(),
        change_db=db.round(5).tolist(),
        frame_scores=by_frame.round(6).tolist(),
        score=round(float(per.mean()), 7),
        minimum=round(float(per.min()), 7),
        weakest_frame=round(float(by_frame.min()), 7),
        db=round(float(20 * np.log10(b.std() / a.std())), 5),
        mean_abs_db=round(float(abs(db).mean()), 5),
    )


def treble(s):
    assert s.shape == (16, HIGH)
    f = abs(np.fft.rfft(s * np.hanning(HIGH), 131072, axis=1))
    hz = np.argmax(f, axis=1) * 44100 / 131072
    assert np.max(abs(hz - 8192)) < 0.17, hz
    return dict(pitch_hz=hz.round(5).tolist(), level=s.std(1).round(3).tolist(), sha256=digest(s))
