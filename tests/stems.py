# SPDX-License-Identifier: MPL-2.0
"""Check timing, level and muted-lane behavior of every recorded channel."""

import argparse
import json
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def pcm(folder, name, channels):
    with wave.open(str(ROOT / "build" / folder / (name + ".wav"))) as f:
        assert f.getframerate() == 44100 and f.getsampwidth() == 2
        assert f.getnchannels() == channels
        data = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, channels).astype(np.int32)
        assert np.max(abs(data)) < 32767
        return data


def main(browser):
    capture = pcm("screens", "mix6", 6)
    raw = pcm("screens", "pre", 6)
    post = pcm("screens", "post", 6)
    assert np.array_equal(raw[:, 0], raw[:, 1])
    assert abs(raw[:, 3]).max() > 1000
    assert np.all(post[:, 3] == 0)
    assert min(abs(post[:, [2, 4, 5]]).max(0)) > 1000
    assert min(abs(capture).max(0)) > 1000
    result = dict(
        channels=["L", "R", "PU1", "PU2", "WAV", "NOI"],
        rate_hz=44100,
        muted_pu2_pre_peak=int(abs(raw[:, 3]).max()),
        muted_pu2_post_peak=int(abs(post[:, 3]).max()),
    )
    if browser:
        mix = pcm("browser", "four", 2)
        six = pcm("browser", "six", 6)
        assert len(six) == len(mix) == 338688
        assert np.array_equal(six[:, :2], mix)
        # Recording begins on the host's next 128-frame block. The scripted
        # PLAY lands on that same block with the pinned platform revision.
        stems = np.sum(capture[: len(six), 2:] != six[:, 2:], axis=0)
        assert not np.any(stems), stems
        result.update(
            samples_per_channel=len(mix),
            peaks=abs(six).max(0).tolist(),
            mismatched_vs_stereo=[0, 0],
            mismatched_vs_host_stems=stems.tolist(),
        )
        (ROOT / "docs/stems.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", action="store_true")
    main(not ap.parse_args().host)
