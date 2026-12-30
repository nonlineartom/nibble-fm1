# SPDX-License-Identifier: MPL-2.0
"""Replay instrument 40 on each FM-1 flash model and validate the saved word."""

import hashlib
import json
from pathlib import Path
import tempfile
import zlib
import numpy as np
from power import ROOT, IMAGE, FIRST, SECOND, LENGTH, HEADER
from usb import boot, OUT, MODELS

INPUT = ROOT / "build/word-keys"


def audio_test(board, browser, shot):
    # The keyboard scanner, USB connection and music tick are free-running.
    # Compare durations and band energies, allowing one tick of onset phase.
    def segment(x):
        target = round(44.1 * shot["start"])
        window = x[target - 9000 : target + round(44.1 * (shot["ms"] + 215))]
        activity = np.flatnonzero(np.abs(window) > 0.018 * np.abs(x).max())
        assert len(activity) > 800, (shot["label"], len(activity))
        start, end = activity[[0, -1]]
        assert start > 0 and end < len(window) - 700, (start, end, len(window))
        span = window[start : end + 1]
        spec = np.abs(np.fft.rfft(span, 65536)) ** 2
        hz = np.fft.rfftfreq(65536, 1 / 44100)
        bins = [0, 100, 200, 400, 600, 1000, 1600, 2200, 2900, 3700, 5000, 7500, 11000, 15000, 22100]
        bands = np.sqrt(np.histogram(hz, bins, weights=spec)[0])
        return int(len(span)), bands / np.linalg.norm(bands), int(start - 9000)

    nx, x, tx = segment(browser)
    ny, y, ty = segment(board)
    corr = float(x @ y)
    result = dict(
        sound=shot["label"],
        key=shot["k"],
        browser_frames=nx,
        board_frames=ny,
        band_similarity=round(corr, 6),
        onset_difference=int(ty - tx),
    )
    print(result, flush=True)
    assert abs(ny - nx) <= 882 and corr > 0.995, result
    if shot["label"] == "IH hold":
        assert ny > 30_000
    if shot["label"] == "ZZ":
        assert 3700 < ny < 5300
    return result


def align_usb(raw, ms):
    # USB starts only after enumeration. The emulator ends all
    # recordings at the requested shot time, on a USB packet boundary.
    stereo = raw.reshape(-1, 2).astype(float)
    pad = round(44.1 * ms) - len(stereo)
    assert 0 < pad < 44100
    return np.pad(stereo, ((pad, 0), (0, 0)))


def check(chip, info):
    (OUT / chip).mkdir(exist_ok=True, parents=True)
    browser = np.fromfile(INPUT / "output.f32", dtype="<f4").astype(float)
    with tempfile.TemporaryDirectory(dir=INPUT) as tmp:
        folder = Path(tmp)
        (folder / "work").mkdir()
        params, log, raw, _, _ = boot(folder, chip, "words", info["ms"], info["keys"], [], 2)
        assert "LEDs lit:" in log
        assert not params["underruns"] and not params["reconnects"]
        board = align_usb(raw, info["ms"])
        assert np.max(np.abs(board)) < 32767 and np.array_equal(board[:, 0], board[:, 1])
        clips = [audio_test(board[:, 0], browser, shot) for shot in info["shots"]]
        flash = (folder / "unit.bin").read_bytes()
        at = info["slot"]
        copies = []
        for bank in (FIRST, SECOND):
            if flash[bank : bank + 4] != b"FMF1":
                continue
            payload = flash[bank + HEADER : bank + HEADER + LENGTH]
            assert payload[:4] == b"NIB1"
            assert zlib.crc32(payload[8:]) == int.from_bytes(payload[4:8], "little")
            assert list(payload[at : at + 36]) == info["word"]
            copies.append(bank)
        assert copies
        # The next boot has a fresh CPU and only the unit's flash.
        keys = "98:pot:1023,820:e1:2,995:e6:62,1170:ENV,1345:ENV^,1520:FX,1695:FX^,1870:e6:2,2080:n4@110,2440:n4^"
        reload, log, raw, _, _ = boot(folder, chip, "word-reopen", 3020, keys, [], 2)
        # Use the isolated ZZ window from the original playback. Align
        # at the physical contact, leaving the simulated USB delay intact.
        saved = info["shots"][-1]
        start = round((saved["start"] - 2080) * 44.1)
        reopen = audio_test(align_usb(raw, 3020)[:, 0], browser[start:], {**saved, "start": 2080})
        assert "flash: 0 erases" in log
    return dict(
        model=chip,
        sha256=hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
        packets=params["packets"] + reload["packets"],
        underruns=params["underruns"] + reload["underruns"],
        clips=clips,
        slot=at,
        banks=copies,
        reopened=reopen,
    )


if __name__ == "__main__":
    data = json.loads((INPUT / "controls.json").read_text())
    results = [check(model, data) for model in MODELS]
    (ROOT / "docs/word-keys.json").write_text(json.dumps(results, indent=2) + "\n")
