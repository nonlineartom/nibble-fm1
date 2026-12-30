# SPDX-License-Identifier: MPL-2.0
"""Use only panel events and a private flash image to play the PU1 exercise."""

import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import numpy as np
from chip import alignment
from PIL import Image
from power import IMAGE, ROOT
from usb import MODELS, OUT, boot

WORK = ROOT / "build/pulsesweep"


def capture(folder, chip, model, schedule):
    # Load from the built-in Files menu. Then set the clock on GLO.
    # Saving six-channel mode selected slot A, so the next Files
    # page starts at LOAD instead of SAVE AS. Turn left to wrap.
    prefix = "100:pot:1023," + schedule.replace("e3:5", "e3:-1") + ",2750:GLO,2880:GLO^,3030:e0:3"
    keys = prefix + (",3200:e5:1" if model == "cgb" else "") + ",3470:PLAY,3630:PLAY^"
    stats, _, pcm, _, _ = boot(folder, chip, "sweep-" + model, 5800, keys, [], 6)
    audio = pcm.reshape(-1, 6)
    ref = np.fromfile(WORK / (model + ".pcm"), "<i2").reshape(-1, 6)
    assert len(ref) == 88200
    sync = alignment(audio, ref)
    start = sync["lag_samples"]
    sample = audio[start : start + len(ref)]
    assert min(sync["left"], sync["right"]) > 0.99999
    assert np.array_equal(sample[:, 2:], ref[:, 2:])
    assert np.all(sample[:, 0] == sample[:, 1]) and not np.any(audio[:, 3:]) and np.std(sample[:, 2]) > 3000
    raw = sample.astype("<i2").tobytes()
    (WORK / (chip + "-" + model + ".pcm")).write_bytes(raw)
    return dict(
        usb=stats,
        alignment=sync,
        sha256=sha256(raw).hexdigest(),
        samples_checked=int(sample[:, 2:].size),
        stems_sha256=sha256(sample[:, 2:].astype("<i2").tobytes()).hexdigest(),
    )


def trial(chip):
    (OUT / chip).mkdir(exist_ok=True, parents=True)
    schedule = json.loads((WORK / "panel.json").read_text())["keys"]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        _, _, _, _, screen = boot(
            d, chip, "sweep-step", 3850, "100:pot:1023," + schedule + ",2560:e0:4", [], 2
        )
        screen.save(WORK / (chip + ".png"))
        with Image.open(ROOT / "build/screens/held-sweep.png") as img:
            ref = np.asarray(img.convert("RGB"), dtype=int)
            got = np.asarray(screen, dtype=int)
            for i, j in [(24, 144), (214, 240)]:
                assert abs(got[i:j] - ref[i:j]).max() <= 8, (chip, i)
        boot(
            d,
            chip,
            "sweep-six",
            3420,
            "100:pot:820,800:GLO,930:GLO^,1030:e0:4,1410:SEL,1540:e2:1,1700:SEL^,2080:SAVE,2230:SAVE^",
            [],
            6,
        )
        audio = {m: capture(d, chip, m, schedule) for m in ("dmg", "cgb")}
    print(chip, "S08 held sweep value, display and four stems matched", flush=True)
    return dict(chip=chip, preview=True, audio=audio)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(trial, MODELS))
    for m in ("dmg", "cgb"):
        assert len({r["audio"][m]["sha256"] for r in results}) == 1
    report = dict(
        package_sha256=sha256(IMAGE.read_bytes()).hexdigest(),
        project_sha256=sha256((WORK / "Pulse-Sweep.nib").read_bytes()).hexdigest(),
        save_sha256=sha256((WORK / "Pulse-Sweep.sav").read_bytes()).hexdigest(),
        models=results,
    )
    (ROOT / "docs/pulsesweep.json").write_text(json.dumps(report, indent=2) + "\n")
