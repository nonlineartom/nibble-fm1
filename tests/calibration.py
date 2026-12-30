# SPDX-License-Identifier: MPL-2.0
"""Verify the independent DMG and CGB runs on the panel and simulated USB."""

import base64
import hashlib
import json
from pathlib import Path
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "build/screens"
STEP = 70882
SIZE = 53161
LENGTH = STEP * 6 + SIZE
LANES = (0, 0, 1, 2, 3, 3, 3)


def capture(name):
    with wave.open(str(SHOTS / f"check-{name}.wav"), "rb") as src:
        assert src.getnchannels() == 6 and src.getsampwidth() == 2 and src.getframerate() == 44100
        return np.frombuffer(src.readframes(src.getnframes()), "<i2").reshape(-1, 6)


def aligned(raw):
    # The recorder opens on a USB block boundary. Find the first gate end
    # then insist every subsequent transition occurs on the scheduled sample.
    assert np.array_equal(raw[:, 0], raw[:, 1])
    on = np.flatnonzero(raw[:, 0])
    ends = on[np.r_[np.diff(on) > 2000, True]]
    assert len(ends) == 7 and np.all(np.diff(ends) == STEP), ends
    start = int(ends[0] + 1 - SIZE)
    assert start >= 0 and len(raw) >= start + LENGTH and not raw[:start].any()
    assert not raw[start + LENGTH :].any()
    x = raw[start : start + LENGTH]
    for i, lane in enumerate(LANES):
        burst = x[STEP * i : STEP * i + SIZE]
        assert burst[:, lane + 2].std() > 1000
        assert not np.delete(burst[:, 2:], lane, 1).any()
        assert not x[STEP * i + SIZE : STEP * (i + 1)].any()
    return start, x


def verify_host():
    zero = capture("zero")
    assert not zero[:, :2].any() and zero[:, 2].std() > 1000
    html = ROOT / "release/Compare.html"
    if html.is_file():
        data = html.read_text().split("const takes=", 1)[1]
        tones = json.JSONDecoder().raw_decode(data)[0]
    else:
        tones = None
    for k, name in enumerate(("dmg", "cgb")):
        start, x = aligned(capture(name))
        if tones:
            for i, lane in enumerate(LANES):
                t = tones[i + 1]
                if k:
                    t = t["alternates"][1]
                ref = np.frombuffer(base64.b64decode(t["data"][1]), "<i2").astype(float)
                # The scripted knob is at half travel. Its quadratic gain
                # is 1/4. Check every sample including initial transients.
                y = x[STEP * i : STEP * i + len(ref), 0].astype(float)
                assert np.max(abs(4 * y - ref)) <= 2, (name, i)
        print(name, "seven gates and all six channels passed. Start", start)


def verify_cpu(folder, chip):
    from usb import OUT, boot

    # The live performance check has already persisted six-channel POST.
    info = {}
    for name, key in (("dmg", 12), ("cgb", 26)):
        keys = (
            f"100:pot:1023,770:SEL,910:GLO,1060:GLO^,1210:GLO,1360:GLO^,1510:SEL^,1700:n{key}@96,1900:n{key}^"
        )
        stats, log, a, *_ = boot(folder, chip, "cal-" + name, 13100, keys, [], 6)
        assert stats["reconnects"] == 0 and "flash: 0 erases" in log
        sample = a.reshape(-1, 6)
        offset, x = aligned(sample)
        _, y = aligned(capture(name))
        mismatches = np.count_nonzero(x[:, 2:] != y[:, 2:], axis=0)
        assert not mismatches.any(), mismatches
        fits = []
        for i in range(7):
            window = slice(STEP * i, STEP * i + 44100)
            left = x[window, 0].astype(float)
            target = y[window, 0].astype(float)
            corr = float(np.corrcoef(left, target)[0, 1])
            assert corr > 0.99999
            fits.append(round(corr, 8))
        # This stereo WAV is a dry capture of the emulator's USB output
        # including initial silence. It can go straight into Add a recording.
        wav = OUT / chip / ("check-" + name + ".wav")
        with wave.open(str(wav), "wb") as f:
            f.setparams((2, 2, 44100, 0, "NONE", "NONE"))
            f.writeframes(sample[:, :2].astype("<i2").tobytes())
        info[name] = dict(
            start_sample=offset,
            length=LENGTH,
            step=STEP,
            gate=SIZE,
            stem_mismatches=mismatches.tolist(),
            active_stems_sha256=hashlib.sha256(
                b"".join(x[STEP * i : STEP * i + SIZE, 2:].astype("<i2").tobytes() for i in range(7))
            ).hexdigest(),
            stereo_correlation=fits,
            simulator_wav_sha256=hashlib.sha256(wav.read_bytes()).hexdigest(),
            usb=stats,
        )
    return info


if __name__ == "__main__":
    verify_host()
