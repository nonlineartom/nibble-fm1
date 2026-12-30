# SPDX-License-Identifier: MPL-2.0
"""Verify the panel-to-USB path from a blank project on each virtual FM-1."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile

from PIL import Image
import numpy as np
from chip import alignment
from power import FIRST, HEADER, LENGTH, ROOT, IMAGE
from usb import OUT, MODELS, boot, file_op, sx

WORK = ROOT / "build/keywaves"


def readback(folder, chip):
    requests = [(810, file_op(0, sx.OP_SUM))]
    t = 1040
    for off in range(0, LENGTH, 256):
        requests.append((t, file_op(0, sx.OP_READ, struct.pack("<IH", off, 256))))
        t += 25
    stats, _, _, responses, _ = boot(folder, chip, "wave-readback", t + 480, "100:pot:820", requests, 2)
    nib = bytearray()
    for msg in responses[1:]:
        assert struct.unpack_from("<I", msg, 4)[0] == len(nib)
        nib.extend(msg[8:])
    assert len(nib) == LENGTH and stats["responses"] == 129
    return nib, stats


def play(folder, chip, model):
    keys = "100:pot:1023,800:GLO,950:GLO^,1100:e0:3"
    if model == "cgb":
        keys += ",1260:e5:1"
    keys += ",1530:PLAY,1680:PLAY^,1900:e0:1"
    stats, _, samples, _, _ = boot(folder, chip, "wave-live-" + model, 4160, keys, [], 6)
    usb = samples.reshape(-1, 6)
    ref = np.fromfile(WORK / (model + ".pcm"), "<i2").reshape(-1, 6)
    assert len(ref) == 88200
    aim = alignment(usb, ref)
    start = aim["lag_samples"]
    actual = usb[start : start + len(ref)]
    assert min(aim["left"], aim["right"]) > 0.99999
    assert not np.any(usb[:, [2, 3, 5]]) and np.std(actual[:, 4]) > 3000
    assert np.array_equal(actual[:, 0], actual[:, 1])
    assert np.array_equal(actual[:, 2:], ref[:, 2:])
    raw = actual.tobytes()
    (WORK / (chip + "-" + model + ".pcm")).write_bytes(raw)
    return dict(
        usb=stats,
        alignment=aim,
        sha256=sha256(raw).hexdigest(),
        samples_checked=int(actual[:, 2:].size),
        stems_sha256=sha256(actual[:, 2:].astype("<i2").tobytes()).hexdigest(),
    )


def trial(chip):
    schedule = json.loads((WORK / "panel.json").read_text())
    (OUT / chip).mkdir(exist_ok=True, parents=True)
    data = (WORK / "Key-Waves.nib").read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        p = schedule["preview"]
        _, _, _, _, screen = boot(d, chip, "wave-pair", p["ms"], p["keys"], [], 2)
        with Image.open(ROOT / "build/screens/wave-pair.png") as host:
            # Battery and instantaneous peak meters vary by system.
            expected = np.asarray(host.convert("RGB"), dtype=int)
            got = np.asarray(screen, dtype=int)
            for y0, y1 in [(24, 145), (214, 240)]:
                delta = abs(got[y0:y1] - expected[y0:y1])
                assert delta.max() <= 8, (chip, delta.max(), np.mean(delta))
        # The screenshot run cannot leave state for the performance.
        (d / "unit.bin").unlink(missing_ok=True)
        stats, _, _, _, _ = boot(d, chip, "wave-session", schedule["ms"], schedule["keys"], [], 2)
        saved = (d / "unit.bin").read_bytes()[FIRST + HEADER :][:LENGTH]
        assert saved == data
        nib, port = readback(d, chip)
        assert nib == saved
        boot(
            d,
            chip,
            "wave-six",
            3420,
            "100:pot:820,800:GLO,930:GLO^,1030:e0:4,1410:SEL,1540:e2:1,1700:SEL^,2080:SAVE,2230:SAVE^",
            [],
            6,
        )
        audio = {model: play(d, chip, model) for model in ("dmg", "cgb")}
    print(chip, "panel, display, flash, USB and audio checked", flush=True)
    return dict(chip=chip, panel=stats, preview=True, readback=port, bytes=len(saved), audio=audio)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(trial, MODELS))
    for m in ("dmg", "cgb"):
        assert len({r["audio"][m]["sha256"] for r in results}) == 1
    report = dict(
        package_sha256=sha256(IMAGE.read_bytes()).hexdigest(),
        project_sha256=sha256((WORK / "Key-Waves.nib").read_bytes()).hexdigest(),
        save_sha256=sha256((WORK / "Key-Waves.sav").read_bytes()).hexdigest(),
        models=results,
    )
    (ROOT / "docs/keywaves.json").write_text(json.dumps(report, indent=2) + "\n")
