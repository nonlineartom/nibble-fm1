# SPDX-License-Identifier: MPL-2.0
"""Run the default FM-1 HISS patch through LSDj for all 16 white keys."""

import argparse
import hashlib
import json
from pathlib import Path

from bench import ROM, ROOT, Cartridge, backend
from formats import rows
from noise_contact import (
    BASE,
    KEEP,
    LEAD,
    SLOT,
    WINDOW,
    arrange,
    contacts,
    digest,
    extract,
    scores,
)


def strike(cart, shot):
    data = cart.reset([3])
    data[48] = shot["code"]
    at = 0x3080 + 48
    data[at + 1] = 0x81  # First envelope stage of HISS
    data[at + 2] = 1  # SAFE
    data[at + 3] = 116  # Length 12
    backend.gb_solo(3)
    audio, bus = cart.play(18)
    shape = rows(bus, 0x22)
    trig = rows(bus, 0x23)
    assert len(shape) == 1 and shape[0, 2] == shot["nr43"]
    assert len(trig) == 1 and trig[0, 2] == 0xC0
    start = int(trig[0, 0])
    sound = audio[start : start + KEEP, 0]
    assert len(sound) == KEEP
    return sound


def capture(model):
    info, pcm = contacts(model)
    keys = json.loads((BASE / model / "notes.json").read_text())
    labels = json.loads((ROOT / f"docs/labels-{model}.json").read_text())["tests"]["NOI"]["labels"]
    chips = json.loads((ROOT / f"docs/measurements-{model}.json").read_text())["fm1_noise"]
    assert len(labels) == len(chips) == len(keys) == 120
    for key, label, shape in zip(keys, labels, chips, strict=True):
        assert key == {"label": label, "nr43": shape}
    cart = Cartridge(model)
    x = arrange([strike(cart, shot) for shot in info["shots"]])
    y, starts = extract(pcm, info)
    s = scores(x, y)
    assert s["score"] > 0.93 and s["minimum"] > 0.86
    return (
        {
            "model": model,
            "profile": "DMG-B" if model == "dmg" else "CGB-E",
            "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
            "tracker_sha256": digest(x),
            "player_sha256": digest(y),
            "labels_and_nr43": len(keys),
            "contacts": info["shots"],
            "player_start": starts,
            "samples_per_contact": SLOT,
            "lead_samples": LEAD,
            "signal_samples": KEEP,
            "fft_window": WINDOW,
            "tracker_to_player": s,
        },
        x,
        y,
    )


def example(encode):
    choices = []
    for model in ("dmg", "cgb"):
        data, x, y = capture(model)
        assert data == json.loads((ROOT / f"docs/noise-keys-{model}.json").read_text())
        score = data["tracker_to_player"]
        variant = {
            "name": "Noise pairs",
            "mode": "pairs",
            "lane": "NOI",
            "profile": data["profile"],
            "tag": "HISS · " + data["profile"],
            "desc": "Pick a white key. Each pair uses one pitch clock. Odd keys play 15-bit noise, even keys play its repeating 7-bit counterpart.",
            "data": [encode(x), encode(y)],
            "channels": 1,
            "rate": 44100,
            "lag": 0,
            "metric": "Mean spectrum",
            "score": score["score"],
            "db": score["db"],
            "keys": data["contacts"],
            "slot": SLOT,
            "window": WINDOW,
            "lead": LEAD,
            "cosine": score["cosine"],
            "levels": score["change_db"],
        }
        choices.append(variant)
    choices[0]["alternates"] = choices[1:]
    return choices[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data, _, _ = capture(args.model)
    args.out.write_text(json.dumps(data, indent=2) + "\n")
    print(
        args.model,
        data["labels_and_nr43"],
        "pitch controls and 16 attacks",
        data["tracker_to_player"]["score"],
    )
