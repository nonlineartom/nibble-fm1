# SPDX-License-Identifier: MPL-2.0
"""Measure the actual pi32v2 mix against the tracker capture distributed for listening.

Read the full FM-1 capture taken during the scripted panel test. Use the
one delay already selected against the offline mix, never a second alignment
against the Game Boy. Keep the complete speaker level including pot position.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path

import numpy as np

from chip import audio, alignment
from stems import pcm

BASE = Path(__file__).resolve().parents[1]
RAW = BASE / "build/chips/uc25hq80/device.wav"


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frames(samples):
    return np.sqrt(np.mean(samples.reshape(64, -1, 2) ** 2, axis=1))


def correlation(x, y):
    return [round(float(np.corrcoef(a, b)[0, 1]), 8) for a, b in zip(x.T, y.T)]


def magnitudes(signal):
    block = np.lib.stride_tricks.sliding_window_view(signal, 1024)[::256]
    block = (block - block.mean(axis=1, keepdims=True)) * np.hanning(1024)
    return np.abs(np.fft.rfft(block, axis=1)[:, 1:])


def spectrum(x, y):
    f, g = magnitudes(x), magnitudes(y)
    return round(float((f * g).sum() / np.sqrt((f * f).sum() * (g * g).sum())), 7)


def compare(a, b):
    return dict(
        rms_correlation_by_row=correlation(frames(a), frames(b)),
        spectral_cosine=[spectrum(x, y) for x, y in zip(a.T, b.T)],
        raw_waveform_correlation=correlation(a, b),
        relative_db=[round(float(t), 5) for t in 20 * np.log10(b.std(axis=0) / a.std(axis=0))],
    )


def color_capture(pair, evidence, ports, digest, target):
    """Check the browser, six-channel USB and MASTER 850 speaker takes against the Color reference."""
    assert pair["profile"] == "CGB-E" and evidence["model"] == "cgb"
    assert pair["rows"] == evidence["event_log"]["rows"]
    x, y = [
        np.frombuffer(base64.b64decode(v, validate=True), "<i2").reshape(-1, 2).astype(float)
        for v in pair["data"]
    ]
    assert len(x) == len(y) == 338688
    voices = pair["voices"]
    assert [v["stem"] for v in voices] == ["PU1", "PU2", "WAV", "NOI"]
    solo = np.column_stack(
        [np.frombuffer(base64.b64decode(v["data"][1], validate=True), "<i2") for v in voices]
    )
    shape = hashlib.sha256(solo.tobytes()).hexdigest()
    assert shape == evidence["voices"]["raw_usb_stems_sha256"]
    previous = None
    runs = []
    for port in ports:
        path = BASE / "build/usb" / port["model"] / "color.pcm"
        meta = port["color"]
        assert meta["xruns"] == meta["underruns"] == 0
        assert checksum(path) == meta["sha256"] and port["sha256"] == digest
        usb = np.fromfile(path, "<i2").reshape(-1, 6)
        scan = alignment(usb[:, :2].astype(float), y)
        at = scan["lag_samples"]
        captured = usb[at : at + len(y)]
        assert np.array_equal(solo, captured[:, 2:])
        assert previous is None or np.array_equal(previous, captured)
        previous = captured
        runs.append(dict(model=port["model"], capture_sha256=meta["sha256"], **scan))
    path = RAW.parent.parent / "uc25hq80-color/device.wav"
    assert digest == target["sha256"] == (path.parent / "package.sha256").read_text()
    assert checksum(BASE / "build/browser/color.nib") == evidence["project_sha256"]
    six = pcm("browser", "color-six", 6)
    browser = pcm("browser", "color", 2)
    assert np.array_equal(six[:, :2], browser) and np.array_equal(six[:, 2:], solo)
    delta = np.max(abs(browser - y))
    assert delta <= 1
    full = audio(path)
    delay = target["simulator_comparison"]["lag_samples"]
    speaker = full[delay : delay + len(y)]
    assert len(speaker) == target["simulator_comparison"]["samples"] == len(y)
    native = compare(x, speaker)
    direct = compare(x, y)
    pure = compare(y, speaker)
    usb_mixer = compare(y, previous[:, :2].astype(float))
    assert min(native["rms_correlation_by_row"]) > 0.99
    assert min(pure["raw_waveform_correlation"] + usb_mixer["raw_waveform_correlation"]) > 0.9999
    assert np.max(abs(np.array(pure["relative_db"]) + 3.24845)) < 0.001
    for port in ports:
        expected = 20 * np.log10(port["play"]["mix_gain"])
        assert np.max(abs(expected - usb_mixer["relative_db"])) < 0.0001
    assert (
        np.max(abs(np.array(direct["rms_correlation_by_row"]) - evidence["row_rms_correlation_lr"])) < 0.0001
    )
    gain = float(np.sum(y * speaker) / np.sum(y * y))
    diff = y * gain - speaker
    return speaker, dict(
        source="UC25HQ80, CPU emulator speaker output, Color selected on GLO. No physical hardware.",
        package_sha256=digest,
        wav_sha256=checksum(path),
        project_sha256=evidence["project_sha256"],
        reference_sha256=evidence["reference_sha256"],
        pot=850,
        rate_hz=44100,
        listening_page_stems_sha256=shape,
        verified_usb_samples=int(solo.size),
        usb=runs,
        usb_mixer=usb_mixer,
        browser_peak_error_pcm16=int(delta),
        recording_frames=len(full),
        source_start_samples=delay,
        test_frames=len(y),
        row_frames=len(y) // 64,
        fft_size=1024,
        hop=256,
        lsdj_to_fm1=native,
        lsdj_to_host=direct,
        host_to_fm1=pure,
        fitted_common_gain=round(gain, 9),
        after_fitted_gain=dict(
            rms_pcm16=round(float(np.sqrt(np.mean(diff**2))), 5),
            peak_pcm16=round(float(np.max(abs(diff))), 5),
        ),
    )


def board_take(data, stats, digest, caption):
    return dict(
        board=True,
        package=digest,
        name="Bit Test",
        tag="FM-1 sim · stereo",
        desc=caption,
        rate=44100,
        channels=2,
        mode="mix",
        metric="Row energy",
        score=min(stats["rms_correlation_by_row"]),
        db=float(np.mean(stats["relative_db"])),
        spectrum=min(stats["spectral_cosine"]),
        raw=stats["raw_waveform_correlation"],
        data=[None, base64.b64encode(data.astype("<i2").tobytes()).decode("ascii")],
    )


def template_pair(take, digest, project, title):
    """Align by USB stems and use one fixed trim for the whole clip."""
    folder = BASE / "build" / project
    report = json.loads((BASE / "docs" / (project + ".json")).read_text())
    assert report["package_sha256"] == digest
    assert report["project_sha256"] == checksum(folder / (title + ".nib"))
    assert report["save_sha256"] == checksum(folder / (title + ".sav"))
    chips = report["models"]
    assert {d["chip"] for d in chips} == {"p25q80", "uc25hq80"}
    answer = {}
    stats = {}
    for model, clip in zip(("dmg", "cgb"), [take] + take["alternates"], strict=True):
        reference = json.loads((BASE / "docs" / f"{project}-{model}.json").read_text())
        assert reference["project_sha256"] == report["project_sha256"]
        assert reference["save_sha256"] == report["save_sha256"]
        assert clip["profile"] == reference["profile"]
        first, last = reference["clip"]
        if project == "keywaves":
            assert clip["mode"] == "wavepair"
            assert clip["frames"] == reference["wave_ram"] and reference["level_matches"] == 64
            assert last - first == 44100 and clip["frameAt"] == reference["trigger_samples"][1] - first
        else:
            assert project == "pulsesweep" and clip["mode"] == "sweep"
            assert clip["trace"] == reference["trace"] and (first, last) == (0, 82000)
            assert clip["trace"]["matching_steps"] >= 89
        expected = np.fromfile(folder / (model + ".pcm"), "<i2").reshape(-1, 6)
        x, y = [np.frombuffer(base64.b64decode(b, validate=True), "<i2") for b in clip["data"]]
        assert np.array_equal(expected[first:last, 0], y)
        captures = []
        for trial in chips:
            source = folder / (trial["chip"] + "-" + model + ".pcm")
            recording = trial["audio"][model]
            assert recording["sha256"] == checksum(source)
            board = np.fromfile(source, "<i2").reshape(-1, 6)
            assert np.array_equal(expected[:, 2:], board[:, 2:])
            captures.append(board[first:last, 0].copy())
        assert np.array_equal(*captures)
        z = captures[0]
        raw = round(float(np.corrcoef(x, z)[0, 1]), 7)
        db = round(float(20 * np.log10(z.std() / x.std())), 4)
        assert raw > (0.999 if project == "keywaves" else 0.98) and abs(db) < 0.1
        stats[model] = dict(
            score=raw, db=db, frames=len(x), stem_samples_verified=len(expected) * 4 * len(chips)
        )
        answer[clip["profile"]] = dict(data=base64.b64encode(z.tobytes()).decode("ascii"), score=raw, db=db)
    return answer, stats


def key_contacts(take, digest, animated=False):
    """Compare the USB recordings of actual key events with both tracker captures."""
    from reference import noise_contact, wave_contact

    probe = wave_contact if animated else noise_contact
    kind = "wave-keys" if animated else "noise-keys"
    field = "wave_keys" if animated else "noise_pairs"

    ports = json.loads((BASE / "docs/performance.json").read_text())
    assert len(ports) == 2 and {item["model"] for item in ports} == {"p25q80", "uc25hq80"}
    clips = {}
    reports = {}
    for model, t in zip(("dmg", "cgb"), [take] + take["alternates"], strict=True):
        ref = json.loads((BASE / f"docs/{kind}-{model}.json").read_text())
        x, y = [np.frombuffer(base64.b64decode(v, validate=True), "<i2") for v in t["data"]]
        assert t["mode"] == ("banks" if animated else "pairs") and t["profile"] == ref["profile"]
        assert t["keys"] == ref["contacts"] and len(t["keys"]) == 16
        assert probe.digest(x) == ref["tracker_sha256"]
        assert probe.digest(y) == ref["player_sha256"]
        info, offline = probe.contacts(model)
        assert np.array_equal(probe.extract(offline, info)[0], y)
        if animated:
            assert t["frameScores"] == ref["tracker_to_player"]["frame_scores"]
            assert t["raw"] == ref["tracker_to_player"]["raw"] and t["order"] == probe.ORDER
        captures = []
        for trial in ports:
            assert trial["sha256"] == digest
            result = trial[field][model]
            source = probe.BASE / model / (trial["model"] + ".pcm")
            assert checksum(source) == result["sha256"]
            assert result["player_sha256"] == ref["player_sha256"]
            if animated:
                assert result["high_player"] == ref["high_player"]
                assert ref["high_tracker"]["pitch_hz"] == result["high_device"]["pitch_hz"]
                error = 20 * np.log10(np.array(result["high_device"]["level"]) / ref["high_tracker"]["level"])
                assert np.max(abs(error)) < 0.1
            captures.append(np.fromfile(source, "<i2"))
        assert np.array_equal(*captures)
        z = captures[0]
        stats = probe.scores(x, z)
        if animated:
            assert stats["weakest_frame"] > 0.998 and stats["mean_abs_db"] < 0.1
            assert stats["raw_mean"] > (0.64 if model == "dmg" else 0.94)
        else:
            assert stats["score"] > 0.92 and stats["minimum"] > 0.84
        reports[model] = {"sha256": probe.digest(z), "tracker_to_usb": stats}
        if animated:
            reports[model].update(high_usb=result["high_device"], high_change_db=error.round(6).tolist())
        clips[t["profile"]] = {**stats, "data": base64.b64encode(z.tobytes()).decode("ascii")}
    return clips, reports


def embed(page, data, stats, digest, color_audio, color_stats, waves, sweeps, pairs, banks):
    """Add the original, unscaled CPU samples after all comparisons pass."""
    start, end = "\nconst boardExample = ", " /* BOARD_EXAMPLE */\n"
    text = page.read_text()
    assert text.count(start) == text.count(end) == 1, "Rebuild the listening bench with tools/reference."
    before, tail = text.split(start)
    _, after = tail.split(end)
    take = board_take(
        data,
        stats,
        digest,
        "The compiled firmware in the FM-1 emulator. Try Match level to compensate for the simulated master volume.",
    )
    take["color"] = board_take(
        color_audio,
        color_stats,
        digest,
        "The compiled firmware with Color selected on GLO. Both FM-1 speaker takes use MASTER 850. Try Match level to compensate for that volume.",
    )
    take["keywaves"] = waves
    take["pulsesweep"] = sweeps
    take["noise_pairs"] = pairs
    take["wave_keys"] = banks
    updated = before + start + json.dumps(take, separators=(",", ":")) + end + after
    if updated != text:
        temp = page.with_suffix(".tmp")
        temp.write_text(updated)
        temp.replace(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embed", action="store_true", help="Include CPU output in Compare.html")
    args = parser.parse_args()
    reports = BASE / "docs"
    target = next(r for r in json.loads((reports / "fm1.json").read_text()) if r["model"] == "uc25hq80")
    digest = checksum(BASE / "fm1/build/nibble.fwsc")
    assert digest == target["sha256"] == (RAW.parent / "package.sha256").read_text()
    evidence = json.loads((reports / "mix-dmg.json").read_text())
    assert evidence["project_sha256"] == checksum(BASE / "build/ref/output.nib")
    listing = (BASE / "release/Compare.html").read_text().split("const takes=", 1)[1]
    takes, _ = json.JSONDecoder().raw_decode(listing)
    named = {t["name"]: t for t in takes}
    assert len(named) == len(takes) == 22
    pairs, pair_report = key_contacts(named["Noise pairs"], digest)
    banks, bank_report = key_contacts(named["Synth keys"], digest, True)
    waves, wave_report = template_pair(named["Key Waves"], digest, "keywaves", "Key-Waves")
    sweeps, sweep_report = template_pair(named["Pulse Sweep"], digest, "pulsesweep", "Pulse-Sweep")
    short = [named["Short DMG"], named["Short CGB"]]
    assert [t["profile"] for t in short] == ["DMG-B", "CGB-E"]
    for pair in short:
        safe = pair["alternates"][0]
        assert pair["pitch"] == "FREE" and safe["pitch"] == "SAFE" and pair["profile"] == safe["profile"]
        assert all(x != y for x, y in zip(pair["data"], safe["data"])) and safe["score"] > 0.95
    low = named["Low pulse"]
    assert low["amp"] == "DMG" and [x["amp"] for x in low["alternates"]] == ["Pocket", "Color"]
    assert takes[0] is named["Bit Test"] and takes[0]["mode"] == "mix" and takes[0]["channels"] == 2
    reference, host = [
        np.frombuffer(base64.b64decode(x, validate=True), "<i2").reshape(-1, 2).astype(float)
        for x in takes[0]["data"]
    ]
    voices = takes[0]["voices"]
    assert [v["stem"] for v in voices] == ["PU1", "PU2", "WAV", "NOI"]
    solo = np.column_stack(
        [np.frombuffer(base64.b64decode(v["data"][1], validate=True), "<i2") for v in voices]
    )
    shape = evidence["voices"]["raw_usb_stems_sha256"]
    assert hashlib.sha256(solo.tobytes()).hexdigest() == shape
    ports = json.loads((reports / "usb.json").read_text())
    assert {p["model"] for p in ports} == {"p25q80", "uc25hq80"}
    for port in ports:
        assert port["sha256"] == digest
        usb = np.fromfile(BASE / "build/usb" / port["model"] / "mix.pcm", "<i2").reshape(-1, 6)
        assert np.array_equal(solo, usb[:, 2:])
    assert takes[0]["rows"] == evidence["event_log"]["rows"]
    color_audio, color = color_capture(
        takes[0]["color"], json.loads((reports / "mix-cgb.json").read_text()), ports, digest, target["color"]
    )
    delay = target["simulator_comparison"]["lag_samples"]
    full = audio(RAW)
    device = full[delay : delay + len(reference)]
    assert len(reference) == len(host) == len(device) == 338688
    native = compare(reference, device)
    pure = compare(host, device)
    mixer = compare(reference, host)
    assert (
        np.max(abs(np.array(mixer["rms_correlation_by_row"]) - evidence["row_rms_correlation_lr"])) < 0.0001
    )
    assert min(native["rms_correlation_by_row"]) > 0.99 and min(pure["raw_waveform_correlation"]) > 0.9999
    # Keep both comparisons before any level correction. Measure any remaining
    # difference after one constant volume factor solely to diagnose the port.
    gain = float(np.sum(host * device) / np.sum(host * host))
    diff = host * gain - device
    report = dict(
        color=color,
        keywaves=wave_report,
        pulsesweep=sweep_report,
        noise_pairs=pair_report,
        wave_keys=bank_report,
        source="UC25HQ80, CPU emulator speaker output. No physical hardware.",
        package_sha256=digest,
        wav_sha256=checksum(RAW),
        project_sha256=evidence["project_sha256"],
        reference_sha256=evidence["reference_sha256"],
        pot=850,
        listening_page_stems_sha256=shape,
        checked_usb_models=sorted(p["model"] for p in ports),
        verified_usb_samples=int(solo.size),
        order=["left", "right"],
        rate_hz=44100,
        recording_frames=len(full),
        source_start_samples=delay,
        test_frames=len(reference),
        row_frames=len(reference) // 64,
        fft_size=1024,
        hop=256,
        lsdj_to_fm1=native,
        lsdj_to_host=mixer,
        host_to_fm1=pure,
        fitted_common_gain=round(gain, 9),
        after_fitted_gain=dict(
            rms_pcm16=round(float(np.sqrt(np.mean(diff**2))), 5),
            peak_pcm16=round(float(np.max(abs(diff))), 5),
        ),
    )
    (reports / "native.json").write_text(json.dumps(report, indent=2) + "\n")
    if args.embed:
        embed(
            BASE / "release/Compare.html",
            device,
            native,
            digest,
            color_audio,
            color["lsdj_to_fm1"],
            waves,
            sweeps,
            pairs,
            banks,
        )
    print("Tracker vs CPU", native)
    print("C vs CPU", pure)
    print("Common gain", gain, "residual", report["after_fitted_gain"])


if __name__ == "__main__":
    main()
