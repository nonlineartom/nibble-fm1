# SPDX-License-Identifier: MPL-2.0
"""Compare Nibble with published DMG-01 pulse and noise calibration signals.

Only fetch the bare bench signals if --fetch is passed. Never include the
recordings in firmware, the simulator, the report or any distributed archive.
"""

import argparse
import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path
import numpy as np
from bench import CACHE, BUILD
from formats import NB, synth

REPO = "https://github.com/not-chciken/gb-square-test"
REV = "076f9200977b6c8dd96a432de758278fced79da1"
RATE = 44100
# Register settings from the tester's preset descriptions, NR10 through NR14.
CASES = {
    1: (
        "steady pulse",
        [0, 128, 240, 215, 70],
        "bcc4d9b8eaad8ce09c27624bd38f9ab44841cc45d75fb4fcd4b2dc766e179c77",
    ),
    2: (
        "narrow pulse with rising volume",
        [0, 0, 0x19, 215, 70],
        "caa22c10187a2736c89f9ed81954b9a743725c45d989c3d0d32802e33f62ba8c",
    ),
    5: (
        "upward sweep",
        [0x27, 64, 243, 56, 4],
        "025879b1d8dc494ff7f1eb95d32581d0ba576b1e7e041227e2e218d2ac434da5",
    ),
    6: (
        "downward sweep",
        [0x2F, 64, 243, 255, 7],
        "8cf0cae3f48a3269adf15ae1094ccfe88cafeb72412da5f0bad589d30e18903e",
    ),
}

NOISE_REPO = "https://github.com/not-chciken/gb-noise-test"
NOISE_REV = "a783953a049a78835e7fe7caf4d7c1558e3afe0a"
# NR41..NR44. All three exercise 15-bit mode.
NOISE = {
    5: (
        "fast rising noise",
        [1, 9, 1, 64],
        "59a3e1c6b5f9bff635839e47f05f012d050c70199f1256a5c5a9b706fd67dabf",
    ),
    7: (
        "medium falling noise",
        [1, 243, 83, 0],
        "023403a98b320de8619b6c14a1836bce1d213eb8f4b8a3124b8ada7ed7107ea9",
    ),
    8: (
        "slow falling noise",
        [1, 245, 129, 0],
        "ec8a726a4979634a3124779501dd0e5140631b2e79ebafb88b8e110b5d6dfb31",
    ),
}


def capture(directory, n, sha, fetch, repository=REPO, revision=REV):
    path = directory / f"preset{n}.flac"
    if fetch and not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        raw = repository.replace("github.com", "raw.githubusercontent.com")
        url = f"{raw}/{revision}/readme_assets/{path.name}"
        with urllib.request.urlopen(url, timeout=40) as r:
            blob = r.read(150000)
        if hashlib.sha256(blob).hexdigest() != sha:
            raise ValueError("Unexpected calibration signal")
        path.write_bytes(blob)
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Unexpected calibration signal in {path}")
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.check_output(cmd), "<f4").astype(float)


def attack(z):
    return z[np.flatnonzero(np.abs(z) > np.max(np.abs(z)) * 0.04)[0] :]


def peak(z):
    # Fit the three bins around the strongest Hann-windowed component.
    n = 65536
    spectrum = abs(np.fft.rfft((z - z.mean()) * np.hanning(len(z)), n=n))
    low, high = int(80 * n / RATE), int(4500 * n / RATE)
    k = spectrum[low:high].argmax() + low
    a, b, c = spectrum[k - 1 : k + 2]
    return (k + (a - c) * 0.5 / (a - 2 * b + c)) * RATE / n


def pulse(x, y):
    start, end = 1800, 9800
    u, v = x[start:end], y[start:end]
    # Align by no more than half a cycle. No phase warping or correction.
    scores = [np.corrcoef(u, y[start + s : end + s])[0, 1] for s in range(-51, 52)]

    def profile(z):
        bits = np.std(z[:11000].reshape(-1, 500), axis=1)[1:-1]
        return bits / bits.max()

    return {
        "frequency_hz": [round(float(peak(z)), 4) for z in [u, v]],
        "negative_fraction": [round(float((z < z.mean()).mean()), 5) for z in [u, v]],
        "alignment_samples": int(np.argmax(scores)) - 51,
        "correlation": round(float(max(scores)), 6),
        "normalized_level_mean_error": round(float(np.abs(profile(x) - profile(y)).mean()), 4),
    }


def sweep(x, y):
    times = np.arange(80, 531, 25)

    def trajectory(z):
        return np.array([peak(z[t - 670 : t + 670]) for t in (times * 44.1).astype(int)])

    a, b = trajectory(x), trajectory(y)
    error = np.abs((b / a - 1) * 100)
    return {
        "times_ms": times.tolist(),
        "frequency_hz": [a.round(2).tolist(), b.round(2).tolist()],
        "median_relative_error_pct": round(float(np.median(error)), 3),
        "worst_relative_error_pct": round(float(error.max()), 3),
    }


def noise(x, y):
    # Include the entire attack, release, and recording background. Account
    # for the leading silence once for the complete take, with no stretching.
    x = x - x.mean()
    y = y - y.mean()
    n = 1 << (len(x) + len(y) - 1).bit_length()
    # The external ADC did not share a clock with this renderer. Retain
    # the integer result and also resolve a single fractional delay to
    # 1/16 of a sample. No change of speed or gain anywhere in the take.
    power = np.sqrt(np.dot(x, x) * np.dot(y, y))
    cross = np.fft.rfft(x, n) * np.fft.rfft(y, n).conj()
    cross[-1] *= 0.5
    ac = np.fft.irfft(cross, n * 16) * (16 / power)
    lags = ac[: (RATE // 4) * 16]
    coarse = lags[::16]
    return dict(
        alignment_samples=int(lags.argmax()) / 16,
        full_correlation=round(float(lags.max()), 6),
        integer_samples=int(coarse.argmax()),
        integer_correlation=round(float(coarse.max()), 6),
    )


def analyse(directory, fetch):
    report = {
        "source": REPO + "/tree/" + REV,
        "sample_rate": RATE,
        "order": ["DMG-01 recording", "Nibble"],
        "pulse_window_samples": [1800, 9800],
        "sweep_window_samples": 1340,
        "cases": [],
    }
    for n, (label, regs, sha) in CASES.items():
        x = attack(capture(directory, n, sha, fetch))
        NB.calibration(*regs)
        y = attack(synth(RATE)[:, 0].astype(float))
        stats = {"name": label, "nr10_to_nr14": regs, "preset": n, "sha256": sha}
        if n < 3:
            stats.update(pulse(x, y))
            a, b = stats["frequency_hz"]
            assert abs(a - b) < 0.2 and stats["correlation"] > 0.97
            assert stats["normalized_level_mean_error"] < 0.10
        else:
            stats.update(sweep(x, y))
            assert stats["median_relative_error_pct"] < 1.1
            assert stats["worst_relative_error_pct"] < 2
        print(
            label,
            {
                k: v
                for k, v in stats.items()
                if k not in ["times_ms", "sha256", "nr10_to_nr14", "name", "frequency_hz"]
            },
        )
        report["cases"].append(stats)
    report["noise_source"] = NOISE_REPO + "/tree/" + NOISE_REV
    report["noise"] = []
    for n, (label, regs, sha) in NOISE.items():
        x = capture(directory.parent / "dmgnoise", n, sha, fetch, NOISE_REPO, NOISE_REV)
        NB.noise_calibration(*regs)
        y = synth(63000)[:, 0].astype(float)
        stats = noise(x, y)
        print(label, stats)
        assert stats["full_correlation"] > (0.89 if n == 5 else 0.96)
        report["noise"].append({"name": label, "nr41_to_nr44": regs, "preset": n, "sha256": sha, **stats})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--directory", type=Path, default=CACHE / "ref/dmgaudio")
    parser.add_argument("--out", type=Path, default=BUILD / "physical.json")
    opt = parser.parse_args()
    opt.out.write_text(json.dumps(analyse(opt.directory, opt.fetch), indent=2) + "\n")
