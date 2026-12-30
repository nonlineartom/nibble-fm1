# SPDX-License-Identifier: MPL-2.0
"""Native USB tests. Simulate the computer AND FM-1 using fm1-live's USB bus.

Do not open a MIDI port. Drive the on-chip controller exclusively from an
event script, using the pinned companion's packet codec. Send two exports
from the browser to the image, then check the bytes on a separate boot.
"""

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import sys
import tempfile
import zlib

import numpy as np
from PIL import Image
from chip import alignment
from power import CACHE, LIVE, ROOT, IMAGE
from stems import pcm
from stress import read_text

sys.path.insert(0, str(CACHE / "base/tools"))
import fm1_companion as sx

OUT = ROOT / "build/usb"
MODELS = ("p25q80", "uc25hq80")


def boot(folder, chip, name, ms, keys, messages, channels, *, reader=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FM1_")}
    schedule = folder / "midi.txt"
    schedule.write_text(";".join(f"{t}:{bytes(pkt).hex()}" for t, pkt in messages))
    env.update(FM1_BENCH_KEYS=keys, FM1_USB_SEND="@midi.txt", FM1_USB_WAV="capture.pcm")
    capture = folder / "capture.pcm"
    capture.unlink(missing_ok=True)
    result = sp.run(
        [
            LIVE,
            "--fwsc",
            IMAGE,
            "--midi",
            "none",
            "--flash-chip",
            chip,
            "--flash",
            "unit.bin",
            "--shot",
            str(ms),
            "--lcd-only",
            "--usb",
        ],
        cwd=folder,
        env=env,
        text=True,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        timeout=120,
    )
    log = result.stdout
    dest = OUT / chip
    (dest / (name + ".log")).write_text(log)
    assert result.returncode == 0, log[-500:]
    assert 'Configured { product: "Nibble FM-1"' in log
    info = re.search(
        r"usb audio: (\d+) ch at 44100 Hz, (\d+) samples in (\d+) packets \((\d+) empty, (\d+) of them underruns\)",
        log,
    )
    assert info
    n, total, packets, empty, underruns = map(int, info.groups())
    assert n == channels and packets > 500 and empty == underruns == 0
    actual = np.fromfile(capture, dtype="<i2")
    assert len(actual) == total
    with Image.open(folder / "work/lcd.ppm") as pic:
        screen = pic.convert("RGB")
    screen.save(dest / (name + ".png"))
    if reader:
        answers = [bytes.fromhex(m) for m in re.findall(r"usb in:[ \t]*(.*)", log)]
        stats = dict(
            channels_at_end=n,
            packets=packets,
            empty=empty,
            underruns=underruns,
            requests=len(messages),
            responses=len(answers),
        )
        return stats, log, actual, answers, screen
    answers = []
    for incoming in re.findall(r"usb in:[ \t]*(.*)", log):
        frame = sx.decode(bytes.fromhex(incoming))
        assert frame
        answers.append(frame)
    expected = [sx.decode(pkt) for _, pkt in messages if pkt[0] == 240]
    assert len(answers) == len(expected), (name, len(expected), len(answers))
    for (cmd, data), (reply, body) in zip(expected, answers):
        assert cmd == reply
        if cmd == sx.FILES:
            assert body[:4] == data[:1] + bytes([sx.ST_OK]) + data[1:3], (
                name,
                body[:4],
            )
        else:
            assert cmd == sx.HELLO and b"FM-1_74200\0NIBBLE\0" in body
    stats = dict(
        channels_at_end=n,
        packets=packets,
        empty=empty,
        underruns=underruns,
        requests=len(expected),
        responses=len(answers),
        reconnects=log.count("usb: Detached"),
    )
    return stats, log, actual, [b for _, b in answers], screen


def file_op(slot, op, body=b""):
    return sx.INST.frame(sx.FILES, struct.pack("<BH", op, slot) + body)


def render_hit():
    exe = OUT / "usb_render"
    sp.run(
        [
            "cc",
            "-std=c99",
            "-O2",
            "-ffp-contract=off",
            "-Ifm1",
            "tests/usb_render.c",
            "fm1/engine.c",
            "fm1/project.c",
            "fm1/tone.c",
            "-lm",
            "-o",
            exe,
        ],
        cwd=ROOT,
        check=True,
    )
    data = (ROOT / "build/browser/fromcart.nbk").read_bytes()
    ref = np.frombuffer(sp.check_output([exe], input=data), dtype="<i2")
    assert len(ref) == 6144 and np.max(abs(ref)) > 500
    tail = np.frombuffer(sp.check_output([exe, "F"], input=data), dtype="<i2")
    assert len(tail) == 120320 and np.max(abs(tail[110000:112000])) > 500
    return ref, tail


def check_hit(folder, chip, ref, tail=False):
    q = [
        (1190, bytes.fromhex("c00b")),
        (1450, bytes.fromhex("90357f")),
        (1650, bytes.fromhex("803500")),
    ]
    keys = "100:pot:1023,920:e1:2,1800:GLO,1930:GLO^"
    if tail:
        q = [
            (1190, bytes.fromhex("c00b")),
            (1450, bytes.fromhex("90437f")),
            (4250, bytes.fromhex("804300")),
        ]
        keys = "100:pot:1023,920:e1:2,4470:GLO,4600:GLO^"
    stats, log, raw, _, screen = boot(
        folder, chip, "kit-tail" if tail else "kit", 5050 if tail else 2290, keys, q, 6
    )
    assert stats["reconnects"] == 0 and "flash: 0 erases" in log
    text = read_text(screen, 7, 199, 23)
    assert re.search(r"XRUN 0\b", text), text
    data = raw.reshape(-1, 6)
    assert np.array_equal(data[:, 0], data[:, 1]) and np.any(data[:, 0])
    assert not data[:, [2, 3, 5]].any()
    wav = data[:, 4]
    lag = int(np.flatnonzero(wav)[0] - np.flatnonzero(ref)[0])
    mismatches = int((wav[lag : lag + len(ref)] != ref).sum())
    assert lag > 28000 and mismatches == 0 and not wav[lag + len(ref) :].any(), (
        lag,
        mismatches,
    )
    stats.update(
        patch=11,
        midi_note=67 if tail else 53,
        lag_samples=lag,
        verified_samples=len(ref),
        mismatches=0,
        xruns=0,
    )
    return stats


def check_clock(folder, chip, source):
    # Distinct tempos with both ports active. PU2's first note in the
    # exercise starts twelve ticks (two rows) after WAV. A stop from
    # the wrong port lands between them, then the correct stop arrives.
    trs = source == "trs"
    step = 27 if trs else 14
    active = [(1800, 0xFA)] + [(1860 + step * i, 0xF8) for i in range(16)] + [(2400, 0xFC)]
    stray = [(1450, 0xFA), (1500, 0xF8), (1540, 0xF8), (1700, 0xFC), (1950, 0xFC)]
    jack, cable = (active, stray) if trs else (stray, active)
    keys = f"100:pot:1023,800:GLO,920:GLO^,1030:e0:1,1240:e2:{3 if trs else 2}"
    keys += "".join(f",{t}:m{value:02x}" for t, value in jack)
    messages = [(t, bytes([value])) for t, value in cable]
    stats, log, raw, _, screen = boot(folder, chip, source, 2750, keys, messages, 6)
    assert stats["reconnects"] == 0 and "flash: 0 erases" in log
    text = read_text(screen, 7, 199, 23)
    assert re.search(r"XRUN 0\b", text), text
    data = raw.reshape(-1, 6)

    def onsets(pcm):
        return [int(np.flatnonzero(abs(track.astype(int)) > 100)[0]) for track in pcm.T]

    ref = sp.check_output([OUT / "usb_render", str(step)])
    controlled = onsets(np.frombuffer(ref, dtype="<i2").reshape(-1, 4))
    starts = onsets(data[:, 2:])
    # Measure the extra silence due to DAC, duty, delay and filtering
    # instead of assuming the first transition falls on the beat.
    interval = int(round(44.1 * step * 12))
    extra = controlled[1] - controlled[2] - interval
    delta = (starts[1] - starts[2] - extra) / 44.1
    assert min(starts) > 56000 and max(starts) < 85000, starts
    assert abs(delta - 12 * step) < 1, (source, starts, controlled, delta)
    assert not np.any(data[-5000:]), "Stop should have silenced all six channels"
    stats.update(
        tick_ms=step,
        expected_two_rows_ms=step * 12,
        observed_two_rows_ms=round(delta, 3),
        start_frames=starts,
        ideal_clock_start_frames=controlled,
        intrinsic_difference_samples=extra,
        ignored_other_port=True,
        stopped=True,
        xruns=0,
    )
    return stats


def check_reader(folder, chip):
    # All SysEx is confined to the virtual board. The reader asks for the
    # whole row, turns knobs, requests a second report, then disconnects.
    def packet(command, extra=b""):
        return bytes([0xF0, 0x7D, 0x53, 0x52, command]) + extra + b"\xf7"

    keys = (
        "100:pot:820,1400:e0:1,1660:e0:-1,1980:e2:1,2240:ENV,2380:ENV^,"
        "2600:e3:1,3410:HOME,3560:HOME^,3750:e0:2"
    )
    q = [
        (930, packet(1, b"\x01")),
        (1210, packet(3)),
        (2940, packet(3)),
        (3180, packet(2)),
    ]
    stats, _, _, answers, _ = boot(folder, chip, "reader", 4100, keys, q, 2, reader=True)
    speech = []
    for frame in answers:
        assert frame[:4] == b"\xf0\x7d\x53\x52" and frame[-1] == 247
        assert all(b < 128 for b in frame[1:-1])
        if frame[4] == 1:
            assert frame[5] == 1 and frame[6:-1].startswith(b"NIBBLE ")
            assert frame[6:-1].split(b"\0")[1:] == [b""]
        else:
            assert frame[4] == 16
            speech.append(frame[6:-1].decode("ascii"))
    assert len(answers) == len(speech) + 1 and answers[0][4] == 1
    combined = "\n".join(speech)
    assert combined.count("Phrase 00 Pulse 1 row 00 C 4 instrument 00") >= 2, combined
    assert "row 01 blank" in combined and "C sharp 4" in speech and "DUTY 50%" in speech
    assert "Instrument 00 PLUCK group 1 TYPE PULSE DUTY 50%" in combined
    assert "Song" not in combined
    stats["speech"] = speech
    # Turn the actual K3, K4 and ALGO controls, change to a two-hit
    # instrument, then enter a table. Refresh HELLO before the five
    # second reader timeout and verify the final LCD independently.
    keys = "100:pot:820,1280:e4:-7,1660:e5:-1,1910:SEL,2100:e5:8,2450:SEL^"
    keys += ",3010:e1:2,3360:e3:2,3710:e2:1,3900:e4:-7,4200:e5:-10,4500:SEL,4690:e5:8,5070:SEL^"
    keys += ",5750:ARP,5880:ARP^,6050:e4:2,6210:e5:2,6500:SEL,6700:e5:15,7050:SEL^"
    q = [
        (930, packet(1, b"\x01")),
        (2860, packet(3)),
        (4900, packet(1, b"\x01")),
        (5540, packet(3)),
        (7520, packet(3)),
        (7840, packet(2)),
    ]
    trial, _, _, answers, pic = boot(folder, chip, "reader-chance", 8040, keys, q, 2, reader=True)
    lines = [msg[6:-1].decode("ascii") for msg in answers if msg[4] == 16]
    for phrase in (
        "B88 CHANCE NOTE X OR Y 78.2%",
        "B88 CHANCE LEFT 53.3% RIGHT 53.3%",
        "BF2 CHANCE HOP TO 02 15/16 93.8%",
    ):
        assert any(phrase in line and "Stopped Tempo" in line for line in lines), lines
    trial["lcd"] = " ".join(read_text(pic, 6, 230, 36).split())
    assert trial["lcd"] == "HOP TO 02 15/16 93.8%"
    trial["speech"] = lines
    stats["chance"] = trial
    # Switch to R and use SEL to set its upper nibble to eight.
    keys = "100:pot:820,1280:e4:5,1660:e5:-9,1910:SEL,2100:e5:8,2450:SEL^"
    q = [(930, packet(1, b"\x01")), (3170, packet(3)), (3590, packet(2))]
    trial, _, _, answers, pic = boot(folder, chip, "reader-resync", 3800, keys, q, 2, reader=True)
    lines = [msg[6:-1].decode("ascii") for msg in answers if msg[4] == 16]
    assert any("R80 RESYNC DIVIDE BY 1 358.4 HZ" in x and "Stopped Tempo" in x for x in lines), lines
    trial["lcd"] = " ".join(read_text(pic, 6, 230, 36).split())
    assert trial["lcd"] == "DIVIDE BY 1 358.4 HZ", trial["lcd"]
    trial["speech"] = lines
    stats["resync"] = trial
    return stats


def capture_color(folder, chip):
    # On a fresh boot select the fourth row of GLO and turn K4 one
    # detent from DMG to CGB. The amplifier remains at its default.
    keys = "100:pot:1023,800:GLO,940:GLO^,1100:e0:3,1260:e5:1,1530:PLAY,1680:PLAY^"
    keys += ",1900:e0:1"
    status, log, samples, _, screen = boot(folder, chip, "color", 9720, keys, [], 6)
    assert status["reconnects"] == 0 and "flash: 0 erases" in log
    text = read_text(screen, 7, 199, 23)
    assert re.search(r"XRUN 0\b", text), text
    pcm = samples.astype("<i2").tobytes()
    (OUT / chip / "color.pcm").write_bytes(pcm)
    return dict(**status, xruns=0, sha256=hashlib.sha256(pcm).hexdigest())


def check_pattern(folder, chip, color, kind="chance"):
    # Duplicate the virtual flash. Upload the test project via the simulated
    # cable, select it on the next boot and run it twice without a reset.
    name = kind + ("-cgb" if color else "-dmg")
    test = {"resync": "R", "chance": "B", "manual": "W"}[kind] + ("C" if color else "")
    fixture = sp.check_output([OUT / "usb_render", test])
    proj = fixture[:32536]
    ref = np.frombuffer(fixture[32536:], dtype="<i2").reshape(2, 84480, 4)
    assert proj[:4] == b"NIB1" and np.all(ref.std(axis=1) > 10)
    changed = (ref[0] != ref[1]).sum(axis=0)
    if kind != "chance":
        assert not changed.any()
    else:
        assert np.min(changed) > 100
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        d = Path(tmp)
        (d / "work").mkdir()
        (d / "unit.bin").write_bytes((folder / "unit.bin").read_bytes())
        jobs = [
            (820, file_op(0, sx.OP_LIST)),
            (930, file_op(0, sx.OP_BEGIN, struct.pack("<II", len(proj), zlib.crc32(proj)))),
        ]
        t = 1320
        for off in range(0, len(proj), 512):
            jobs.append((t, file_op(0, sx.OP_DATA, struct.pack("<I", off) + proj[off : off + 512])))
            t += 30
        jobs.append((t, file_op(0, sx.OP_COMMIT)))
        uploaded, *_ = boot(d, chip, name + "-write", t + 600, "100:pot:560", jobs, 6)
        keys = "100:pot:850,1010:PLAY,1140:PLAY^,3410:PLAY,3540:PLAY^,4150:GLO,4280:GLO^"
        status, log, raw, _, screen = boot(d, chip, name, 5950, keys, [], 6)
        assert "flash: 0 erases" in log and status["reconnects"] == 0 and uploaded["reconnects"] == 0
        text = read_text(screen, 7, 199, 23)
        assert re.search(r"XRUN 0\b", text), text
        audio = raw.reshape(-1, 6)[:, 2:].astype(float)
        runs = []
        for phase, target in enumerate(ref):
            window = audio[phase * 105840 : phase * 105840 + 145000]
            comp = alignment(window, target.astype(float))
            lag = comp["lag_samples"]
            x = window[lag : lag + len(target)]
            errors = (x != target).sum(axis=0)
            assert not errors.any(), (name, phase, errors, lag)
            runs.append(
                dict(
                    samples_per_track=len(target),
                    lag=lag + phase * 105840,
                    mismatches=errors.tolist(),
                    sha256=hashlib.sha256(x.astype("<i2").tobytes()).hexdigest(),
                )
            )
        return dict(
            **status,
            project_sha256=hashlib.sha256(proj).hexdigest(),
            transferred=len(proj),
            changed=changed.tolist(),
            passes=runs,
        )


def check(chip, hit):
    path = OUT / chip
    path.mkdir(parents=True, exist_ok=True)
    package = hashlib.sha256(IMAGE.read_bytes()).hexdigest()
    files = {
        slot: (ROOT / "build/browser" / name).read_bytes()
        for slot, name in [(1, "test.nib"), (4, "fromcart.nbk")]
    }
    assert len(files[1]) == 32536 and len(files[4]) == 16392
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        folder = Path(tmp)
        (folder / "work").mkdir()
        # Start from the emulator's seeded image. Verify the whole flash,
        # including bytes outside the app's declared write windows.
        boot(folder, chip, "pristine", 1320, "210:pot:830", [], 2)
        pristine = (folder / "unit.bin").read_bytes()
        reader = check_reader(folder, chip)
        assert pristine == (folder / "unit.bin").read_bytes()
        kit_banks = (0xE7000, 0xF2000)
        for address in kit_banks:
            assert pristine[address : address + 0x5000] == b"\xff" * 0x5000
        # No transport. A single MIDI note must reach USB audio in stereo.
        q = [
            (800, sx.INST.frame(sx.HELLO)),
            (1000, bytes.fromhex("90457F")),
            (1300, bytes.fromhex("804500")),
        ]
        t = 1500
        # A second upload must populate the other side of the pair.
        for i, data in [*files.items(), (4, files[4])]:
            q.append((t, file_op(i, sx.OP_LIST)))
            q.append(
                (
                    t + 110,
                    file_op(i, sx.OP_BEGIN, struct.pack("<II", len(data), zlib.crc32(data))),
                )
            )
            t += 390
            for offset in range(0, len(data), 512):
                q.append(
                    (
                        t,
                        file_op(
                            i,
                            sx.OP_DATA,
                            struct.pack("<I", offset) + data[offset : offset + 512],
                        ),
                    )
                )
                t += 30
            q.append((t, file_op(i, sx.OP_COMMIT)))
            t += 500
        write, log, raw, _, _ = boot(folder, chip, "write", t, "100:pot:820", q, 2)
        assert write["reconnects"] == 0
        stereo = raw.reshape(-1, 2).astype(float)
        assert np.array_equal(stereo[:, 0], stereo[:, 1])
        start = int(np.flatnonzero(stereo[:, 0])[0])
        assert 17000 < start < 31000 and not np.any(stereo[start + 19000 :])
        wave = stereo[start + 500 : start + 8000, 0]
        fft = abs(np.fft.rfft((wave - wave.mean()) * np.hanning(len(wave)), 262144))
        frequency = round(44100 * int(fft.argmax()) / 262144, 4)
        # LSDj 9.4.2 PU1 note 34: NR13/NR14 set period 298. The
        # separate published DMG pulse calibration uses 297, one tick up.
        target = 131072 / 298
        assert abs(frequency - target) < 44100 / 262144 and wave.std() > 100, frequency
        write.update(midi_note=69, expected_hz=round(target, 5), frequency_hz=frequency)
        # Cold boot. Read both objects back, including their lengths, CRCs and offsets.
        q = []
        t = 820
        for i, data in files.items():
            q.append((t, file_op(i, sx.OP_SUM)))
            t += 180
            for offset in range(0, len(data), 256):
                q.append((t, file_op(i, sx.OP_READ, struct.pack("<IH", offset, 256))))
                t += 25
        before = (folder / "unit.bin").read_bytes()
        permitted = bytearray(pristine)
        permitted[0xA7000:0xAF000] = before[0xA7000:0xAF000]
        for address in kit_banks:
            assert before[address : address + 4] == b"FMF1", hex(address)
            permitted[address : address + 0x5000] = before[address : address + 0x5000]
            for base in range(address, address + 0x5000, 4096):
                assert before[base + 0xF00 : base + 0xF08] == b"\xff" * 8, hex(base)
        assert before == permitted, [
            hex(i) for i in range(0, len(before), 4096) if before[i : i + 4096] != permitted[i : i + 4096]
        ]
        write.update(other_flash_unchanged=True, bank_copies=2, guard_pages=10)
        read, log, _, responses, _ = boot(folder, chip, "read", t + 220, "100:pot:360", q, 2)
        assert before == (folder / "unit.bin").read_bytes() and "flash: 0 erases" in log
        for i, data in files.items():
            frames = [r for r in responses if struct.unpack_from("<H", r, 2)[0] == i]
            assert frames[0][4:] == struct.pack("<II", len(data), zlib.crc32(data))
            restored = bytearray()
            for msg in frames[1:]:
                assert struct.unpack_from("<I", msg, 4)[0] == len(restored)
                restored.extend(msg[8:])
            assert restored == data
        read.update(verified_project_bytes=len(files[1]), verified_kit_bytes=len(files[4]))
        # Change the audio interface with actual panel events. The trace across
        # reconfiguration contains two different frame widths. Do not combine them.
        setup, log, _, _, _ = boot(
            folder,
            chip,
            "select",
            3420,
            "100:pot:820,800:GLO,930:GLO^,1030:e0:4,1410:SEL,1540:e2:1,1700:SEL^,2080:SAVE,2230:SAVE^",
            [],
            6,
        )
        assert setup["reconnects"] == 1 and log.count('Configured { product: "Nibble FM-1"') == 2
        play, log, raw, _, screen = boot(
            folder,
            chip,
            "six",
            9000,
            "100:pot:1023,1010:PLAY,1160:PLAY^,1300:GLO,1410:GLO^",
            [],
            6,
        )
        assert play["reconnects"] == 0
        assert "flash: 0 erases" in log
        text = read_text(screen, 7, 199, 23)
        assert re.search(r"XRUN 0\b", text), text
        ref = pcm("browser", "six", 6).astype(float)
        audio = raw.reshape(-1, 6).astype(float)
        comp = alignment(audio, ref)
        lag = comp["lag_samples"]
        x = audio[lag : lag + len(ref)]
        assert comp["left"] > 0.99999 and comp["right"] > 0.99999
        gain = x[:, :2].std(axis=0) / ref[:, :2].std(axis=0)
        assert np.all(abs(1 - gain) < 0.01)
        mismatch = (x[:, 2:] != ref[:, 2:]).sum(axis=0)
        assert not mismatch.any(), mismatch
        play.update(
            comp,
            xruns=0,
            stem_mismatches=mismatch.tolist(),
            mix_gain=gain.round(7).tolist(),
        )
        (path / "mix.pcm").write_bytes(x.astype("<i2").tobytes())
        chance = {k: check_pattern(folder, chip, k == "cgb") for k in ("dmg", "cgb")}
        resync = {k: check_pattern(folder, chip, k == "cgb", "resync") for k in ("dmg", "cgb")}
        manual = {k: check_pattern(folder, chip, k == "cgb", "manual") for k in ("dmg", "cgb")}
        color = capture_color(folder, chip)
        kit = check_hit(folder, chip, hit[0])
        tail = check_hit(folder, chip, hit[1], True)
        clocks = {source: check_clock(folder, chip, source) for source in ("usb", "trs")}
    return dict(
        model=chip,
        sha256=package,
        write=write,
        read=read,
        reader=reader,
        select=setup,
        play=play,
        color=color,
        chance=chance,
        resync=resync,
        manual=manual,
        kit=kit,
        kit_tail=tail,
        clocks=clocks,
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    hit = render_hit()
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        result = list(pool.map(check, MODELS, [hit] * len(MODELS)))
    print(result)
    (ROOT / "docs/usb.json").write_text(json.dumps(result, indent=2) + "\n")
