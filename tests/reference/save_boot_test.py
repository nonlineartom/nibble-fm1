# SPDX-License-Identifier: MPL-2.0
"""Start the tracker from new Nibble SRAM, including its compressed directory."""

import argparse
import hashlib
import json
from pathlib import Path
from bench import BUILD, ROM, start, run, tap, navigate, capture, backend
from roundtrip import compare_notes


def boot(model, image):
    ram = start(model)
    assert len(image) == len(ram) == 131072
    ram[:] = image
    run("", 435)
    assert bytes(ram[:32768]) == image[:32768]
    return ram


def load(ram, slot, expected=None):
    # From a true startup the cursor starts one item higher on Project
    # than after creating a song with the keyboard.
    navigate("u")
    for _ in range(10):
        tap("d")
    for _ in range(2):
        tap("a")
        run("", 50)
    for _ in range(slot):
        tap("d", 5)
        run("", 6)
    tap("a")
    run("", 295)
    if expected is None:
        expected = (BUILD / f"slots-{slot}.bin").read_bytes()
    diff = [i for i, b in enumerate(expected) if ram[i] != b]
    assert ram[0x8140] == slot and all(i == 0x3FC1 for i in diff), (slot, ram[0x8140], diff[:8])
    return dict(slot=slot, bpm=ram[0x3FB4], first_note=ram[0], load_mismatch_bytes=diff)


def measure(model):
    image = (BUILD / "output.sav").read_bytes()
    bank = (BUILD / "slots.sav").read_bytes()
    boot(model, image)
    backend.gb_zero()
    run("t", 5)
    run("", 487)
    _, bus = capture()
    checks, diff = compare_notes(bus)
    assert not diff and sum(v["matched"] for v in checks.values()) == 104
    slots = [load(boot(model, bank), i) for i in range(5)]
    print(model, checks, slots, flush=True)
    return dict(
        model=model,
        reference_sha256=hashlib.sha256(ROM.read_bytes()).hexdigest(),
        tests=dict(
            boot=dict(
                bytes=len(image),
                sha256=hashlib.sha256(image).hexdigest(),
                working_area_identical=True,
                registers=checks,
            ),
            menu=dict(compressed_slots=slots, bank_sha256=hashlib.sha256(bank).hexdigest()),
        ),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.write_text(json.dumps(measure(args.model), indent=2) + "\n")
