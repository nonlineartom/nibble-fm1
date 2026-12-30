# SPDX-License-Identifier: MPL-2.0
"""Play the FM-1 keyboard session as a new .sav on unmodified 9.4.2."""

import argparse
from hashlib import sha256
from pathlib import Path
from zlib import crc32
import json
import numpy as np
from bench import backend, capture, ROM, ROOT, run
from formats import periods, NB, synth
from motion import metrics
from resync_test import timestamp
from save_boot_test import boot

WORK = ROOT / "build/keywaves"
# One second centered near row 08, shared by both sides and models.
START = 19300
END = START + 44100


def corr(x, y):
    return round(float(np.corrcoef(x, y)[0, 1]), 7)


def compare(x, y):
    result = metrics(x, y)
    result["waveform_correlation"] = corr(x, y)
    for name, i, j in (("triangle", 2080, 39000), ("ramp", 44200, 80000)):
        best = max((corr(x[i:j], y[i + lag : j + lag]), lag) for lag in range(-36, 37))
        result[name] = dict(range_samples=[i, j], correlation=corr(x[i:j], y[i:j]), diagnostic_lag=best[1])
        assert best[1] == 0 and best[0] > 0.999
    return result


def measure(model):
    save = (WORK / "Key-Waves.sav").read_bytes()
    data = (WORK / "Key-Waves.nib").read_bytes()
    assert save[0x6000:0x6020] == data[27680:27712]
    assert save[0x1290:0x1294] == bytes([255, 255, 0, 255])
    assert save[0] == 46 and save[0x4008] == 6 and save[0x4FF0 + 8] == 1
    ram = boot(model, save)
    assert bytes(ram[0x813E:0x8140]) == b"jk" and ram[0x8140] == 0
    backend.gb_zero()
    run("t", 5)
    run("", 145)
    audio, bus = capture()
    ts = timestamp(bus, 2)
    assert len(ts) == 3 and np.max(abs(np.diff(ts) - 41344)) < 25
    # Actual 16-byte wave RAM copies, before the corresponding NR34.
    writes = bus[(bus[:, 1] >= 0x30) & (bus[:, 1] < 0x40)]
    assert len(writes) == 48
    assert np.array_equal(writes[:, 1], np.tile(np.arange(48, 64), 3))
    assert bytes(writes[:, 2].astype("uint8")) == data[27680:27712] + data[27680:27696]
    ticks = periods(bus, 2)
    for j, t in enumerate(ts):
        assert 0 <= t - writes[j * 16 + 15, 0] <= 5
        pair = ticks[ticks[:, 0] >= t][:2, 1].tolist()
        assert pair == [32, 149], pair
    x = audio[ts[0] : ts[0] + 82000, 0].copy()
    project = bytearray(data)
    project[48] = 1 if model == "dmg" else 2
    project[4:8] = crc32(project[8:]).to_bytes(4, "little")
    assert NB.play_export(bytes(project), len(data)) == 1
    y = (synth(len(x)).astype(np.int64) + 128) >> 8
    wasm = np.fromfile(WORK / (model + ".pcm"), "<i2").reshape(-1, 6)
    assert len(wasm) == 88200 and np.array_equal(wasm[: len(y), :2], y)
    stats = compare(x.astype(float), y[:, 0].astype(float))
    pair = np.column_stack([x, y[:, 0]]).astype("<i2")
    (WORK / ("compare-" + model + ".pcm")).write_bytes(pair.tobytes())
    return dict(
        model=model,
        profile="DMG-B" if model == "dmg" else "CGB-E",
        reference_sha256=sha256(ROM.read_bytes()).hexdigest(),
        project_sha256=sha256(data).hexdigest(),
        save_sha256=sha256(save).hexdigest(),
        wave_ram=bytes(writes[:32, 2].astype("uint8")).hex(),
        level_matches=64,
        trigger_samples=(ts - ts[0]).tolist(),
        divider=149,
        preload=32,
        hz=round(65536 / 149, 6),
        frames=len(x),
        clip=[START, END],
        stats=stats,
        pair_sha256=sha256(pair.tobytes()).hexdigest(),
        wasm_samples_verified=len(x) * 2,
    )


def example(encode):
    takes = []
    for model in ["dmg", "cgb"]:
        report = json.loads((ROOT / "docs" / ("keywaves-" + model + ".json")).read_text())
        raw = (WORK / ("compare-" + model + ".pcm")).read_bytes()
        assert sha256(raw).hexdigest() == report["pair_sha256"]
        pair = np.frombuffer(raw, "<i2").astype(float).reshape(-1, 2)[START:END]
        x, y = pair.T
        stats = metrics(x, y)
        takes.append(
            dict(
                name="Key Waves",
                lane="WAV",
                tag="A4 · F01",
                desc="Drawn with the FM-1’s white keys. Listen for the brighter sound as the triangle changes to a ramp halfway through the note.",
                channels=1,
                rate=44100,
                mode="wavepair",
                profile=report["profile"],
                data=[encode(x), encode(y)],
                metric="Waveform",
                score=corr(x, y),
                db=stats["level_difference_db"],
                lag=0,
                frameAt=report["trigger_samples"][1] - START,
                frames=report["wave_ram"],
            )
        )
    takes[0]["alternates"] = [takes[1]]
    return takes[0]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", choices=["dmg", "cgb"], required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    report = measure(args.model)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(report["profile"], report["trigger_samples"], report["stats"])
