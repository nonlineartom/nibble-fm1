# SPDX-License-Identifier: MPL-2.0
"""Check private comparison against full boot, native synthesis and an independent NumPy FFT."""

from base64 import b64encode
import csv
from hashlib import sha256
import json
from zlib import crc32

import numpy as np

from bench import BUILD, ROOT, ROM, backend, capture, run
from formats import NB, synth, rows
from roundtrip import compare_notes
from save_boot_test import boot

TAKES = ROOT / "build/duet"
SIZE = 338688


def native(chip):
    song = bytearray((BUILD / "output.nib").read_bytes())
    song[48] = 2 if chip == "cgb" else 1
    song[4:8] = crc32(song[8:]).to_bytes(4, "little")
    assert NB.play_export(bytes(song), len(song)) == 1
    pcm = np.concatenate([synth(SIZE // 4) for _ in range(4)]).astype(float)
    return np.rint(pcm / 256)


def first_trigger(bus):
    def first(addr):
        track = rows(bus, addr)
        return int(track[track[:, 2] >= 128][0, 0])

    return min(map(first, (0x14, 0x19, 0x1E, 0x23)))


def full_boot(model):
    boot(model, (BUILD / "output.sav").read_bytes())
    backend.gb_zero()
    run("t", 5)
    run("", 487)
    pcm, bus = capture()
    start = first_trigger(bus)
    assert start >= 0 and len(pcm) >= start + SIZE
    notes, diff = compare_notes(bus)
    assert not diff, diff[:10]
    return pcm[start : start + SIZE].astype(float), notes


def magnitude(x):
    t = np.lib.stride_tricks.sliding_window_view(x.T, 1024, axis=-1)[:, ::512, :]
    w = (t - t.mean(axis=-1, keepdims=True)) * np.hanning(1024)
    return abs(np.fft.rfft(w)[:, :, 1:])


def cosine(a, b):
    return float(np.sum(a * b) / np.sqrt(np.sum(a * a) * np.sum(b * b)))


def quality(a, b):
    def row(x):
        return np.sqrt(np.mean(x.reshape(64, -1, 2) ** 2, axis=1))

    def corr(x, y):
        return [round(float(np.corrcoef(i, j)[0, 1]), 8) for i, j in zip(x.T, y.T)]

    x, y = (z - z.mean(axis=0) for z in (a, b))
    return dict(
        waveform_lr=corr(x, y),
        waveform=cosine(x, y),
        spectrum=cosine(magnitude(x), magnitude(y)),
        level_db=float(10 * np.log10(np.sum(y * y) / np.sum(x * x))),
        row_rms_lr=corr(row(a), row(b)),
    )


def verify(model):
    def file(ext):
        return TAKES / (model + ext)

    stats = json.loads(file(".json").read_text())
    a, b = (np.fromfile(file(f"-{s}.bin"), "<i2").reshape(SIZE, 2).astype(float) for s in "AB")
    mismatches = int(np.count_nonzero(native(model) != b))
    assert not mismatches, (model, mismatches)
    raw = np.fromfile(file("-bus.bin"), "<i4").reshape(-1, 2)
    bus = np.column_stack([raw[:, 0], raw[:, 1] >> 8, raw[:, 1] & 255])
    assert np.all(np.diff(bus[:, 0]) >= 0) and first_trigger(bus) == 0 and bus[0, 0] < 0
    with file(".csv").open() as inp:
        read = csv.reader(inp)
        assert next(read) == ["sample_from_trigger", "address_hex", "value_hex"]
        saved = np.array([(int(t), int(addr, 16) - 0xFF00, int(value, 16)) for t, addr, value in read])
    assert len(saved) == stats["writes"] and np.array_equal(bus, saved)
    notes, diff = compare_notes(bus)
    assert not diff, diff[:10]
    assert sum(r["matched"] for r in notes.values()) == 104
    cold, full_notes = full_boot(model)
    assert notes == full_notes
    vs_cold = quality(cold, a)
    vs_fm = quality(a, b)
    print(model, "browser vs full boot", vs_cold, "browser vs firmware", vs_fm, flush=True)
    for field, shown in [("spectrum", "score"), ("waveform", "raw"), ("level_db", "db")]:
        assert abs(vs_fm[field] - stats[shown]) < 1e-8, field
    assert min(vs_cold["row_rms_lr"]) > 0.995 and vs_cold["spectrum"] > 0.97
    assert min(vs_fm["row_rms_lr"]) > 0.99 and vs_fm["spectrum"] > 0.97
    return dict(
        chip=model,
        registers=notes,
        frames=SIZE,
        writes=len(saved),
        first_write_sample=stats["first"],
        skipped=stats["skipped"],
        native_mismatches=mismatches,
        full_boot_to_browser=vs_cold,
        tracker_to_firmware=vs_fm,
    )


def main():
    worker = (BUILD / "duet.wasm").read_bytes()
    assert b64encode(worker) in (ROOT / "release/Compare.html").read_bytes()
    rom_hash = sha256(ROM.read_bytes()).hexdigest()
    assert rom_hash == "511467aef585d531a0cdb53bbc53f17f15c5ce8297d1ea39aa184f78ed0e5251"
    report = dict(
        tracker_sha256=rom_hash,
        duet_sha256=sha256(worker).hexdigest(),
        project_sha256=sha256((BUILD / "output.nib").read_bytes()).hexdigest(),
        rate=44100,
        models=[verify(model) for model in ("dmg", "cgb")],
    )
    (ROOT / "docs/personal.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
