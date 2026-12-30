# SPDX-License-Identifier: MPL-2.0
"""Create the self-contained A/B listening bench from our own exercises.

Input A comes exclusively from the emulator's audio callback for original
notes. Input B comes from the exact device C sources. No tracker software,
samples, save images or third-party recordings are embedded in this page.
"""

import argparse
import base64
import ctypes as ct
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np

from duet import embed
from keywaves_test import example as keywaves
from pulsesweep_test import example as pulsesweep
from noise_keys_test import example as noise_pairs
from wave_keys_test import example as wave_keys
from chipcheck import NOTES, measure as chip_measure
from bench import BUILD, CACHE, ROOT, ROM, Cartridge, capture, backend
from formats import NB, pair, rows, synth
from roundtrip import compare_notes, load_in_tracker
from notes import event_log, project
from validate import match
from analog import AMPS, low_pulse
from motion import EXERCISES, exercises, HOP, SIZE, lockup, metrics

RATE = 44100


def encode(x):
    raw = np.rint(x).astype("<i2")
    assert np.max(abs(x)) < 32767
    return base64.b64encode(raw.tobytes()).decode("ascii")


def describe(x, y):
    return [round(float(20 * np.log10(b / a)), 4) for a, b in zip(x.std(axis=0), y.std(axis=0))]


def voices(bus, start, full, song, events, model):
    # SameBoy's output mute leaves the running tracker and APU alone.
    # Repeat the *whole* performance, including the file load, on every
    # pass. A muted output still carries the common startup transient.
    def listen(channel):
        instance = Cartridge(model)
        backend.gb_solo(channel)
        _, writes = load_in_tracker(instance)
        assert np.array_equal(bus, writes), "Solo changed a bus event or trigger time"
        pcm, _ = capture()
        return pcm[start : start + len(full)].astype(float)

    silence = listen(4)
    solos = np.asarray([listen(i) - silence for i in range(4)])
    backend.gb_solo(-1)
    residual = np.sqrt(np.mean((solos.sum(axis=0) + silence - full) ** 2, axis=0))
    assert max(residual) < 2
    assert NB.play_export(song, len(song)) == 1
    NB.render_taps.restype = ct.c_void_p
    raw = np.empty((len(full), 4), dtype="<i2")
    for i in range(0, len(raw), 4096):
        n = min(len(raw) - i, 4096)
        raw[i : i + n] = np.frombuffer(ct.string_at(NB.render_taps(n), n * 8), "<i2").reshape(n, 4)

    out = []
    report = dict(
        passes_with_identical_register_log=6,
        recombined_rms_error_pcm16=np.round(residual, 4).tolist(),
        raw_usb_stems_sha256=hashlib.sha256(raw.tobytes()).hexdigest(),
        output="R",
        tap_gain=0.5,
        tracks={},
    )
    # PU2 is panned right in the example. The other three are centered.
    for ch, (name, label, desc) in enumerate(
        (
            (
                "PU1",
                "First pulse",
                "Listen for the change of duty, the short gates and the retrigger near the end of each phrase.",
            ),
            (
                "PU2",
                "Second pulse",
                "An arpeggio from the right channel. Listen to how the notes move within each row.",
            ),
            (
                "WAV",
                "Wave channel",
                "The low four-bit part. Listen to the starts of the longer notes and the silence between them.",
            ),
            (
                "NOI",
                "Noise channel",
                "Alternating drum and hat envelopes on the shift register. Compare the sharpness of the leading edges.",
            ),
        )
    ):
        a = solos[ch, :, 1]
        b = raw[:, ch].astype(float) * 0.5
        s = metrics(a, b)
        rms = lambda z: np.sqrt(np.mean(z.reshape(64, -1) ** 2, axis=1))
        s.update(
            waveform_correlation=round(float(np.corrcoef(a, b)[0, 1]), 6),
            row_rms_correlation=round(float(np.corrcoef(rms(a), rms(b))[0, 1]), 6),
        )
        report["tracks"][name] = s
        assert s["spectral_cosine"] > 0.95 and s["row_rms_correlation"] > 0.97
        out.append(
            dict(
                stem=name,
                name=label,
                lane=name,
                tag="64 rows · mono",
                desc=desc,
                rate=RATE,
                channels=1,
                data=[encode(a), encode(raw[:, ch].astype(float))],
                metric="Spectrum",
                score=s["spectral_cosine"],
                db=s["level_difference_db"],
                energy=s["row_rms_correlation"],
                raw=s["waveform_correlation"],
                lag=0,
                mode="mix",
                events=events[name]["matched"],
            )
        )
    return out, report


def performance(cart):
    # Regenerate files from the WebAssembly editor, then open the compressed
    # song with the tracker's real file menu before capturing its output.
    if cart.model == "dmg":
        subprocess.run(["node", "tests/interchange.cjs"], cwd=ROOT, check=True)
    song = project(cart.model)
    _, bus = load_in_tracker(cart)
    notes, diff = compare_notes(bus, song)
    assert not diff
    a, _ = capture()

    def first(reg):
        r = rows(bus, reg)
        return int(r[r[:, 2] >= 128][0, 0])

    starts = [first(reg) for reg in (0x14, 0x19, 0x1E, 0x23)]
    start = min(starts)
    assert start == starts[2]
    size = 338688
    x = a[start : start + size].astype(float)
    log = event_log(bus, start, cart.model)
    assert NB.play_export(song, len(song)) == 1
    y = np.concatenate([synth(n) for n in (88200, 88200, 88200, size - 3 * 88200)]).astype(float) / 256

    def profile(z):
        return np.sqrt(np.mean(z.reshape(64, -1, 2) ** 2, axis=1))

    rms = [round(float(np.corrcoef(profile(x)[:, i], profile(y)[:, i])[0, 1]), 7) for i in range(2)]
    levels = describe(x, y)
    assert min(rms) > 0.99 and max(map(abs, levels)) < 1
    report = {
        "rate": RATE,
        "samples": len(x),
        "aligned_at_first_trigger": "WAV",
        "first_register_offsets": dict(zip(("PU1", "PU2", "WAV", "NOI"), [t - start for t in starts])),
        "row_window_samples": size // 64,
        "row_rms_correlation_lr": rms,
        "level_difference_db_lr": levels,
        "registers": notes,
        "event_log": log,
        "model": cart.model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "project_sha256": hashlib.sha256(song).hexdigest(),
    }
    take = dict(
        name="Bit Test",
        lane="ALL",
        desc="The same four-channel exercise at 125 BPM. Follow the bass, listen for the short noise hits and compare the decay of the pluck.",
        rate=RATE,
        channels=2,
        data=[encode(x), encode(y)],
        metric="Row energy",
        score=min(rms),
        db=round(float(np.mean(levels)), 3),
        lag=0,
        tag="64 rows · stereo",
        mode="mix",
    )
    take["profile"] = "DMG-B" if cart.model == "dmg" else "CGB-E"
    take["rows"] = log["rows"]
    take["voices"], report["voices"] = voices(bus, start, x, song, notes, cart.model)
    return take, report


def restarts():
    """Two chip comparisons and one example of play-button sensitivity."""
    from resync_test import peak, timestamp
    from startup_test import tempo
    from formats import case

    def take(cart, name, ch, code, rate, text, bpm=128, delay=0):
        a, b = case(cart, ch=ch, code=code, fx="R", param=0x7F + rate, idle=delay, frames=75)
        start = timestamp(b, ch)[0]
        x = a[start : start + RATE, 0].astype(float)
        NB.noise_tempo(bpm)
        NB.player_model(1 if cart.model == "dmg" else 2, 0)
        y = synth(RATE)[:, 0].astype(float) / 256
        assert len(x) == len(y) == RATE
        stats = metrics(x, y)
        # Use the same 14,336-frame sustained region as resync_test.
        freq = []
        for z in (x, y):
            window = z[2048:16384]
            freq.append(peak(window - window.mean()))
        stats.update(
            key=code,
            divider=rate,
            bpm=bpm,
            delay_frames=delay,
            peak_hz=freq,
            profile="DMG-B" if cart.model == "dmg" else "CGB-E",
        )
        info = dict(
            name=name,
            lane="PU1" if ch == 0 else "WAV",
            tag=f"R{0x7F + rate:02X} · {bpm} BPM",
            desc=text,
            channels=1,
            rate=RATE,
            data=[encode(x), encode(y)],
            score=stats["spectral_cosine"],
            metric="Spectrum",
            db=stats["level_difference_db"],
            lag=0,
            profile=stats["profile"],
            windows=stats["windows"],
            mode="motion",
            restart="start" if bpm != 128 else "model",
            peak=freq,
            delay=delay,
        )
        return info, stats

    pulse, wave, phase = [], [], []
    for model in ("dmg", "cgb"):
        c = Cartridge(model)
        pulse.append(
            take(
                c,
                "Pulse restart",
                0,
                11,
                1,
                "R80 restarts the timer about 358 times a second. Switch chips while it plays. Color can advance the pulse by one extra step.",
            )
        )
        wave.append(
            take(
                c,
                "Wave restart",
                2,
                22,
                5,
                "R84 retriggers an A2 triangle every fifth interrupt. A restart can collide with wave RAM on the original Game Boy. Listen for the change in pitch.",
            )
        )
    # Keep the same tempo-edit path as resync_test. Even the time
    # spent on the Project page can affect later write latencies.
    c = Cartridge("dmg")
    for bpm in (96, 125, 152):
        tempo(c, bpm)
    for delay in (0, 6):
        phase.append(
            take(
                c,
                "Start timing",
                2,
                36,
                1,
                "One B3 triangle in DMG-B mode. Change when A presses Play. Its loudest harmonic can jump an octave. B repeats the same deterministic start.",
                152,
                delay,
            )
        )
    result = []
    report = {}
    for pair, expected in [
        (pulse, [[90, 90], [134, 134]]),
        (wave, [[215, 215], [143, 143]]),
        (phase, [[717, 358], [358, 358]]),
    ]:
        (main, a), (alternate, b) = pair
        assert [a["peak_hz"], b["peak_hz"]] == expected
        if main["restart"] == "start":
            assert main["data"][1] == alternate["data"][1]
            assert 0.70 < a["spectral_cosine"] < 0.91 and b["spectral_cosine"] > 0.99
        else:
            assert min(a["spectral_cosine"], b["spectral_cosine"]) > 0.99
        main["alternates"] = [alternate]
        result.append(main)
        report[main["name"]] = [a, b]
    return result, report


def moving_tests(cart):
    yield from exercises(cart, "dmg", [*EXERCISES, lockup("dmg"), lockup("dmg", 1)])
    # Creating a cartridge replaces the global emulator state. Finish the
    # DMG stimuli first and isolate the CGB check in the final pass.
    yield from exercises(Cartridge("cgb"), "cgb", [lockup("cgb"), lockup("cgb", 1)])


def amplifier_test(cart):
    x, _, bus = pair(cart, ch=0, code=1, duty=2, env=0xA0)
    assert int(rows(bus, 0x12)[0, 2]) == 0xA8
    variants = []
    checks = {}
    for i, name in enumerate(AMPS):
        y = low_pulse(i)
        score = float(np.corrcoef(x[5000:33000], y[5000:33000])[0, 1])
        db = float(20 * np.log10(y[5000:33000].std() / x[5000:33000].std()))
        checks[name] = {"waveform_correlation": round(score, 7), "level_change_db": round(db, 5)}
        variants.append(
            dict(
                name="Low pulse",
                lane="PU1",
                tag="65.41 Hz",
                amp=name,
                desc="The lowest pulse at 50% duty. A stays on LSDj in DMG-B. Change the output on B "
                "to hear the difference in bass. On the FM-1 mixer, hold SEL and turn K4.",
                rate=RATE,
                channels=1,
                data=[encode(x) if not i else None, encode(y)],
                score=score,
                db=db,
                metric="Waveform",
                lag=0,
                mode="amp",
            )
        )
    assert checks["DMG"]["waveform_correlation"] > 0.98
    assert checks["Color"]["level_change_db"] < checks["Pocket"]["level_change_db"] < -1.0
    variants[0]["alternates"] = variants[1:]
    return variants[0], checks


def clips(cart):
    take, report = performance(cart)
    single = chip_measure(ROOT / "docs/chipcheck.json")
    tests = [
        (
            "Square",
            "PU1",
            "50% duty",
            "A4 at half duty. Compare the leading edge and the ring after each transition.",
            dict(ch=0, code=34, duty=2),
        ),
        (
            "Narrow pulse",
            "PU1",
            "12.5% duty",
            "The same timer at one-eighth duty. Shorter pulses put more energy into upper harmonics.",
            dict(ch=0, code=34, duty=0),
        ),
        (
            "Second pulse",
            "PU2",
            "25% duty",
            "A sustained note on the second pulse channel. No hardware sweep is active.",
            dict(ch=1, code=34, duty=1),
        ),
        (
            "Four-bit wave",
            "WAV",
            "32 samples",
            "A3 played from the same hand-entered triangle in wave RAM. The staircase has sixteen levels.",
            dict(ch=2, code=34),
        ),
        (
            "Long noise",
            "NOI",
            "15-bit LFSR",
            "A long register sequence with periodic clock steps. The high frequencies reveal the different output filters.",
            dict(ch=3, code=55),
        ),
        (
            "Short noise",
            "NOI",
            "7-bit LFSR",
            "The shorter register repeats quickly enough to give the hiss a definite pitch.",
            dict(ch=3, code=115),
        ),
        (
            "Fast noise",
            "NOI",
            "NR43 00",
            "The fastest noise clock is a demanding case for filtering and phase alignment.",
            dict(ch=3, code=60),
        ),
    ]
    output = [take]
    for index, (name, lane, tag, desc, settings) in enumerate(tests):
        ref_name, ch, note, duty, _ = NOTES[index]
        assert (name, settings["ch"], settings["code"], settings.get("duty", 2)) == (ref_name, ch, note, duty)
        versions = []
        for model, profile in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
            sounds, results = single[model][index]
            for source in ("tracker", "direct"):
                stats = results[source + "_to_nibble"]
                control = results["tracker_to_direct"]
                versions.append(
                    dict(
                        name=name,
                        lane=lane,
                        tag=tag,
                        desc=desc,
                        channels=1,
                        rate=RATE,
                        data=[
                            encode(sounds[source]),
                            encode(sounds["nibble"]) if source == "tracker" else None,
                        ],
                        score=stats["correlation"],
                        raw=stats["unshifted_correlation"],
                        control=control["correlation"],
                        source=source,
                        profile=profile,
                        metric="Waveform",
                        db=stats["level_difference_db"],
                        lag=stats["reference_lag_samples"],
                        mode="tone",
                    )
                )
        versions[0]["alternates"] = versions[1:]
        output.append(versions[0])
    # The previous passes leave the CGB model loaded.
    cart = Cartridge("dmg")
    bass, report["amplifiers"] = amplifier_test(cart)
    report["motion"] = dict(rate=RATE, fft_size=SIZE, hop=HOP, tests={})
    for name, lane, tag, desc, x, y, stats in moving_tests(cart):
        stats["profile"] = "CGB-E" if name.startswith("Short CGB") else "DMG-B"
        report["motion"]["tests"][name] = stats
        if name == "Short DMG":
            # The short register can lock until another trigger. Both
            # signals have to play first and go quiet on the same tick.
            for signal in (x, y):
                assert np.std(signal[:16000]) > 3000 and np.std(signal[-11025:]) < 1
            ends = [int(np.flatnonzero(np.abs(signal) > 450)[-1]) for signal in (x, y)]
            assert abs(ends[0] - ends[1]) <= 3 and stats["spectral_cosine"] > 0.99
            stats["last_above_450"] = ends
        else:
            assert stats["spectral_cosine"] > (0.75 if lane == "NOI" else 0.95)
        if name.startswith("Short CGB") or name.endswith(" SAFE"):
            assert np.std(x[-11025:]) > 3000 and np.std(y[-11025:]) > 3000
            assert stats["spectral_cosine"] > 0.95
        output.append(
            dict(
                name=name,
                lane=lane,
                tag=tag,
                desc=desc,
                channels=1,
                rate=RATE,
                data=[encode(x), encode(y)],
                score=stats["spectral_cosine"],
                metric="Spectrum",
                db=stats["level_difference_db"],
                lag=0,
                profile=stats["profile"],
                windows=stats["windows"],
                mode="motion",
            )
        )
        if name.startswith("Short "):
            if name.endswith(" SAFE"):
                take = output.pop()
                take["name"] = name.removesuffix(" SAFE")
                take["pitch"] = "SAFE"
                assert take["profile"] == output[-1]["profile"]
                output[-1]["alternates"] = [take]
            else:
                output[-1]["pitch"] = "FREE"
    examples, report["restarts"] = restarts()
    output.extend(examples)
    output.append(keywaves(encode))
    output.append(bass)
    output.append(pulsesweep(encode))
    output.append(noise_pairs(encode))
    output.append(wave_keys(encode))
    return output, report


def assemble(out):
    if (
        hashlib.sha256(ROM.read_bytes()).hexdigest()
        != "511467aef585d531a0cdb53bbc53f17f15c5ce8297d1ea39aa184f78ed0e5251"
    ):
        raise SystemExit("This measurement fixture requires unmodified LSDj 9.4.2.")
    takes, report = clips(Cartridge("dmg"))
    takes[0]["color"], color = performance(Cartridge("cgb"))
    docs = ROOT / "docs"
    (docs / "mix-cgb.json").write_text(json.dumps(color, indent=2) + "\n")
    (docs / "mix-dmg.json").write_text(json.dumps(report, indent=2) + "\n")
    specs = json.loads((docs / "dmg-01.json").read_text())
    write_bench(takes, specs, out)
    print(
        out, out.stat().st_size, "bytes", report["row_rms_correlation_lr"], report["level_difference_db_lr"]
    )


def write_bench(takes, specs, out):
    """Use the same assembly for a fresh reference run and a view-only check."""
    subprocess.run([ROOT / "tools/check-gates"], cwd=ROOT, check=True)
    gates = (ROOT / "build/gates/view.json").read_text()
    assert [t["name"] for t in takes[1:8]] == [t["name"] for t in json.loads(gates)[:7]]
    web = ROOT / "web"
    page = embed((web / "compare.html").read_text(), ROOT, CACHE)
    fonts = CACHE / "base/web/fonts"
    for w in (400, 600):
        font = base64.b64encode((fonts / f"Barlow-{w}.woff2").read_bytes()).decode("ascii")
        page = page.replace(f"FONT_{w}", font)
    page = page.replace("/* SCOPE_JS */", (web / "scope.js").read_text())
    page = page.replace("/* ROW_STYLE */", (web / "rows.css").read_text())
    page = page.replace("/* ROW_JS */", (web / "rows.js").read_text())
    page = page.replace("/* SWEEP_JS */", (web / "sweep.js").read_text())
    page = page.replace("/* CONTACT_JS */", (web / "contacts.js").read_text())
    page = page.replace("/* COMPARE_JS */", (web / "compare.js").read_text())
    page = page.replace("/* PIN_JS */", (web / "pins.js").read_text())
    page = page.replace("/* PIN_STYLE */", (web / "pins.css").read_text())
    page = page.replace("BUILT_GATES", gates)
    page = page.replace("/* CAPTURE_JS */", (web / "capture.js").read_text())
    page = page.replace("/* CHIP_JS */", (web / "chipfile.js").read_text())
    page = page.replace("BUILT_TAKES", json.dumps(takes, separators=(",", ":")))
    page = page.replace("BUILT_HARDWARE", json.dumps(specs))
    page = page.replace("BUILT_OFL", (fonts / "OFL.txt").read_text().replace("--", "- -"))
    out.parent.mkdir(exist_ok=True)
    out.write_text(page)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "release/Compare.html")
    assemble(ap.parse_args().out)
