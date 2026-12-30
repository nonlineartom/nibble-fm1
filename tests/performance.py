# SPDX-License-Identifier: MPL-2.0
"""Drive the real board image with simulated FM-1 keys, encoder and button events.
The virtual USB connection carries audio. No MIDI packets are sent to play
these notes. All files and flash state belong to the test.
"""

import concurrent.futures
import hashlib
import json
import tempfile
from pathlib import Path
import zlib

import numpy as np

from power import ROOT, IMAGE, FIRST, SECOND, HEADER, LENGTH
from usb import boot, OUT, MODELS
from calibration import verify_cpu


def play(folder, chip, name, ms, keys, n=2):
    stats, log, raw, _, _ = boot(folder, chip, name, ms, keys, [], n)
    assert "LEDs lit:" in log
    return raw.reshape(-1, n).astype(float)


def pitch(x):
    # 0.3365 Hz bins. A Hann window suppresses sidelobes. All test
    # pulses here have a dominant first harmonic.
    w = x * np.hanning(len(x))
    fft = abs(np.fft.rfft(w, 131072))
    return float(fft.argmax() * 44100.0 / 131072)


def keybed(d, chip, targets):
    # Change PLUCK's first envelope stage from C2 to C0 to isolate pitch.
    setup = "100:pot:1023,810:ENV,940:ENV^,1110:e0:1,1270:e2:-2"
    for i in range(27):
        setup += f",{1500 + 190 * i}:n{i}@103,{1635 + 190 * i}:n{i}^"
    x = play(d, chip, "chromatic", 6930, setup)[:, 0]
    start = int(np.flatnonzero(abs(x) > 200)[0])
    results = []
    for i in range(27):
        t = start + round(190 * 44.1 * i)
        y = x[t + 930 : t + 5040]
        assert y.std() > 500
        f = pitch(y)
        cents = 1200 * np.log2(f / 440) - (i - 16) * 100
        assert abs(cents) < 10
        item = dict(key=i, midi=i + 53, measured_hz=round(f, 5))
        if targets:
            target = targets[i]
            assert i == target["key"] and i + 53 == target["midi"]
            item.update(lsdj_hz=target["hz"], error_hz=round(f - target["hz"], 6))
            assert abs(item["error_hz"]) < 44100 / 131072
        results.append(item)
    return results


def touch(d, chip):
    # GLO velocity PLAY. Measure two single strikes, then change
    # pressure twice while the third key is held at the same velocity.
    setup = "90:pot:1023,820:GLO,940:GLO^,1030:e0:2,1200:e2:1,1400:ENV,1510:ENV^,1670:e0:1,1810:e2:-2"
    notes = ",2110:A4@55,2410:A4^,2650:A4@120,2950:A4^,3200:A4@75,3580:A4~124,4070:A4~15,4550:A4^"
    x = play(d, chip, "pressure", 4830, setup + notes)[:, 0]
    start = int(np.flatnonzero(x)[0])

    def segment(t, ms):
        a = start + round((t - 2110) * 44.1)
        return x[a : a + round(ms * 44.1)]

    levels = [round(float(segment(t, 140).std()), 2) for t in (2175, 2715, 3265)]
    assert 100 < levels[0] < levels[2] < levels[1] and levels[1] > 2 * levels[0]
    spreads = []
    for t in [3280, 3690, 4180]:
        y = segment(t, 260)
        up = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0))
        assert 105 < len(up) < 125
        spreads.append(round(float(np.std(np.diff(up))), 4))
    assert max(spreads[::2]) < 1 and spreads[1] > 3
    assert not x[-5000:].any()
    return dict(strike_settings=[55, 120, 75], rms_pcm16=levels, pressure_period_sd_samples=spreads)


def grid(d, chip):
    # New song. Record C4 on step zero. Hold SEQ, stamp every
    # remaining step on PU1, clear odd rows and visit each lane using
    # only the black keys. Read the committed payload from emulated flash.
    setup = (
        "120:pot:820,800:SEL,920:SAVE,1030:SAVE^,1140:SEL^,1270:e3:1,1460:SAVE,1550:SAVE^,"
        "1820:REC,1930:REC^,2070:C4@98,2180:C4^,2300:REC,2410:REC^,2570:SEQ"
    )
    white = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26]
    t = 2750
    for key in [*white[1:], *white[1::2], 3, 0, 5, 4, 8, 9, 1]:
        setup += f",{t}:n{key}@94,{t + 84}:n{key}^"
        t += 157
    setup += f",{t}:SEQ^,{t + 200}:SAVE,{t + 320}:SAVE^"
    x = play(d, chip, "grid", t + 1260, setup)[:, 0]
    assert np.any(x) and not np.any(x[96000:]), "A step pad played a note"
    y = (d / "unit.bin").read_bytes()[FIRST + HEADER :][:LENGTH]
    assert y[:4] == b"NIB1" and y[8:16] == b"UNTITLED"
    assert zlib.crc32(y[8:]) == int.from_bytes(y[4:8], "little")
    assert list(y[64:68]) == list(range(4))
    expected = [[25, 0] * 8, [25] + [0] * 15, [0, 0, 25] + [0] * 13, [0] * 5 + [49] + [0] * 10]
    for i in range(4):
        assert y[1120 + 32 * i] == i
        assert list(y[5216 + i * 64 : 5280 + i * 64 : 4]) == expected[i]
    return dict(steps=expected, crc=True, pad_audio_silent=True)


def scenes(d, chip):
    # Persist 6-channel POST, reboot, open Live, launch scene 00 and
    # double-cue 01. Mute/unmute WAV and then solo PU1. The second
    # scene starts on the next 16-row boundary, a whole tone lower.
    bank = (
        "100:pot:820,800:GLO,930:GLO^,1030:e0:4,1210:e3:-1,1410:SEL,1540:e2:1,1700:SEL^,2080:SAVE,2230:SAVE^"
    )
    live = (
        "100:pot:1023,770:SEL,920:SEQ,1050:SEQ^,1170:SEL^,1350:n0@115,1470:n0^,"
        "1700:n2@116,1800:n2^,1910:n2@116,2010:n2^,2200:n15@98,2310:n15^,2820:n15@98,2940:n15^,"
        "3660:n20@98,3790:n20^"
    )
    # The setup capture straddles the stereo to 6-channel reconnect.
    stats, *_ = boot(d, chip, "post", 3280, bank, [], 6)
    assert stats["reconnects"] == 1
    audio = play(d, chip, "live", 4600, live, 6)
    x = audio[int(np.flatnonzero(audio[:, 4])[0]) :, 2:]
    at = lambda ms: round(44.1 * ms)
    assert x[: at(760), 2].std() > 1000 and x[at(1520) : at(1800), 2].std() > 1000
    assert not x[at(990) : at(1400), 2].any()
    assert x[at(990) : at(1400), 0].std() > 500
    assert x[at(2410) :, 0].std() > 500 and not x[at(2410) :, 1:].any()
    tones = [pitch(x[at(ms) : at(ms) + 3300, 0]) for ms in (0, 1920)]
    assert abs(tones[0] - 261.63) < 1 and abs(tones[1] - 233.08) < 1
    return dict(
        first_pulse_hz=[round(k, 4) for k in tones], mute_wav=True, solo_pu1=True, second_scene_row=16
    )


def together(d, chip):
    # Continue from the six-channel setup. Play held A4 and F4 using
    # preset 00 on both pulses. Lean into the older key first.
    keys = (
        "100:pot:1023,810:ENV,940:ENV^,1110:e0:1,1270:e2:-2,1440:EDIT,1570:EDIT^,"
        "1830:n16@96,2010:e1:1,2220:e6:-1,2460:n12@95,2890:n16~124,3380:n16~15,"
        "3850:n12~124,4320:n12~15,4850:n7@110,5260:n7^,5780:n12^,6040:n16^"
    )
    x = play(d, chip, "together", 6380, keys, 6)
    assert not x[:, 4:].any() and not x[-5000:].any()
    start = int(np.flatnonzero(x[:, 2])[0])

    def window(time, ch):
        i = start + round(44.1 * (time - 1830))
        return x[i : i + 8200, 2 + ch]

    def spread(time, ch):
        s = window(time, ch)
        up = np.flatnonzero((s[:-1] < 0) & (s[1:] >= 0))
        assert 60 < len(up) < 90
        return round(float(np.std(np.diff(up))), 4)

    spreads = [[spread(t, ch) for ch in (0, 1)] for t in (2570, 3020, 3500, 3970, 4460)]
    for i, pair in enumerate(spreads):
        for ch, value in enumerate(pair):
            assert value > 3 if i == 1 + ch * 2 else value < 1, spreads
    # Overlap C4 on PU2. F4 must return while PU1 remains undisturbed.
    pitches = [[round(pitch(window(t, ch)), 4) for ch in (0, 1)] for t in (4460, 4950, 5380)]
    assert np.max(abs(np.asarray(pitches) - [[440, 349.2], [440, 261.6], [440, 349.2]])) < 1, pitches
    assert not window(5840, 1).any() and window(5840, 0).std() > 500
    return dict(pressure_period_sd_samples=spreads, held_frequencies_hz=pitches, independent_release=True)


def widths(d, chip):
    # Compare acoustic measurements from the two outputs. The contacts
    # start asynchronously, so calculate each velocity-stable window from
    # its own first attack. Never use the desktop audio as a device input.
    directory = ROOT / "build/width"
    info = json.loads((directory / "controls.json").read_text())
    browser = np.fromfile(directory / "output.f32", dtype="<f4")
    board = play(d, chip, "width", info["ms"], info["keys"])[:, 0]
    onset = [int(np.flatnonzero(abs(x) > 0.01 * max(abs(x)))[0]) for x in (browser, board)]
    values = []
    for shot in info["shots"]:
        metrics = []
        offset = round((shot["down"] - info["shots"][0]["down"]) * 44.1)
        target = [0.125, 0.25, 0.5, 0.75][shot["w"]]
        for start, x in zip(onset, (browser, board)):
            lo = start + offset
            y = x[lo + 1250 : lo + 7280]
            assert len(y) == 6030 and y.std() > 1e-3
            hz = pitch(y)
            # The negative voltage is the high part of the Game Boy
            # digital output. Use whole periods to avoid truncation bias.
            n = int(np.floor(len(y) * hz / 44100))
            sample = y[: round(n * 44100 / hz)]
            width = float(np.mean(sample < 0))
            metrics.append([round(hz, 4), round(width, 5)])
            assert abs(hz - shot["pitch"]) < 1.35 and abs(width - target) < 0.022, (shot, metrics)
            # Upper keys use the switch path. The audible down edge can
            # lead the pressure-scanned lower keys by about 23 ms. Test
            # the middle of the 115 ms release gap on either key type.
            assert np.max(abs(x[lo + 10000 : lo + 11300])) < 0.02 * np.max(abs(y)), (shot, "release")
        assert abs(metrics[0][0] - metrics[1][0]) < 0.34 and abs(metrics[0][1] - metrics[1][1]) < 0.012
        values.append(
            dict(channel=shot["ch"], white=shot["i"], target=target, player=metrics[0], device=metrics[1])
        )
    assert len(values) == 32
    return values


def noise_pairs(d, chip):
    # Use the same simulated contacts as the offline synth. Only the
    # gesture script is shared between the two implementations.
    from reference.noise_contact import BASE, contacts, digest, extract, scores

    result = {}
    for model in ("dmg", "cgb"):
        info, offline = contacts(model)
        raw = play(d, chip, "noise-keys-" + model, info["ms"], info["keys"])[:, 0]
        x, player_times = extract(offline, info)
        y, device_times = extract(raw, info)
        s = scores(x, y)
        assert s["minimum"] > 0.95 and s["mean_abs_db"] < 1.0, (model, s)
        y.tofile(BASE / model / (chip + ".pcm"))
        result[model] = {
            "player_start": player_times,
            "device_start": device_times,
            "sha256": digest(y),
            "player_sha256": digest(x),
            "player_to_device": s,
        }
    return result


def wave_keys(d, chip):
    from reference.wave_contact import BASE, contacts, digest, extract, scores, treble

    result = {}
    for model in ("dmg", "cgb"):
        info, offline = contacts(model)
        raw = play(d, chip, "wave-keys-" + model, info["ms"], info["keys"])
        assert np.array_equal(raw[:, 0], raw[:, 1])
        x, ts, upper, hs = extract(offline, info)
        y, usb, top, hd = extract(raw[:, 0], info)
        comparison = scores(x, y)
        assert comparison["weakest_frame"] > 0.999 and comparison["raw_mean"] > 0.999
        assert comparison["mean_abs_db"] < 0.1
        a, b = treble(upper), treble(top)
        assert a["pitch_hz"] == b["pitch_hz"]
        assert max(abs(np.array(b["level"]) / a["level"] - 1)) < 0.005
        y.tofile(BASE / model / (chip + ".pcm"))
        result[model] = dict(
            player_start=ts,
            device_start=usb,
            sha256=digest(y),
            player_sha256=digest(x),
            player_to_device=comparison,
            high_player=a,
            high_device=b,
            high_player_start=hs,
            high_device_start=hd,
        )
    return result


def draw(d, chip):
    # Build a triangle with every white key, then replace it with a
    # ramp while holding A4. Verify both the DAC output and flash copies.
    white = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26]
    setup = "110:pot:1023,800:e1:2,970:FX,1090:FX^,1240:FX,1360:FX^,1520:SEQ"
    t = 1680
    triangle = list(range(16)) + list(reversed(range(16)))
    for index, level in enumerate(triangle):
        key = white[level]
        setup += f",{t}:n{key}@{48 + (index * 19) % 76},{t + 80}:n{key}^"
        t += 147
    setup += f",{t}:SEQ^,{t + 170}:SAVE,{t + 310}:SAVE^"
    t += 1200
    setup += (
        f",{t}:n16@107,{t + 660}:SEL,{t + 815}:n0@85,{t + 933}:n0^,{t + 1070}:e0:31,"
        f"{t + 1590}:SEL^,{t + 1770}:SEQ,{t + 1940}:n26@57,{t + 2040}:n26^,{t + 2160}:SEQ^,"
        f"{t + 3000}:n16^,{t + 3410}:SAVE,{t + 3540}:SAVE^"
    )
    audio = play(d, chip, "draw", t + 4390, setup)
    raw = (d / "unit.bin").read_bytes()
    shapes = []
    for slot in (FIRST, SECOND):
        saved = raw[slot + HEADER :][:LENGTH]
        assert saved[:4] == b"NIB1" and zlib.crc32(saved[8:]) == int.from_bytes(saved[4:8], "little")
        shape = [n for byte in saved[27680:27696] for n in (byte >> 4, byte & 15)]
        shapes.append(shape)
    assert shapes == [triangle, [(15 * i + 15) // 31 for i in range(32)]], shapes
    wave = audio[:, 0]
    first = int(np.flatnonzero(wave)[0])
    assert first > 44 * (t - 1300)
    segments = [wave[first + j : first + j + 17640] for j in (5600, 104000)]
    pitches = [pitch(x) for x in segments]
    ratio = []
    for x, f in zip(segments, pitches):
        assert abs(f - 65536 / 149) < 0.4
        spec = abs(np.fft.rfft(x * np.hanning(len(x)), 131072))
        h = int(spec.argmax())
        ratio.append(float(spec[h * 2] / spec[h]))
    assert ratio[0] < 0.01 and 0.4 < ratio[1] < 0.6, ratio
    return dict(
        waves=shapes,
        crc=True,
        frequencies_hz=[round(f, 4) for f in pitches],
        second_harmonics=[round(q, 6) for q in ratio],
        silent_entry=True,
    )


def amplifier(d, chip):
    # Directly prepare the same sustained A0, code 01, duty 2 tone as the
    # reference bench. Save 6-channel POST and reboot to capture cleanly.
    setup = (
        "100:pot:1023,780:ENV,895:ENV^,980:e3:1,1120:e0:1,1280:e2:-34,"
        "1470:OCTDN,1590:OCTDN^,1710:OCTDN,1830:OCTDN^,"
        "2050:GLO,2170:GLO^,2300:e0:4,2440:e3:-1,2580:SEL,2710:e2:1,2840:SEL^,"
        "3060:SAVE,3200:SAVE^"
    )
    stats, *_ = boot(d, chip, "bass-post", 4260, setup, [], 6)
    assert stats["reconnects"] == 1
    move = (
        "110:pot:1023,790:SEL,920:GLO,1030:GLO^,1160:SEL^,1350:n7@110,"
        "1610:SEL,2060:e5:1,2770:e5:1,3060:SEL^,3500:n7^,3690:SAVE,3820:SAVE^"
    )
    x = play(d, chip, "amps", 4900, move, 6)
    start = int(np.flatnonzero(x[:, 2])[0])
    parts = [x[start + i : start + i + 20200] for i in (5200, 36511, 67822)]
    assert all(np.array_equal(p[:, 0], p[:, 1]) and not p[:, 3:].any() for p in parts)
    hertz = [pitch(p[:, 2]) for p in parts]
    assert all(abs(h - 65.405) < 0.34 for h in hertz), hertz
    rms = np.asarray([p.std(axis=0) for p in parts])
    change = 20 * np.log10(rms[:, 0] / rms[:, 2])
    change -= change[0]
    assert np.max(abs(change - [0, -2.98, -6.80])) < 0.14, change
    assert np.ptp(rms[:, 2]) < rms[0, 2] * 0.01
    bank = (d / "unit.bin").read_bytes()
    before, after = [bank[r + HEADER :][:LENGTH] for r in (FIRST, SECOND)]
    assert after[49] == 2 and before[49] == 0
    assert [i for i in range(8, LENGTH) if before[i] != after[i]] == [49]
    # A third cold boot must reproduce Color with no mixer input.
    x = play(d, chip, "bass-recall", 1880, "110:pot:1023,860:n7@111,1660:n7^", 6)
    start = int(np.flatnonzero(x[:, 2])[0])
    recall = x[start + 5200 : start + 25400].std(axis=0)
    assert abs(recall[0] / rms[-1, 0] - 1) < 0.01
    return dict(
        key=7,
        midi=36,
        hz=[round(k, 4) for k in hertz],
        relative_db=np.round(change, 4).tolist(),
        stem_rms=np.round(rms[:, 2], 2).tolist(),
        amp_byte=49,
        recalled="Color",
    )


def check(chip, targets):
    path = OUT / chip
    path.mkdir(parents=True, exist_ok=True)
    result = dict(model=chip, sha256=hashlib.sha256(IMAGE.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["keys"] = keybed(d, chip, targets)
        result["touch"] = touch(d, chip)
        result["grid"] = grid(d, chip)
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["live"] = scenes(d, chip)
        result["together"] = together(d, chip)
        result["calibration"] = verify_cpu(d, chip)
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["amplifier"] = amplifier(d, chip)
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["draw"] = draw(d, chip)
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["widths"] = widths(d, chip)
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["noise_pairs"] = noise_pairs(d, chip)
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        result["wave_keys"] = wave_keys(d, chip)
    print(chip, len(result["keys"]), "keys", result["touch"], result["live"], flush=True)
    return result


if __name__ == "__main__":
    files = [ROOT / "docs" / f"measurements-{m}.json" for m in ("dmg", "cgb")]
    targets = []
    if all(p.exists() for p in files):
        records = [json.loads(p.read_text())["fm1_keyboard"] for p in files]
        assert records[0] == records[1] and len(records[0]) == 27
        targets = records[0]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results = list(pool.map(check, MODELS, [targets] * len(MODELS)))
    (ROOT / "docs/performance.json").write_text(json.dumps(results, indent=2) + "\n")
