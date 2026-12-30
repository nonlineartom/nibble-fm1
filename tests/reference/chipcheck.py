# SPDX-License-Identifier: MPL-2.0
"""Compare our independent register writer, a supplied LSDj and Nibble.

Two emulated chip revisions, one common audio clock. Every reference sound
starts with a recorded register write. No reference code runs in the FM-1.
"""

import argparse
import hashlib
import json
import wave
from pathlib import Path

import numpy as np
from bench import ROOT, ROM, SB, Cartridge, backend, capture, run, tap, view
from formats import pair, periods, probe, rows
from validate import match

CHIP = ROOT / "build/chipcheck/check.gb"
RATE = 44100
FRAME = RATE * 70224 / (2**22)
TRIGGERS = (0x14, 0x19, 0x1E, 0x23)
TRIANGLE = bytes.fromhex("0123456789ABCDEFFEDCBA9876543210")
# Display order, LSDj channel, tracker note, duty and expected pitch.
# Tonal voices use a timer divisor. The last three use the NR43 byte.
NOTES = (
    ("Square", 0, 34, 2, 298),
    ("Narrow pulse", 0, 34, 0, 298),
    ("Second pulse", 1, 34, 1, 298),
    ("Four-bit wave", 2, 34, 2, 298),
    ("Long noise", 3, 55, 2, 5),
    ("Short noise", 3, 115, 2, 13),
    ("Fast noise", 3, 60, 2, 0),
)


def boot(model):
    boot_rom = SB / f"build/bin/BootROMs/{model}_boot.bin"
    assert backend.gb_begin(bytes(boot_rom), bytes(CHIP), model == "cgb") == 0
    run("", 265)
    backend.gb_zero()


def shots(bus):
    return np.flatnonzero(np.isin(bus[:, 1], TRIGGERS) & (bus[:, 2] >= 128))


def settings(bus, shot, index):
    _, ch, _, duty, target = NOTES[index]
    start, trigger, ctrl = map(int, bus[shot])
    assert trigger == TRIGGERS[ch] and ctrl == (0x80 if ch == 3 else 0x86)
    power = np.flatnonzero(bus[:shot, 1] == 0x26)
    assert len(power) >= 2 and list(bus[power[-2:], 2]) == [0, 128]
    reg = {int(r): int(v) for _, r, v in bus[power[-1] : shot]}
    assert reg[0x24] == 0x77 and reg[0x25] == (0x11 << ch)
    if ch != 3:
        assert 2048 - (ctrl & 7) * 256 - reg[trigger - 1] == target
    if ch < 2:
        assert reg[trigger - 3] == (duty << 6) and reg[trigger - 2] == 0xF8
    elif ch == 2:
        assert reg[0x1A] == 128 and reg[0x1C] == 32
        assert bytes(reg[addr] for addr in range(0x30, 0x40)) == TRIANGLE
    else:
        assert reg[0x21] == 0xF8 and reg[0x22] == target
    end = int(rows(bus[shot + 1 :], 0x26)[0, 0])
    return start, end - start


def menu(model):
    boot(model)
    # Up wraps round, down enters the first row, left and right also work.
    for move, index in zip("udddddddrl", (6, 0, 1, 2, 3, 4, 5, 6, 0, 6)):
        tap(move, 3)
        backend.gb_zero()
        run("a", 9)
        run("", 5)
        pressed = backend.gb_samples()
        tap("b", 4)
        run("", 11)
        pcm, bus = capture()
        (shot,) = shots(bus)
        start, length = settings(bus, shot, index)
        # The script can press B anywhere relative to the VBlank poll.
        assert 0 <= start + length - pressed <= FRAME + 12
        assert pcm[start : start + 8000, 0].std() > 500
        assert np.max(np.abs(pcm[-4000:].astype(float))) <= 1
    # Change the selection in flight. This must also cancel the entire series.
    tap("t", 3)
    tap("d", 3)
    backend.gb_zero()
    run("", 124)
    pcm, bus = capture()
    assert not len(shots(bus)) and not pcm[-8000:].any()


def direct(model):
    boot(model)
    run("t", 5)
    run("", 24 if model == "dmg" else 312)
    view(CHIP.parent / f"check-{model}.png")
    run("", 661 if model == "dmg" else 373)
    pcm, bus = capture()
    assert np.array_equal(pcm[:, 0], pcm[:, 1]) and not pcm[-8000:].any()
    # Local fixture for testing the exact same seven-tone WAV import as
    # an eventual line recording. Kept outside the distribution.
    with wave.open(str(CHIP.parent / f"{model}-raw.wav"), "wb") as audio:
        audio.setparams((2, 2, RATE, 0, "NONE", "NONE"))
        audio.writeframes(pcm.astype("<i2").tobytes())
    ids = shots(bus)
    assert len(ids) == len(NOTES)
    result = []
    for i, index in enumerate(ids):
        start, length = settings(bus, index, i)
        assert abs(length - 72 * FRAME) < 20
        if i:
            assert abs(start - result[-1][1] - 96 * FRAME) < 8
        x = pcm[start : start + RATE, 0].astype(float)
        assert x.std() > 500 and np.abs(x).max() < 32767
        result.append((x, start, length))
    return result


def compare_model(model):
    menu(model)
    raw = direct(model)
    cart = Cartridge(model)
    results = {}
    sounds = []
    for (name, ch, note, duty, target), (x, start, length) in zip(NOTES, raw):
        ref, y, bus = pair(cart, ch=ch, code=note, duty=duty)
        assert len(ref) == len(y) == len(x) == RATE
        tracker = int(rows(bus, 0x22)[0, 2] if ch == 3 else periods(bus, ch)[-1, 1])
        assert tracker == target == probe(2 if ch == 3 else 1)
        if ch < 2:
            assert rows(bus, 0x11 + 5 * ch)[-1, 2] >> 6 == duty
        if ch == 2:
            assert rows(bus, 0x1C)[-1, 2] & 0x60 == 0x20
        else:
            assert rows(bus, (0x12, 0x17, 0, 0x21)[ch])[0, 2] == 0xF8
        report = dict(
            start_sample=start,
            active_samples=length,
            matched_setting=target,
            tracker_to_nibble=match(ref, y, noise=ch == 3),
            direct_to_nibble=match(x, y, noise=ch == 3, direct=True),
            tracker_to_direct=match(ref, x * 256, noise=ch == 3, direct=True),
        )
        results[name] = report
        sounds.append((dict(tracker=ref, direct=x, nibble=y / 256), report))
        print(model, name, *(v["correlation"] for v in report.values() if isinstance(v, dict)))
        for item in ("tracker_to_nibble", "direct_to_nibble", "tracker_to_direct"):
            assert report[item]["correlation"] > 0.97 and abs(report[item]["level_difference_db"]) < 0.2
    return sounds, results


def measure(out):
    rom = CHIP.read_bytes()
    assert len(rom) == 32768 and rom[0x147:0x14A] == bytes(3) and rom[0x143] == 0x80
    assert (sum(rom[0x134:0x14E]) + 25) % 256 == 0
    assert (sum(rom) - sum(rom[0x14E:0x150])) & 65535 == int.from_bytes(rom[0x14E:0x150], "big")
    report = dict(
        rom_sha256=hashlib.sha256(rom).hexdigest(),
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        rate=RATE,
        frames_on=72,
        frames_gap=24,
        compare_samples=[5000, 33000],
        models={},
    )
    audio = {}
    for model in ("dmg", "cgb"):
        audio[model], report["models"][model] = compare_model(model)
    out.write_text(json.dumps(report, indent=2) + "\n")
    return audio


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/chipcheck.json")
    measure(parser.parse_args().out)
