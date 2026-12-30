# SPDX-License-Identifier: MPL-2.0
"""Regenerate the FM-1 key palette in LSDj, then play all 16 banks through the APU."""

import argparse
import ctypes as ct
import hashlib
import json
from pathlib import Path
import numpy as np

from bench import ROM, ROOT, Cartridge, backend
from formats import rows, FX, NB
from startup_test import tempo
from synth_test import compare_bank, oscillator
from wave_contact import (
    BASE,
    KEEP,
    LEAD,
    SLOT,
    STEP,
    WINDOW,
    HIGH,
    ORDER,
    arrange,
    contacts,
    digest,
    extract,
    scores,
    treble,
)


def regenerate(model):
    # Force the actual SYNTH screen to compute every level independently.
    # In particular don't treat the presence of 4096 bytes in a save as a pass.
    cart = Cartridge(model)
    oscillator(cart)
    hashes = []
    for a, i in [(0, 0)] + [(1, i) for i in range(16)]:
        u = (BASE / f"palette{a}.nib").read_bytes()
        setting = u[31776 + i * 16 : 31792 + i * 16]
        s, f, d, p = setting[:4]
        errors = compare_bank([1, 0, 2, 3][s], p, d, f, list(setting[4:10]), list(setting[10:]), bytes(16))
        assert errors.size == 512 and np.all(errors == 0), (a, i)
        bank = u[27680 + i * 256 : 27936 + i * 256]
        assert bank == ct.string_at(NB.generate_bank(setting), 256)
        assert bank == (BASE / f"palette{a}.bin").read_bytes()[0x6000 + 256 * i : 0x6100 + 256 * i]
        hashes.append(hashlib.sha256(bank).hexdigest())
    assert len(set(hashes)) == 17
    return hashes


def strike(cart, ram, i, high):
    data = cart.reset([2])
    data[32] = 97 if high else 46  # C9 or A4 on the WAV tracker
    data[0x30A0:0x30B0] = ram[0x30A0:0x30B0]
    data[0x30A3] = i if high else i * 16
    data[0x30A9] = 0 if high else 3
    data[0x6000:0x7000] = ram[0x6000:0x7000]
    data[0x4000 + 32] = FX.index("K")
    data[0x5010] = 6 if high else 64  # 120 ms or 1280 ms at 125 BPM
    backend.gb_solo(2)
    audio, bus = cart.play(23 if high else 92)
    regs = bus[(bus[:, 1] >= 0x30) & (bus[:, 1] <= 0x3F)]
    order = [i] if high else [i * 16 + j for j in ORDER]
    assert regs[:, 1].tolist() == list(range(0x30, 0x40)) * len(order)
    assert bytes(map(int, regs[:, 2])) == b"".join(ram[0x6000 + 16 * j : 0x6010 + 16 * j] for j in order)
    assert rows(bus, 0x1D)[1, 2] == (0xF8 if high else 0x6B)
    trig = rows(bus, 0x1E)
    assert trig[0, 2] == 0x87 and trig[1, 2] == 7
    # The first nonzero sample on CGB can be the DAC turning on.
    # Use the hardware NR34 trigger, preserving both converter delays.
    a = audio[:, 0]
    times = trig[trig[:, 2] >= 128, 0].astype(int)
    assert len(times) == len(order)
    start = int(times[0])
    y = a[start + 512 : start + 512 + HIGH] if high else a[start : start + KEEP]
    return y, (times - times[0]).tolist()


def capture(model):
    hashes = regenerate(model)
    info, pcm = contacts(model)
    ram = (BASE / "palette1.bin").read_bytes()
    cart = Cartridge(model)
    tempo(cart, 125)
    signals, keys, checks = [], [], []
    for i, (shot, hi) in enumerate(zip(info["shots"], info["high"], strict=True)):
        assert shot["white"] == hi["white"] == i and shot["frame"] == i * 16 and hi["frame"] == i
        assert shot["down"] - info["shots"][0]["down"] == i * 1500
        assert hi["down"] - info["high"][0]["down"] == i * 220
        assert [k for _, k in hi["trace"]] == [i]
        values = ram[0x6000 + i * 256 : 0x6100 + i * 256]
        signal, times = strike(cart, ram, i, False)
        signals.append(signal)
        checks.append(strike(cart, ram, i, True)[0])
        step, frames = zip(*shot["trace"], strict=True)
        assert list(frames) == [i * 16 + q for q in ORDER]
        assert np.max(abs(np.subtract(step, step[0]) - shot["render"])) <= 128
        keys.append(
            dict(white=i, frame=shot["frame"], tracker=times, player=shot["render"], levels=values.hex())
        )
    x = arrange(signals)
    y, starts, h, high_starts = extract(pcm, info)
    s = scores(x, y)
    assert s["weakest_frame"] > 0.998 and s["mean_abs_db"] < 0.05, (model, s["score"], s["minimum"])
    top = treble(np.array(checks))
    web = treble(h)
    return (
        dict(
            model=model,
            profile="DMG-B" if model == "dmg" else "CGB-E",
            reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
            tracker_sha256=digest(x),
            player_sha256=digest(y),
            bank_sha256=hashes,
            exact_levels=len(hashes) * 512,
            frame_transfers=len(keys) * len(ORDER),
            order=ORDER,
            contacts=keys,
            player_start=starts,
            samples_per_contact=SLOT,
            lead_samples=LEAD,
            signal_samples=KEEP,
            fft_window=WINDOW,
            frame_samples=STEP,
            tracker_to_player=s,
            high_player_start=high_starts,
            high_tracker=top,
            high_player=web,
        ),
        x,
        y,
    )


def example(encode):
    choices = []
    for model in ("dmg", "cgb"):
        data, x, y = capture(model)
        assert data == json.loads((ROOT / f"docs/wave-keys-{model}.json").read_text())
        score = data["tracker_to_player"]
        variant = dict(
            name="Synth keys",
            mode="banks",
            lane="WAV",
            profile=data["profile"],
            tag="REED · " + data["profile"],
            desc="Hold SEQ on the WAV instrument. Each white key plays one synth at A4. Follow the 32 frame changes as the wave moves forward and back.",
            data=[encode(x), encode(y)],
            channels=1,
            rate=44100,
            lag=0,
            metric="Mean spectrum",
            score=score["score"],
            db=score["db"],
            keys=data["contacts"],
            slot=SLOT,
            window=WINDOW,
            lead=LEAD,
            step=STEP,
            order=ORDER,
            raw=score["raw"],
            cosine=score["cosine"],
            levels=score["change_db"],
            frameScores=score["frame_scores"],
        )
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
        data["exact_levels"],
        "levels,",
        data["frame_transfers"],
        "frame transfers and 16 C9 checks",
        data["tracker_to_player"]["score"],
    )
