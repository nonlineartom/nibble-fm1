# SPDX-License-Identifier: MPL-2.0
"""Make a Txx command and one-tick groove in genuine LSDj. Compare actual
trigger times with a run of the firmware for every supported tempo."""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from bench import BUILD, Cartridge, ROM
from formats import FAST, NB, synth


def intervals(cart, bpm, groove=1, frames=108):
    ram = cart.reset()
    ram[0:16] = [34] * 16
    ram[0x7000:0x7010] = [0] * 16
    ram[0x1090:0x1092] = [groove, 0]
    ram[0x4000] = 16
    ram[0x4FF0] = bpm & 255
    _, events = cart.play(frames)
    select = (events[:, 1] == 0x14) & ((events[:, 2] & 128) != 0)
    return np.diff(events[select, 0].astype(np.int64))


def firmware(bpm, count, groove=1, grid=True):
    NB.prepare(0, 34, 2, 240, 16, bpm & 255, 1)
    NB.nb_timer_mode(int(grid), groove)
    synth(1)
    times = np.array([NB.until_row() for _ in range(count)])
    assert np.all(times > 0)
    return times


def analyse(cart, model, frames):
    discrepancies = []
    stats = {
        "model": model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "bpm_range": [40, 295],
        "initial_bpm": 128,
        "video_frames_per_setting": frames,
        "fast_period_at_44100": FAST,
        "intervals": 0,
        "matched_grid": 0,
        "max_error_samples": 0,
    }
    for bpm in range(40, 296):
        ref = intervals(cart, bpm, 1, frames)
        assert len(ref) >= 8
        ours = firmware(bpm, len(ref))
        difference = np.rint(ours / FAST) - np.rint(ref / FAST)
        stats["intervals"] += len(ref)
        stats["matched_grid"] += int(np.sum(difference == 0))
        stats["max_error_samples"] = max(stats["max_error_samples"], int(np.abs(ours - ref).max()))
        if np.any(difference):
            first = np.flatnonzero(difference)[0]
            discrepancies.append(
                {
                    "bpm": bpm,
                    "n": int(np.sum(difference != 0)),
                    "first": int(first),
                    "reference": int(ref[first]),
                    "firmware": int(ours[first]),
                }
            )
        if bpm % 40 == 0:
            print(bpm, stats["matched_grid"], stats["intervals"], flush=True)
    stats["discrepancies"] = discrepancies
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    parser.add_argument("--frames", type=int, default=108)
    parser.add_argument("--out", type=Path, default=BUILD / "clock.json")
    opt = parser.parse_args()
    stats = analyse(Cartridge(opt.model), opt.model, opt.frames)
    opt.out.write_text(json.dumps(stats, indent=2) + "\n")
    print(str(stats)[:750])
    if stats["discrepancies"]:
        raise SystemExit(1)
