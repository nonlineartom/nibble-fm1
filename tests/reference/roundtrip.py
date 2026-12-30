# SPDX-License-Identifier: MPL-2.0
"""Use the tracker file menu to SAVE a new cartridge song, then separately
LOAD Nibble's export. The only cartridge save image is temporary test data."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from bench import BUILD, ROOT, ROM, Cartridge, navigate, run, tap
from formats import NB, periods, rows, synth


def files():
    navigate("u")
    for _ in range(9):
        tap("d")


def export_from_tracker(cart):
    ram = cart.reset([0, 1, 2, 3])
    files()
    for button in ["a", "r", "a", "a", "a", "t"]:
        tap(button)
        run("", 15)
    run("", 480)
    assert ram[0x8141] == 0
    save = BUILD / "lsdj-slots.sav"
    try:
        save.write_bytes(bytes(ram))
        subprocess.run(["node", "tests/interchange.cjs", "--cartridge"], cwd=ROOT, check=True)
        return json.loads((BUILD / "import.json").read_text())
    finally:
        save.unlink(missing_ok=True)


def load_in_tracker(cart):
    ram = cart.reset([0, 1, 2, 3])
    song = (BUILD / "output.lsdsng").read_bytes()
    expected = (BUILD / "output.bin").read_bytes()
    blocks = (len(song) - 9) // 512
    ram[0x8000:0x8008] = song[:8]
    ram[0x8100] = song[8]
    ram[0x8141 : 0x8141 + blocks] = bytes(blocks)
    ram[0x8200 : 0x8200 + blocks * 512] = song[9:]
    files()
    for _ in range(3):
        tap("a")
        run("", 55)
    run("", 240)
    diff = [i for i, v in enumerate(expected) if ram[i] != v]
    assert all(i == 0x3FC1 for i in diff), f"Unexpected bytes {diff[:15]}"
    _, bus = cart.play(492)
    return {"compressed_bytes": len(song), "load_mismatch_bytes": diff, "payload_bytes": len(expected)}, bus


def compare_notes(bus, song=None):
    # Compare the editable example through both engines. For each populated
    # cell take the final pitch within 6ms of triggering. This lets LSDj
    # apply finetune and load wave RAM, even with all 4 channels running.
    if song is None:
        song = (BUILD / "output.nib").read_bytes()
    native = NB.play_export(song, len(song))
    assert native == 1
    synth(1)
    pu1 = rows(bus, 0x14)
    start = int(pu1[pu1[:, 2] >= 128][0, 0])
    regs = [periods(bus, c) for c in range(3)] + [rows(bus, 0x22)[:, [0, 2]].astype(int)]
    check = {k: {"matched": 0, "tested": 0} for k in ("PU1", "PU2", "WAV", "NOI")}
    diff = []
    elapsed = 0
    for i in range(64):
        if i:
            elapsed += NB.until_row()
        for ch, label in enumerate(check):
            chain = song[64 + 4 * (i // 32) + ch]
            phrase = song[1120 + chain * 32 + 2 * ((i // 16) & 1)]
            note = song[5216 + phrase * 64 + 4 * (i % 16)]
            if not note:
                continue
            v = regs[ch]
            time = elapsed + start
            writes = v[(v[:, 0] >= time - 225) & (v[:, 0] < time + 265), 1]
            actual = int(writes[-1]) if len(writes) else None
            wanted = NB.observed(ch)
            check[label]["tested"] += 1
            if actual == wanted:
                check[label]["matched"] += 1
            else:
                diff.append({"step": i, "track": label, "nibble": wanted, "lsdj": actual})
    return check, diff


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["dmg", "cgb"], default="dmg")
    parser.add_argument("--out", type=Path, default=BUILD / "exchange.json")
    opt = parser.parse_args()
    cart = Cartridge(opt.model)
    caught = export_from_tracker(cart)
    sent, bus = load_in_tracker(cart)
    # play_export mutates the shared test song, so this is the last pass.
    pitches, diff = compare_notes(bus)
    stats = {
        "model": opt.model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "to_nibble": caught,
        "to_lsdj": sent,
        "note_registers": pitches,
        "differences": diff,
    }
    opt.out.write_text(json.dumps(stats, indent=2) + "\n")
    print(str(stats)[:1200])
    if diff:
        raise SystemExit(1)
