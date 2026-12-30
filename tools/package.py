# SPDX-License-Identifier: MPL-2.0
"""Assemble only redistributable artifacts from completed local tests."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

from PIL import Image
from results import update_measurements
from noise_table import header as timing_header
from resync_table import header as resync_header
from voice import header as voice_header

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
RELEASE = Path("release")
VERSION = "Nibble-FM1-1.0-rc1"
IMAGE = Path("fm1/build/nibble.fwsc")
EXPORTS = {
    VERSION + ".fwsc": IMAGE,
    "Chip-Check.gb": Path("build/chipcheck/check.gb"),
    "Pulse-Sweep.nib": Path("build/pulsesweep/Pulse-Sweep.nib"),
    "Pulse-Sweep.sav": Path("build/pulsesweep/Pulse-Sweep.sav"),
    "Pulse-Sweep.lsdsng": Path("build/pulsesweep/Pulse-Sweep.lsdsng"),
    "Key-Waves.nib": Path("build/keywaves/Key-Waves.nib"),
    "Key-Waves.sav": Path("build/keywaves/Key-Waves.sav"),
    "Key-Waves.lsdsng": Path("build/keywaves/Key-Waves.lsdsng"),
    "Bit-Test.nib": Path("build/ref/output.nib"),
    "Bit-Test-CGB.nib": Path("build/browser/color.nib"),
    "Bit-Test.lsdsng": Path("build/ref/output.lsdsng"),
    "Bit-Test.sav": Path("build/ref/output.sav"),
    "Bit-Test.wav": Path("build/browser/four.wav"),
    "Bit-Test-6ch.wav": Path("build/browser/six.wav"),
    "FM1-Check.wav": Path("build/usb/uc25hq80/check-dmg.wav"),
    "FM1-Emulator.wav": Path("build/chips/uc25hq80/device.wav"),
    "FM1-Color.wav": Path("build/chips/uc25hq80-color/device.wav"),
}
SCREENS = {
    "pins": "build/browser/pins.png",
    "pins-edge": "build/browser/pins-edge.png",
    "pins-phone": "build/browser/pins-phone.png",
    "keywaves": "build/browser/keywaves.png",
    "pulse-sweep": "build/browser/pulse-sweep.png",
    "sweep-player": "build/browser/sweep-player.png",
    "width-view": "build/browser/width-view.png",
    "noise-keys": "build/browser/noise-pairs-view.png",
    "synth-select": "build/browser/synth-keys-view.png",
    "frame-select": "build/browser/frame-keys-view.png",
    "synth-bench": "build/browser/synth-bench.png",
    "synth-phone": "build/browser/synth-phone.png",
    "noise-bench": "build/browser/noise-bench.png",
    "sweep-phone": "build/browser/sweep-phone.png",
    "wave-jump": "build/browser/wave-jump.png",
    "word-board": "build/usb/p25q80/word-reopen.png",
    "wave-board": "build/usb/uc25hq80/wave-pair.png",
    "player": "build/browser/desktop.png",
    "direct": "build/browser/direct.png",
    "chipfile": "build/browser/chipfile.png",
    "check-dmg": "build/chipcheck/check-dmg.png",
    "check-cgb": "build/chipcheck/check-cgb.png",
    "compare": "build/browser/compare.png",
    "rows": "build/browser/rows.png",
    "readout": "build/browser/readout.png",
    "own-song": "build/browser/own-song.png",
    "amps": "build/browser/amps.png",
    "restart": "build/browser/restart.png",
    "safe": "build/browser/safe.png",
    "save-image": "build/browser/save-image.png",
    "solo": "build/browser/solo.png",
    "spectrum": "build/browser/spectrum.png",
    "boot": "build/chips/p25q80/1100.png",
    "stress": "build/stress/p25q80-1-1.png",
    "recording": "build/browser/recording-native.png",
    "kit-link": "build/browser/kit-link.png",
    "speaker": "build/browser/board-audio.png",
    "saved": "build/chips/p25q80/4560.png",
    "grid": "build/usb/p25q80/grid.png",
    "scene": "build/usb/p25q80/live.png",
    "post": "build/usb/p25q80/post.png",
    "recovered": "build/power/p25q80/recovered.png",
}
PANELS = (
    "song chain phrase inst table columns groove synth wave source custom mixer amp timer "
    "project live files usb help playing effect noise pitched noise-phrase noise-pairs noise-short noise-stamp check check-one check-all chance chance-kit chance-table levels range ramp resync resync-table resync-off "
    "key-menu triangle ramp-second wave-pair wave-target wave-title sweep sweep-patch held-sweep width width-held width-keys width-patch wave-inst frame-keys synth-keys word"
).split()
MODELS = "dmg cgb".split()
COMPARISONS = "measurements expressions bends glides pulse sequences noise synth clock startup attacks spacing widths kit levels strobe exchange wave-steps gates sweeps treble transpose refresh bass noise-audio pulse-audio labels noise-modes noise-timing divider noise-hits noise-keys wave-keys save-boot onset activity arpeggios chance resync-timing resync manual keywaves pulsesweep sweep-change tempo-gates speech".split()
REPORTS = [
    "build",
    "fm1",
    "controller",
    "native",
    "keywaves",
    "pulsesweep",
    "gates",
    "usb",
    "performance",
    "word-keys",
    "power",
    "kit-power",
    "stress",
    "stems",
    "mix-dmg",
    "mix-cgb",
    "chipcheck",
    "personal",
    "dmg-01",
    "analog",
]
SOURCES = [
    "README.md",
    "NOTICE.md",
    "LICENSE",
    ".gitignore",
    ".clang-format",
    "LICENSES/*.txt",
    "docs/*.md",
    "docs/media/*.gif",
    "docs/media/*.png",
    "showcase/*.md",
    "showcase/*.css",
    "showcase/*.html",
    "showcase/*.js",
    "showcase/*.cjs",
    "showcase/*.py",
    "fm1/*.[ch]",
    "fm1/fm1.toml",
    "fm1/words.tsv",
    "web/*.js",
    "web/*.c",
    "web/*.css",
    "web/*.html",
    "tools/*.py",
    "tools/*.sh",
    "tools/setup",
    "tools/build",
    "tools/test",
    "tools/package",
    "tools/check-chip",
    "tools/check-flash",
    "tests/flash_probe.rs",
    "docs/screens/controller-*.png",
    "tools/check-gates",
    "gameboy/*.asm",
    "gameboy/*.py",
    "tools/chip-rom",
    "tools/check-song",
    "tools/reference",
    "tools/assemble",
    "tests/*.py",
    "tests/*.txt",
    "tests/*.cjs",
    "tests/*.c",
    "tests/reference/*.py",
    "tests/reference/*.c",
    "tests/reference/*.java",
    "tests/reference/compile",
    "tests/gates/*.py",
    "tests/gates/*.c",
    "tests/gates/*.sv",
    "tests/gates/dmg.json",
    "tests/gates/dmg-sweep.json",
    "tests/gates/dmg-reload.json",
]


def check(condition, explanation):
    if not condition:
        raise SystemExit("Cannot package. " + explanation)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(name):
    return json.loads(Path("docs", name + ".json").read_text())


def verify_voice(digest):
    check(
        Path("fm1/voice_data.h").read_text() == voice_header(),
        "Regenerate the original speech bank with python3 tools/voice.py.",
    )
    tests = report("word-keys")
    check(
        len(tests) == 2 and {v["model"] for v in tests} == {"p25q80", "uc25hq80"},
        "Run the two voice panel tests.",
    )
    for run in tests:
        clips = run["clips"]
        check(
            run["sha256"] == digest
            and run["packets"] > 9000
            and not run["underruns"]
            and run["banks"]
            and run["slot"] == 32032 + 72
            and [v["sound"] for v in clips] == ["BIT", "GO", "IH hold", "ZZ"]
            and run["reopened"]["sound"] == "ZZ"
            and all(
                v["band_similarity"] > 0.995 and abs(v["board_frames"] - v["browser_frames"]) <= 882
                for v in clips + [run["reopened"]]
            ),
            "Check live speech, cold boot and the saved word.",
        )


def verify_speech_report(data, model):
    sweep = data["tempo_checks"]
    coinc = data["coincidence"]
    trials = coinc["results"]
    check(
        len(data["labels"]) == 60
        and data["labels"][0] == "---"
        and data["labels"][-1] == "ZZ-"
        and list(data["sounds"]) == data["labels"][1:]
        and len(data["patterns"]) == 11
        and data["looping_sounds"] == 9
        and data["transfers"] == 15096
        and data["mean_error_samples"] < 4
        and data["max_error_samples"] <= 24
        and data["patterns"]["hold"]["transfers"] == 3744
        and data["patterns"]["first-step"]["transfers"] == 0
        and data["patterns"]["single"]["transfers"] == 7
        and data["patterns"]["duration-ff"]["transfers"] == 1781
        and data["median_abs_level_db"] < 1
        and data["max_abs_level_db"] <= (4.3 if model == "cgb" else 3)
        and set(data["over_three_db"]) <= ({"BB1", "DD2", "GG2"} if model == "cgb" else set())
        and not any(
            item["extra"] or item["missing"]
            for item in list(data["patterns"].values()) + list(data["sounds"].values())
        ),
        "Check instrument 40 screen labels, duration counters and transfer timing.",
    )
    check(
        len(sweep) == 12
        and all(g["max_error_samples"] <= 44 and not g["extra"] for g in sweep.values())
        and all(
            not g["missing"]
            or (
                model == "dmg"
                and bpm == "295"
                and list(g["missing"]) == ["stops"]
                and len(g["missing"]["stops"]) == 1
            )
            for bpm, g in sweep.items()
        )
        and len(trials) == coinc["cases"] == 107
        and sum(r[3] == r[4] for r in trials) == coinc["matched"] >= (104 if model == "dmg" else 107)
        and all(
            (model == "dmg" and (r[0], r[1]) in {(163, 46), (239, 37), (256, 17)}) or r[3] == r[4]
            for r in trials
        )
        and sum(abs(r[3] - r[4]) for r in trials) <= 13,
        "Review the multi-tempo word tests and screen refresh collisions.",
    )


def verify():
    digest = sha(IMAGE)
    verify_voice(digest)
    check(report("build")["sha256"] == digest, "Package parser results are stale.")
    check(
        report("build").get("cpu", {}).get("platform_load_check"),
        "Repeat the native build and verify the multiply and load check.",
    )
    bus = report("controller")
    check(
        bus["sha256"] == digest
        and bus["probe_sha256"] == sha(Path("tests/flash_probe.rs"))
        and {x["model"] for x in bus["models"]} == {"p25q80", "uc25hq80"},
        "Repeat tools/check-flash with the current package.",
    )
    for part in bus["models"]:
        work = part["tests"]
        check(
            [r["mode"] for r in work] == [0, 1, 5, 6, 7]
            and len({r["song_sha256"] for r in work}) == 1
            and all(r["reads"] > 0 and r["fetches"] > 0 for r in work)
            and all(
                r["save"] == "committed"
                and r["windows"] >= 200
                and r["stalls"] == 2 * r["windows"] * r["busy_polls"]
                for r in work[:3]
            )
            and all(r["save"] == "refused" and r["windows"] == 0 and r["refused"] > 0 for r in work[3:]),
            "Inspect the controller checks.",
        )
    for group, field in (
        ("fm1", "model"),
        ("power", "chip"),
        ("kit-power", "chip"),
        ("stress", "model"),
    ):
        records = report(group)
        check(
            {r[field] for r in records} == {"p25q80", "uc25hq80"},
            f"Missing flash model for {group}.",
        )
        for r in records:
            check(
                r["sha256"] == digest,
                f"Run tools/test again, the image changed since {group}.",
            )
            if group == "stress":
                check(
                    len(r["cases"]) == 25 and r["total_xruns"] == 0 and r["max_display_cpu_pct"] < 90,
                    "Inspect stress.json.",
                )
            elif group == "fm1":
                check(r["boots"] == 1 and r["late_buffers"] == 0, "Inspect fm1.json.")
                for test in [r] + ([r["color"]] if "color" in r else []):
                    windows = test["flash_windows"]
                    check(
                        test["unknown_mmio_addresses"] == 2
                        and test["unknown_mmio_operations"] == 3
                        and test["reset_source_reads"] == 1
                        and windows > 0
                        and test["flash_control_reads"] == 3 * windows
                        and test["flash_control_writes"] == 2 * windows
                        and test["unknown_mmio_accesses"] == 5 * windows + 1,
                        "Inspect the reset and flash-controller operations in fm1.json.",
                    )
                if r["model"] == "uc25hq80":
                    c = r["color"]
                    check(
                        c["model"] == r["model"]
                        and c["sha256"] == digest
                        and c["boots"] == 1
                        and c["late_buffers"] == 0
                        and c["simulator_comparison"]["samples"] == 338688,
                        "Inspect the Color panel test.",
                    )
            else:
                check(
                    r["tested_cuts"] == r["flash_operations"]
                    and r["crc_fallback"]
                    and r["saved_after_recovery"]
                    and r["unrelated_sectors_unchanged"],
                    f"Inspect {group}.json.",
                )
                if group == "kit-power":
                    check(
                        r["guard_pages_intact"]
                        and r["checked_old"] == r["tested_cuts"] > 0
                        and r["checked_new"] == 0
                        and r["completed_write_verified"],
                        "Incomplete kit recovery test.",
                    )
    gates = report("gates")
    tests = gates["tests"]
    check(
        gates["total"] == 35016
        and gates["pulse_strobes"]["triggers"] == 84
        and gates["pulse_strobes"]["strobes"] == 1004
        and len(gates["pulse_strobes"]["measurements"]) == 84
        and gates["pulse_strobes"]["paths"] == ["pending", "late"]
        and gates["pulse_strobes"]["reference"]
        == json.loads(Path("tests/gates/dmg-reload.json").read_text())["circuit"]
        and gates["pulse_strobes"]["reference"]["probe_sha256"] == sha(Path("tests/gates/phase.sv"))
        and len(gates["sweep_attacks"]) == 10
        and all(len(a["active_divisor"]) == 24 for a in gates["sweep_attacks"])
        and json.loads(Path("tests/gates/dmg-sweep.json").read_text())["circuit"]["probe_sha256"]
        == sha(Path("tests/gates/sweep.sv"))
        and gates["worst_us"] < 1_000_000 / (32 * 44100)
        and gates["circuit"]["probe_sha256"] == sha(Path("tests/gates/probe.sv"))
        and [t["transitions"] for t in tests] == [48, 32, 48, 360, 16384, 1024, 16384, 480, 256]
        and all(t["transitions"] == t["matching_codes"] and t["spread_subsamples"] < 1 for t in tests)
        and tests[4]["period_sha256"] == tests[6]["period_sha256"]
        and Path("build/gates/view.json").read_text() in (RELEASE / "Compare.html").read_text(),
        "Verify the digital levels or rebuild the bench. See tools/check-gates.",
    )
    performances = report("performance")
    check(
        {p["model"] for p in performances} == {"p25q80", "uc25hq80"},
        "Performance tests incomplete.",
    )
    keys = report("measurements-dmg")["fm1_keyboard"]
    check(keys == report("measurements-cgb")["fm1_keyboard"], "Check keyboard targets.")
    for run in performances:
        check(
            run["sha256"] == digest
            and run["amplifier"]["recalled"] == "Color"
            and run["amplifier"]["relative_db"][2] < -6.5
            and run["together"]["independent_release"]
            and run["together"]["pressure_period_sd_samples"][1][0] > 3
            and run["together"]["pressure_period_sd_samples"][3][1] > 3
            and len(run["widths"]) == 32
            and all(
                (p["channel"], p["white"]) == divmod(i, 16)
                and abs(p["player"][0] - p["device"][0]) < 0.34
                and abs(p["target"] - p["device"][1]) < 0.022
                for i, p in enumerate(run["widths"])
            )
            and run["draw"]["crc"]
            and run["draw"]["silent_entry"]
            and run["draw"]["second_harmonics"][0] < 0.01
            and 0.4 < run["draw"]["second_harmonics"][1] < 0.6
            and all(abs(f - 65536 / 149) < 0.4 for f in run["draw"]["frequencies_hz"])
            and run["grid"]["crc"]
            and run["live"]["solo_pu1"]
            and run["live"]["mute_wav"]
            and run["grid"]["pad_audio_silent"],
            "Check native panel controls.",
        )
        check(
            len(run["keys"]) == len(keys) == 27
            and all(
                k["lsdj_hz"] == ref["hz"] and abs(k["error_hz"]) < 44100 / 131072
                for k, ref in zip(run["keys"], keys)
            ),
            "Check key pitch.",
        )
        check(
            [*run["calibration"]] == MODELS,
            "Record both Chip Check programs from the CPU emulator.",
        )
        for model, entry in run["calibration"].items():
            sample = Path("build/usb") / run["model"] / ("check-" + model + ".wav")
            check(
                entry["length"] == 478453
                and entry["step"] == 70882
                and entry["gate"] == 53161
                and entry["stem_mismatches"] == [0] * 4
                and (model == "cgb" or entry["active_stems_sha256"] == gates["calibration_stems_sha256"])
                and len(entry["stereo_correlation"]) == 7
                and min(entry["stereo_correlation"]) > 0.99999
                and entry["simulator_wav_sha256"] == sha(sample)
                and entry["usb"]["empty"] == entry["usb"]["underruns"] == 0,
                "Check the full Chip Check recording on " + run["model"],
            )
    bus = report("usb")
    check(
        {r["model"] for r in bus} == {"p25q80", "uc25hq80"},
        "USB test omitted a flash model.",
    )
    for run in bus:
        check(run["sha256"] == digest, "Native USB capture is stale.")
        for step in ("write", "read", "select", "play", "kit", "kit_tail"):
            stats = run[step]
            check(stats["underruns"] == stats["empty"] == 0, "Virtual USB dropout.")
            check(stats["responses"] == stats["requests"], "Missing companion response.")
        check(
            run["read"]["verified_project_bytes"] == 32536,
            "USB project read-back failed.",
        )
        check(run["read"]["verified_kit_bytes"] == 16392, "USB kit read-back failed.")
        check(
            run["write"]["other_flash_unchanged"]
            and run["write"]["bank_copies"] == 2
            and run["write"]["guard_pages"] == 10,
            "Inspect the new bank areas.",
        )
        check(
            run["kit_tail"]["mismatches"] == 0 and run["kit_tail"]["verified_samples"] == 120320,
            "Check the final user hit.",
        )
        check(
            len(run["reader"]["speech"]) >= 8
            and "C sharp 4" in run["reader"]["speech"]
            and "DUTY 50%" in run["reader"]["speech"]
            and run["reader"]["resync"]["lcd"] == "DIVIDE BY 1 358.4 HZ"
            and run["reader"]["resync"]["empty"] == run["reader"]["resync"]["underruns"] == 0
            and run["reader"]["chance"]["lcd"] == "HOP TO 02 15/16 93.8%"
            and run["reader"]["chance"]["empty"] == run["reader"]["chance"]["underruns"] == 0
            and run["reader"]["empty"] == run["reader"]["underruns"] == 0,
            "Inspect the native screen reader.",
        )
        check(run["play"]["stem_mismatches"] == [0, 0, 0, 0], "Inspect native USB audio.")
        check(
            run["kit"]["verified_samples"] == 6144 and run["kit"]["mismatches"] == 0,
            "Check user bank.",
        )
        for model in MODELS:
            for kind in ("chance", "resync", "manual"):
                trial = run[kind][model]
                takes = trial["passes"]
                check(
                    trial["transferred"] == 32536
                    and trial["channels_at_end"] == 6
                    and trial["empty"] == trial["underruns"] == trial["reconnects"] == 0
                    and len(takes) == 2
                    and all(
                        t["samples_per_track"] == 84480 and t["mismatches"] == [0, 0, 0, 0] for t in takes
                    )
                    and (takes[0]["sha256"] == takes[1]["sha256"]) == (kind != "chance")
                    and (
                        min(trial["changed"]) > 100 if kind == "chance" else trial["changed"] == [0, 0, 0, 0]
                    )
                    and [t["sha256"] for t in takes] == [t["sha256"] for t in bus[0][kind][model]["passes"]],
                    f"Check the two USB passes of the {kind} test on " + run["model"],
                )
        for source in ("usb", "trs"):
            clock = run["clocks"][source]
            check(
                clock["ignored_other_port"]
                and clock["stopped"]
                and clock["underruns"] == clock["empty"] == clock["xruns"] == 0
                and abs(clock["observed_two_rows_ms"] - clock["expected_two_rows_ms"]) < 1,
                f"Check {source.upper()} transport.",
            )
    stems = report("stems")
    check(
        not any(stems["mismatched_vs_stereo"] + stems["mismatched_vs_host_stems"]),
        "Inspect stems.json.",
    )
    mix = report("mix-dmg")
    color = report("mix-cgb")
    projects = [EXPORTS[name].read_bytes() for name in ["Bit-Test.nib", "Bit-Test-CGB.nib"]]
    a, b = projects
    check(
        len(a) == len(b) == 32536
        and a[:4] == b[:4]
        and a[8:48] == b[8:48]
        and a[49:] == b[49:]
        and (a[48], b[48]) == (1, 2),
        "The two tests must differ only in timer model and checksum.",
    )
    for model, test, name in (("dmg", mix, "Bit-Test.nib"), ("cgb", color, "Bit-Test-CGB.nib")):
        log = test["event_log"]
        check(
            sha(EXPORTS[name]) == test["project_sha256"] == log["project_sha256"]
            and test["reference_sha256"] == mix["reference_sha256"]
            and log["model"] == model == test["model"],
            "Rerun the listening bench.",
        )
        events = [cell for row in log["rows"] for cell in row["cells"] if cell["note"]]
        differences = [abs(e["scheduled_start"] - e["tracker_start"]) for e in events]
        check(
            len(log["rows"]) == 64
            and len(events) == 104
            and all(e["tracker_value"] == e["nibble_value"] for e in events)
            and all(x["matched"] == x["tested"] for x in test["registers"].values())
            and sum(x["tested"] for x in test["registers"].values()) == 104
            and max(differences) <= (36 if model == "dmg" else 10)
            and sum(d <= 2 for d in differences) >= (80 if model == "dmg" else 98),
            "Check the note timing log for " + model,
        )
        check(min(test["row_rms_correlation_lr"]) > 0.99, "Check the audio comparison.")
    direct = report("chipcheck")
    check(
        direct["reference_sha256"] == mix["reference_sha256"]
        and direct["rom_sha256"] == sha(EXPORTS["Chip-Check.gb"])
        and [*direct["models"]] == MODELS,
        "Chip Check or tracker revision changed. Run tools/reference.",
    )
    for model, results in direct["models"].items():
        check(
            [item["matched_setting"] for item in results.values()] == [298] * 4 + [5, 13, 0]
            and all(
                53130 < item["active_samples"] < 53160
                and item[name]["correlation"] > 0.97
                and abs(item[name]["level_difference_db"]) < 0.2
                for name in ("tracker_to_direct", "tracker_to_nibble", "direct_to_nibble")
                for item in results.values()
            ),
            f"Inspect Chip Check settings and audio on {model}.",
        )
    personal = report("personal")
    check(
        personal["tracker_sha256"] == mix["reference_sha256"]
        and personal["project_sha256"] == mix["project_sha256"]
        and personal["duet_sha256"] == sha(Path("build/ref/duet.wasm"))
        and [r["chip"] for r in personal["models"]] == MODELS,
        "Personal comparison is stale. Repeat tools/check-song.",
    )
    for run in personal["models"]:
        check(
            run["frames"] == 338688
            and run["native_mismatches"] == 0
            and run["registers"] == mix["registers"]
            and min(run["full_boot_to_browser"]["row_rms_lr"]) > 0.995
            and run["tracker_to_firmware"]["spectrum"] > 0.97,
            "Inspect personal.json.",
        )
    calibration = report("analog")["cases"]
    check(
        len(calibration) == 4
        and all(
            case["use"] == "calibration" and case["relative_error_pct"][amp] < 5
            for case, amp in zip(calibration, ("DMG", "Pocket", "Color"))
        )
        and calibration[-1]["unit"] == "CGB-CPU-02"
        and calibration[-1]["relative_error_pct"]["Color"] > 40
        and mix["amplifiers"]["DMG"]["waveform_correlation"] > 0.98,
        "Check the calibrated pulse plots or hold-out measurement.",
    )
    native = report("native")
    key = report("keywaves")
    pair = EXPORTS["Key-Waves.nib"]
    battery = EXPORTS["Key-Waves.sav"]
    packed = EXPORTS["Key-Waves.lsdsng"].read_bytes()
    check(
        key["package_sha256"] == digest
        and key["project_sha256"] == sha(pair)
        and key["save_sha256"] == sha(battery)
        and len(battery.read_bytes()) == 131072
        and packed[:9] == b"KEYWAVES\x01"
        and len(packed) > 9
        and packed[9:] == battery.read_bytes()[0x8200 : 0x8200 + len(packed) - 9]
        and {r["chip"] for r in key["models"]} == {"p25q80", "uc25hq80"},
        "Inspect the keyboard project, native image or save.",
    )
    for r in key["models"]:
        check(
            r["preview"]
            and r["bytes"] == 32536
            and r["readback"]["responses"] == r["readback"]["requests"] == 129
            and all(r[name]["empty"] == r[name]["underruns"] == 0 for name in ("panel", "readback")),
            "Keyboard edit and USB readback failed.",
        )
        for model in MODELS:
            track = r["audio"][model]
            check(
                track["samples_checked"] == 352800
                and (model == "cgb" or track["stems_sha256"] == gates["keywaves_stems_sha256"])
                and track["usb"]["channels_at_end"] == 6
                and track["usb"]["empty"] == track["usb"]["underruns"] == 0
                and track["sha256"] == key["models"][0]["audio"][model]["sha256"],
                "Wave project changed on the simulated FM-1.",
            )
    sweep = report("pulsesweep")
    pulse_song = EXPORTS["Pulse-Sweep.nib"]
    pulse_save = EXPORTS["Pulse-Sweep.sav"]
    pulse_data = EXPORTS["Pulse-Sweep.lsdsng"].read_bytes()
    check(
        sweep["package_sha256"] == digest
        and sweep["project_sha256"] == sha(pulse_song)
        and sweep["save_sha256"] == sha(pulse_save)
        and len(pulse_song.read_bytes()) == 32536
        and len(pulse_save.read_bytes()) == 131072
        and pulse_data[:9] == b"PU1SWEEP\x01"
        and len(pulse_data) > 9
        and pulse_data[9:] == pulse_save.read_bytes()[0x8200 : 0x8200 + len(pulse_data) - 9]
        and {r["chip"] for r in sweep["models"]} == {"p25q80", "uc25hq80"},
        "Check the PU1 example, compressed slot and save.",
    )
    for r in sweep["models"]:
        for model in MODELS:
            track = r["audio"][model]
            check(
                r["preview"]
                and track["samples_checked"] == 352800
                and track["usb"]["channels_at_end"] == 6
                and track["usb"]["empty"] == track["usb"]["underruns"] == 0
                and track["sha256"] == sweep["models"][0]["audio"][model]["sha256"],
                "Pulse Sweep changed on the simulated FM-1.",
            )
    for data, source, recording in [
        (mix, native, "FM1-Emulator.wav"),
        (color, native["color"], "FM1-Color.wav"),
    ]:
        check(source["package_sha256"] == digest, "CPU capture from another build.")
        check(
            source["wav_sha256"] == sha(EXPORTS[recording])
            and source["pot"] == 850
            and source["test_frames"] == 338688,
            "Wrong CPU recording.",
        )
        for digest_name in ("project_sha256", "reference_sha256"):
            check(source[digest_name] == data[digest_name], "CPU and host experiments differ.")
        check(
            min(source["host_to_fm1"]["raw_waveform_correlation"]) > 0.9999
            and source["verified_usb_samples"] == 1354752
            and source["listening_page_stems_sha256"] == data["voices"]["raw_usb_stems_sha256"],
            "Inspect the native port.",
        )
        check(min(source["lsdj_to_fm1"]["rms_correlation_by_row"]) > 0.99, "Check native.json.")
    check(
        {p["model"] for p in native["color"]["usb"]} == {"p25q80", "uc25hq80"}
        and native["color"]["browser_peak_error_pcm16"] <= 1,
        "Wrong USB recording for Color.",
    )
    check(
        Path("fm1/noise_timing.h").read_text()
        == timing_header(report("noise-timing-dmg"), report("noise-timing-cgb")),
        "Oscillator timing table differs from measurements.",
    )
    check(
        Path("fm1/resync_times.h").read_text()
        == resync_header(report("resync-timing-dmg"), report("resync-timing-cgb")),
        "Restart delay profiles differ from measurements.",
    )
    check(
        [
            [t["peak_hz"] for t in report("mix-dmg")["restarts"][label]]
            for label in ("Pulse restart", "Wave restart", "Start timing")
        ]
        == [[[90, 90], [134, 134]], [[215, 215], [143, 143]], [[717, 358], [358, 358]]],
        "Compare and the restart measurements disagree.",
    )
    for model in MODELS:
        for name in COMPARISONS:
            data = report(name + "-" + model)
            check(data["model"] == model, "Wrong model in " + name)
            if "reference_sha256" in data:
                check(
                    data["reference_sha256"] == mix["reference_sha256"],
                    "Inconsistent reference.",
                )
            for item in data.get("tests", {}).values():
                if not isinstance(item, dict):
                    continue
                check(
                    not any(item.get(k) for k in ("failed_cases", "failures", "mismatches")),
                    f"Inspect {name}-{model}.json.",
                )
            if name == "speech":
                verify_speech_report(data, model)
            if name == "measurements":
                check(
                    not data["discrepancies"]
                    and len(data["waveforms"]) == 14
                    and all(
                        -1 <= tone["unshifted_correlation"] <= 1
                        and abs(tone["level_difference_db"]) <= 0.5
                        and abs(tone["reference_lag_samples"]) <= 2
                        and tone["correlation"] >= (0.97 if tone["source"].startswith("NOI") else 0.99)
                        for tone in data["waveforms"]
                    ),
                    "Check held-tone offsets, levels and waveform scores.",
                )
            if name == "labels":
                check(
                    sum(g["cases"] for g in data["tests"].values()) == 411
                    and all(not g["mismatches"] for g in data["tests"].values()),
                    "Phrase label comparison failed.",
                )
            if name == "noise-hits":
                n = 6408 if model == "dmg" else 6272
                held = data["replay"]["held"]
                check(
                    held["bus_checkpoints"] == 2 * n
                    and not held["bus_mismatches"]
                    and all(
                        g["phrases"] == 288
                        and g["checkpoints"] == n
                        and not g["mismatches"]
                        and g["same_pitch"] > 1000
                        and not any(g["by_field"].values())
                        for g in data["replay"].values()
                    ),
                    "Inspect the repeated NR43 strobes and noise counter handoff.",
                )
                for test, seed, count in (("development", 75631, 4060), ("withheld", 613773, 4051)):
                    series = data[test]
                    check(
                        series["triggers"] == count
                        and series["seed"] == seed
                        and series["within_two"] >= count * (0.89 if model == "dmg" else 0.98)
                        and series["mean_abs_samples"] < (1.1 if model == "dmg" else 0.6)
                        and series["max_abs_samples"] < (40 if model == "dmg" else 13)
                        and series["all"]["cases"] == 288
                        and series["all"]["spectrum"] > 0.99
                        and series["all"]["raw"] > 0.65
                        and series["all"]["mean_abs_db"] < 0.1
                        and set(series["hit_examples"]) == {"closest", "least_similar"},
                        "Inspect the independently sequenced noise comparison.",
                    )
            if name == "noise-keys":
                reference = report("measurements-" + model)["fm1_noise"]
                notes = report("labels-" + model)["tests"]["NOI"]["labels"]
                captured = native["noise_pairs"][model]
                usb = captured["tracker_to_usb"]
                check(
                    len(notes) == len(reference) == data["labels_and_nr43"] == 120
                    and data["samples_per_contact"] == 14112
                    and data["fft_window"] == 808
                    and len(data["contacts"]) == len(usb["cosine"]) == 16
                    and all(
                        t["white"] == i
                        and t["code"] == 49 + i // 2 + 60 * (i % 2)
                        and t["nr43"] == reference[t["code"] - 1]
                        and t["label"] == notes[t["code"] - 1]
                        for i, t in enumerate(data["contacts"])
                    )
                    and all(
                        run["noise_pairs"][model]["sha256"] == captured["sha256"]
                        and run["noise_pairs"][model]["player_sha256"] == data["player_sha256"]
                        and run["noise_pairs"][model]["player_to_device"]["minimum"] > 0.95
                        and run["noise_pairs"][model]["device_start"]
                        == performances[0]["noise_pairs"][model]["device_start"]
                        for run in performances
                    )
                    and min(data["tracker_to_player"]["minimum"], usb["minimum"]) > 0.84
                    and min(data["tracker_to_player"]["score"], usb["score"]) > 0.92,
                    "Recheck the white-key noise settings and the two USB recordings.",
                )
            if name == "wave-keys":
                captured = native["wave_keys"][model]
                usb = captured["tracker_to_usb"]
                upper = captured["high_usb"]
                checks = [r["wave_keys"][model] for r in performances]
                bit_test = EXPORTS["Bit-Test.nib"].read_bytes()
                check(
                    len(set(data["bank_sha256"])) == 17
                    and data["bank_sha256"][1:]
                    == [
                        hashlib.sha256(bit_test[27680 + i * 256 : 27936 + i * 256]).hexdigest()
                        for i in range(16)
                    ]
                    and data["exact_levels"] == 8704
                    and data["frame_transfers"] == 512
                    and data["order"] == list(range(16)) + list(range(14, -1, -1)) + [1]
                    and data["samples_per_contact"] == 66150
                    and data["frame_samples"] == 1764
                    and data["fft_window"] == 1024
                    and len(data["contacts"]) == len(usb["raw"]) == len(upper["pitch_hz"]) == 16
                    and data["high_tracker"]["pitch_hz"]
                    == upper["pitch_hz"]
                    == data["high_player"]["pitch_hz"]
                    and all(abs(hz - 8192) < 0.17 for hz in upper["pitch_hz"])
                    and max(map(abs, captured["high_change_db"])) < 0.1
                    and all(
                        key["white"] == i
                        and key["frame"] == i * 16
                        and len(key["tracker"]) == len(key["player"]) == len(usb["frame_scores"][i]) == 32
                        and hashlib.sha256(bytes.fromhex(key["levels"])).hexdigest()
                        == data["bank_sha256"][1 + i]
                        for i, key in enumerate(data["contacts"])
                    )
                    and all(
                        trial["sha256"] == captured["sha256"]
                        and trial["player_sha256"] == data["player_sha256"]
                        and trial["player_to_device"]["raw_mean"] > 0.999
                        and trial["device_start"] == checks[0]["device_start"]
                        and trial["high_device"] == upper
                        for trial in checks
                    )
                    and min(data["tracker_to_player"]["weakest_frame"], usb["weakest_frame"]) > 0.998
                    and usb["mean_abs_db"] < 0.1
                    and usb["raw_mean"] > (0.64 if model == "dmg" else 0.94),
                    "Recheck the 16 WAV banks, the frame selection and USB audio.",
                )
            if name == "divider":
                check(
                    set(data["varied"]) == {"125", "150", "116", "173"},
                    "Additional noise comparisons missing.",
                )
                for mode, count in (("FREE", 39354), ("SAFE", 75368)):
                    groups = [data["standard"], data["expanded"], *data["varied"].values()]
                    total = 0
                    for group, size in zip(groups, (156, 480, 48, 48, 48, 48)):
                        r = group[mode]
                        total += r["trace"]["observations"]
                        check(
                            not r["trace"]["different"]
                            and r["audio"]["cases"] == len(r["trials"]) == size
                            and r["audio"]["pooled_cosine"] > (0.85 if mode == "FREE" else 0.94),
                            "Noise clock comparison failed.",
                        )
                    check(total == count, "Unexpected number of divider events.")
                    extra = data["chords"][mode]
                    check(
                        data["classifier_inputs"] == 30600
                        and extra["independent_writes"]["tested"] > 9000
                        and not extra["independent_writes"]["differences"]
                        and not extra["trace"]["different"]
                        and extra["audio"]["cases"] == len(extra["trials"]) == 200
                        and extra["audio"]["pooled_cosine"] > 0.99,
                        "Noise chord calibration failed.",
                    )
                if model == "cgb":
                    probe = data["CGB_E_pin_probe"]
                    check(
                        probe["checks"] == 457272 and not probe["differences"],
                        "CGB selector probe failed.",
                    )
            if name == "noise-modes":
                for mode in ["FREE", "SAFE"]:
                    case = data["tests"][mode]
                    check(
                        case["settings"]["cases"] == 156
                        and case["settings"]["pooled_cosine"] > (0.83 if mode == "FREE" else 0.92)
                        and len(case["clocks"]["trials"]) == 32,
                        "Noise pitch behavior changed.",
                    )
                check(
                    data["tests"]["SAFE"]["clocks"]["silent_final_quarter"] == [0, 0],
                    "SAFE unexpectedly stopped.",
                )
            if name == "pulsesweep":
                usb = native[name][model]
                variations = data["variations"]
                trace = data["trace"]
                check(
                    data["project_sha256"] == sweep["project_sha256"]
                    and data["save_sha256"] == sweep["save_sha256"]
                    and trace["initial_gap"]
                    == {
                        "apu_hz": 2097152,
                        "ticks": 712 if model == "dmg" else 356,
                        "sample_boundaries": 15 if model == "dmg" else 7,
                    }
                    and trace["rows"][0]["start"] == trace["initial_gap"]["sample_boundaries"]
                    and [r["nr10"] for r in trace["rows"]] == [0x27, 0x2F, 0x27, 0]
                    and [r["command"] for r in trace["rows"]] == [0x15, 8, 8, 0x27]
                    and trace["matching_steps"] == (89 if model == "dmg" else 90)
                    and trace["max_error_samples"] <= 1
                    and data["frames"] == usb["frames"] == 82000
                    and data["wasm_samples_verified"] == 164000
                    and usb["stem_samples_verified"] == 705600
                    and min(usb["score"], data["stats"]["waveform_correlation"]) > 0.98
                    and abs(usb["db"]) < 0.1
                    and variations["cases"] == len(variations["results"]) == 108
                    and variations["mean_raw"] > 0.94
                    and variations["mean_spectrum"] > 0.999
                    and variations["worst_db"] < 0.1,
                    "Inspect the sweep timer traces, native playback and 108 variations.",
                )
            if name == "sweeps":
                check(
                    set(data["tests"]) == {"instrument", "command"}
                    and all(
                        t["cases"] == t["exact_attacks"] == 512
                        and t["attack_samples_compared"] == 12288
                        and not t["attack_sample_mismatches"]
                        and t["max_error_samples"] <= 1
                        for t in data["tests"].values()
                    ),
                    "Check the PU1 attacks, steps and overflows.",
                )
            if name == "sweep-change":
                x = data["tests"]
                examples = data["bursts"]["examples"]
                check(
                    data["bursts"]["matched_writes"] == 100
                    and len(examples) == 10
                    and x["attached"]["commands"] == 32768
                    and x["held"]["commands"] == 2048
                    and all(t["wrong_register_or_gate"] == 0 and t["max_time_error"] <= 7 for t in x.values())
                    and (
                        model != "dmg"
                        or all(
                            e["period_or_off"] == test["active_divisor"] and not e["firmware_deltas"]
                            for e, test in zip(examples, gates["sweep_attacks"], strict=True)
                        )
                    ),
                    "Check the full PU1 S table and DMG gate comparison.",
                )
            if name == "tempo-gates":
                clocks = data["tests"]
                check(
                    set(data["directory_loads"]) == {"10", "11"}
                    and all(
                        abs(x["difference_2mhz"]) * 44100 < 2097152
                        and all(abs(int(y) - x["firmware_2mhz"]) <= 4 for y in x["observed_2mhz"])
                        for x in data["startup"].values()
                    )
                    and len(data["startup"]) == 20
                    and sorted(b for r in data["startup"].values() for b in r["tempos"])
                    == list(range(40, 296))
                    and set(clocks) == {"PU1", "PU2", "NOI"}
                    and all(
                        g["tempos"] == len(g["results"]) == 256 and g["gate_worst_samples"] <= 2
                        for g in clocks.values()
                    )
                    and clocks["PU1"]["timer_changes"] == (4892 if model == "dmg" else 4976)
                    and clocks["PU1"]["timer_worst_samples"] <= 2,
                    "Check the first sweep clock, every timer change and all three resets across Project tempos.",
                )
            if name == "keywaves":
                live = native["keywaves"][model]
                measured = data["stats"]
                check(
                    data["project_sha256"] == key["project_sha256"]
                    and data["save_sha256"] == key["save_sha256"]
                    and data["level_matches"] == 64
                    and data["divider"] == 149
                    and data["preload"] == 32
                    and data["trigger_samples"]
                    == ([0, 41342, 82697] if model == "dmg" else [0, 41344, 82696])
                    and data["wasm_samples_verified"] == 164000
                    and bytes.fromhex(data["wave_ram"])
                    == pair.read_bytes()[27680:27712]
                    == battery.read_bytes()[0x6000:0x6020]
                    and all(
                        measured[w]["correlation"] > 0.999 and measured[w]["diagnostic_lag"] == 0
                        for w in ("triangle", "ramp")
                    )
                    and measured["waveform_correlation"] > 0.999
                    and live["score"] > 0.999
                    and abs(live["db"]) < 0.06
                    and live["stem_samples_verified"] == 705600
                    and live["frames"] == 44100,
                    "Inspect Key Waves on the tracker, host and FM-1.",
                )
            if name == "manual":
                for batch, trials, writes, allowed, raw in (
                    ("phrase", 582, 6111, 2, 0.95),
                    ("offsets", 19, 283, 1, 0.97),
                    ("mixed", 125, 1525, 2, 0.84),
                    ("tables", 195, 5551, 15 if model == "dmg" else 4, 0.87),
                    ("sweep", 512, 12032, 24 if model == "dmg" else 2, 0.95),
                ):
                    item = data[batch].get("summary", data[batch])
                    check(
                        item["trials"] == trials
                        and item["writes"] == writes
                        and item["max_error_samples"] <= allowed
                        and item["within_two"] >= writes * (1 if allowed <= 2 else 0.975)
                        and item["mean_raw"] > raw
                        and item["mean_spectrum"] > 0.995,
                        f"Check F commands on {model}, {batch}.",
                    )
            if name == "resync":
                starts = data["startup"]
                check(
                    starts["tempos"] == 256
                    and starts["count"] == 6144
                    and starts["max_samples"] <= 3
                    and starts["mean_samples"] < 0.8,
                    "Inspect R80 at all project tempos.",
                )
                edges = data["boundaries"]["tests"]
                check(
                    len(edges) == 64
                    and sum(t[2] for t in edges) == 5324
                    and all(t[2] == t[3] and t[4] <= 3 for t in edges),
                    "Inspect R8x transition boundaries.",
                )
                check(
                    data["control_tempos"] == [96, 125, 152, 171, 196, 240] and len(data["signals"]) == 7,
                    "Check R8x tempo coverage.",
                )
                for k in ("PU1", "PU2", "WAV", "NOI"):
                    main = data["signals"]["128"][k]["summary"]
                    controls = data["controls"][k]
                    noise = k == "NOI"
                    check(
                        main["count"] == (576 if noise else 416)
                        and main["restarts"] == (15696 if noise else 11336)
                        and main["worst_abs_time"] <= 2
                        and main["mean_raw"] > (0.65 if noise else 0.94)
                        and main["mean_spectrum"] > 0.995
                        and main["mean_abs_db"] < 0.08
                        and (noise or (main["peak_max_error"] <= 1 and main["worst_abs_db"] < 0.06))
                        and controls["count"] == 504
                        and controls["worst_abs_time"] <= 3
                        and controls["restarts"] == 19512
                        and min(controls["mean_raw"], main["mean_raw"]) > 0.65
                        and controls["mean_spectrum"] > 0.95
                        and controls["mean_abs_db"] < 0.3
                        and all(
                            g["unpaired"] == g["quiet_mismatches"] == 0 and g["mean_abs_time"] <= 0.65
                            for g in (controls, main)
                        ),
                        f"Check R8x timings and spectrum on {model} {k}.",
                    )
                for bpm, test in data["shifted_starts"].items():
                    rows = test["trials"]
                    check(
                        len(rows) == 24 and len({r[7] for r in rows}) == 1 and all(not r[3] for r in rows),
                        "Inspect shifted Play tests at " + bpm,
                    )
                if model == "dmg":
                    peaks = [r[11] for r in data["shifted_starts"]["152"]["trials"]]
                    check(
                        peaks.count(358) == 15 and peaks.count(717) == 9, "Check DMG wave collision example."
                    )
            if name == "chance":
                transitions = data["transitions"]
                groups = list(transitions["groups"].values())
                phrase = [item for group in data["phrase"].values() for item in group.values()]
                drums = [item for group in data["kit"]["counts"].values() for item in group.values()]
                jumps = list(data["table"].values())
                check(
                    transitions["pattern_sha256"]
                    == "6b088b5896c12b272bfd5713e06db8b70f8ae4d1b2bb8ed847aac507f5ad44f9"
                    and sum(g["cases"] for g in groups) == 491
                    and sum(g["ticks"] for g in groups) == 35692
                    and len(phrase) == 80
                    and len(drums) == 24
                    and len(jumps) == 5
                    and all(row["trials"] == 2240 for row in phrase)
                    and all(row["trials"] == 1792 for row in drums + jumps)
                    and all(
                        abs(row[k] / row["trials"] - row["chance"])
                        <= (0 if row["chance"] in (0, 1) else 0.055)
                        for k in ("tracker", "firmware")
                        for row in phrase + drums + jumps
                    )
                    and data["kit"]["masks"] == {"B00": "00", "BF0": "10", "B0F": "02", "BFF": "12"}
                    and len(data["offsets"]) == 4
                    and all(
                        set(row["tracker"]) == set(row["firmware"])
                        and sum(row["tracker"].values()) == sum(row["firmware"].values()) == 1680
                        for row in data["offsets"].values()
                    ),
                    "Check tracker command ordering and probability.",
                )
            if name == "arpeggios":
                settings = data["tests"]["pitches"]
                changes = data["tests"]["updates"]
                sounds = data["audio"]
                check(
                    data["pattern_sha256"]
                    == "ec7ffa3d7e1f23bbc59448eefa05a4b532c73b1727e3037cca6271c5907c58fe"
                    and settings["tested"] == 31989
                    and not settings["mismatches"]
                    and changes["triggers"] == 30678
                    and changes["mean_abs"] < (2 if model == "dmg" else 0.9)
                    and changes["p95"] <= (6 if model == "dmg" else 3)
                    and changes["max"] <= (50 if model == "dmg" else 18)
                    and all(sounds[k]["cases"] == 96 for k in ("pulse", "plain", "mixed", "repeat"))
                    and all(sounds[k]["cases"] == 192 and sounds[k]["raw"] > 0.5 for k in ("PU1", "PU2"))
                    and min(g["spectrum"] for g in sounds.values()) > 0.985
                    and max(g["mean_abs_db"] for g in sounds.values()) < 0.4,
                    "Check arpeggio pitch values, write times and audio.",
                )
            if name == "activity":
                phrases = data["phrases"]
                totals = phrases["timing"]
                levels = phrases["audio"]
                fine = data["fine"]
                check(
                    phrases["patterns"] == 400
                    and phrases["pattern_sha256"]
                    == "ac283651aff7f70db1d3345b1b2a596cdbf939b4817d99107db55dba66c37810"
                    and not phrases["silent"]
                    and totals["triggers"] == 10328
                    and totals["mean_abs"] < (3.5 if model == "dmg" else 1.3)
                    and totals["p95"] <= (16 if model == "dmg" else 6)
                    and totals["max"] <= (65 if model == "dmg" else 15)
                    and sum(s["cases"] for s in levels.values()) == 400
                    and min(s["spectrum"] for s in levels.values()) > 0.98
                    and max(s["mean_abs_db"] for s in levels.values()) < 0.15
                    and min(levels[k]["raw"] for k in ("PU1", "PU2")) > 0.62
                    and levels["NOI"]["raw"] > 0.4
                    and fine["register_checks"] == 630
                    and not fine["differences"]
                    and sum(s["cases"] for s in fine["audio"].values()) == 420
                    and all(
                        s["update_time_max"] <= 6 and s["spectrum"] > 0.99 and s["raw"] > 0.83
                        for s in fine["audio"].values()
                    ),
                    "Check four-track timing and initial tuning.",
                )
            if name == "onset":
                groups = data["summary"]
                check(
                    len(data["cold"]) == 8
                    and all(
                        abs(test[k][0] - test[k][1]) < 200
                        for test in data["cold"]
                        for k in ["early", "settled"]
                    )
                    and groups["pulse"]["cases"] == 224
                    and groups["noise"]["cases"] == 60
                    and all(
                        g["mean_abs_db"] < 0.08 and g["worst_abs_db"] < 0.3 and g["spectrum"] > 0.99
                        for g in groups.values()
                    ),
                    "First note in a running mix or after power-up changed.",
                )
            if name == "save-boot":
                start = data["tests"]["boot"]
                slots = data["tests"]["menu"]["compressed_slots"]
                check(
                    start["bytes"] == 131072
                    and start["sha256"] == sha(EXPORTS["Bit-Test.sav"]) == sha(Path("build/browser/one.sav"))
                    and start["working_area_identical"]
                    and sum(v["matched"] for v in start["registers"].values()) == 104
                    and [s["slot"] for s in slots] == list(range(5))
                    and all(all(b == 0x3FC1 for b in s["load_mismatch_bytes"]) for s in slots),
                    "Check save creation and cold boot.",
                )
            if name == "pulse-audio":
                groups = data["summary"]
                check(
                    sum(part["cases"] for part in groups.values()) == 576
                    and sum(part["checked"] for part in groups.values()) == 18944
                    and not any(part["mismatches"] for part in groups.values())
                    and groups["grid V"]["aligned"] > 0.94
                    and groups["wave V"]["aligned"] > 0.98
                    and groups["stacked"]["aligned"] > 0.65,
                    "Pitch changes failed the timing or audio check.",
                )
            if name == "noise-audio":
                check(
                    data["tests"]["start"]["only_one_crossed"] == 0
                    and data["tests"]["start"]["min_samples"] >= -2
                    and data["tests"]["start"]["max_samples"] <= 3
                    and data["tests"]["changes"]["mean_spectral_cosine"] > 0.85
                    and data["tests"]["other"]["cases"] == 96
                    and data["tests"]["other"]["mean_spectral_cosine"] > 0.85,
                    "Check noise transients.",
                )
            if name == "bass":
                results = data["all"]
                groups = data["groups"]
                check(
                    data["sample_rate"] == 44100
                    and data["settle"] == 1200
                    and data["bank_sha256"]
                    == "bd9359bac5cccf2b4372e7d5fbe36c317fef6f58e6055229320a66695947ecba"
                    and len(groups) == len({g["bpm"] for g in groups}) == 24
                    and all(g["signals"] == g["sound"]["cases"] == 12 for g in groups)
                    and all(
                        results[k] == sum(g[k] for g in groups)
                        for k in ("signals", "paired", "only_in_lsdj", "only_in_nibble")
                    )
                    and results["sound"]["cases"] == 288
                    and results["paired"] > 10650
                    and results["only_in_lsdj"] < 80
                    and results["only_in_nibble"] < 110
                    and results["p95_abs_samples"] <= 16
                    and results["sound"]["mean_raw"] > 0.96
                    and results["sound"]["mean_spectrum"] > 0.997
                    and results["sound"]["worst_raw"] > 0.75
                    and results["sound"]["worst_abs_db"] < 0.3,
                    "Check long WAV periods and the frame queue.",
                )
            if name == "refresh":
                tests = data["tests"]
                check(tests["NR32"]["failed_ticks"] == 0, "Check wave envelopes.")
                held = tests["single_wave"]["all"]
                moving = [g for g in tests.values() if "paired" in g]
                check(
                    held["cases"] == 388 and held["mean_raw"] > 0.95 and held["mean_spectrum"] > 0.99,
                    "Check wave oscillator output.",
                )
                check(
                    len(moving) == 10
                    and {g["tempo"] for g in moving} == {96, 125, 128, 152, 164}
                    and all(
                        g["paired"] > 0.99 * g["reference_transfers"]
                        and g["pitches"] == 97
                        and g["p95_abs_samples"] < 50
                        and g["firmware"]["all"]["mean_spectrum"] > 0.98
                        and g["bus_clock"]["all"]["mean_raw"] > 0.995
                        and g["bus_clock"]["all"]["worst_raw"] > 0.98
                        and len(g["firmware"]["trials"]) == len(g["bus_clock"]["trials"]) == 97
                        for g in moving
                    ),
                    "Check wave frame timing and isolated DAC replays.",
                )
            if name == "treble":
                check(
                    data["signals"] == 160
                    and data["min_correlation"] > 0.99
                    and data["max_abs_delta_db"] < 0.20
                    and all(
                        abs(t["reference_lag_samples"]) <= 2
                        for group in data["tests"].values()
                        for t in group
                    ),
                    "Check high notes.",
                )
            if name == "strobe":
                check(
                    sum(s["cases"] for s in data["tests"].values()) == 975,
                    "Check E restarts.",
                )
            if name == "levels":
                check(
                    sum(s["cases"] for s in data["tests"].values()) == 1536,
                    "Check sustained levels.",
                )
            if name == "kit":
                checks = data["tests"]
                check(
                    sum(s.get("cases", 0) for s in checks.values()) >= 1220
                    and len(checks["mixer"]["modes"]) == 4
                    and data["edge_cases"]["cases"] == 518
                    and data["edge_cases"]["failed_cases"] == 0
                    and data["pages"]["cases"] == 5240
                    and data["pages"]["failed_cases"] == 0,
                    "Check kit clock, mixer and edge cases.",
                )
            if name == "startup":
                check(
                    data["tests"]["Project"]["tempos"] == 256
                    and all(t["matched_grid"] == t["intervals"] for t in data["tests"].values()),
                    "Check startup clock.",
                )
            if name == "widths":
                check(
                    len(data["tests"]) == 4
                    and all(
                        t["cases"] == 1024
                        and not t["mismatches"]
                        and t["high_writes"] == (64 if k.endswith("_held") else 1024)
                        for k, t in data["tests"].items()
                    ),
                    "Check W widths and note triggers.",
                )
            if name == "spacing":
                check(
                    all(
                        data[k]["cases"] == n
                        and data[k]["exact"] == data[k]["intervals"]
                        and data[k]["worst_samples"] <= 1
                        for k, n in (
                            ("pairs", 90),
                            ("octaves", 97),
                            ("sweep", 256),
                            ("envelope", 192),
                            ("vibrato", 768),
                            ("bends", 2910),
                            ("rates", 1536),
                        )
                    )
                    and data["boundary"]["cases"] == 1176
                    and data["boundary"]["intervals"] == 3528
                    and data["boundary"]["worst_mcycles"] <= (0 if model == "dmg" else 8)
                    and data["boundary"]["worst_samples"] <= 1
                    and all(
                        data[k]["cases"] == n
                        and data[k]["within_one"] >= 0.98 * data[k]["intervals"]
                        and data[k]["mean_samples"] < 0.45
                        for k, n in (
                            ("mixed", 320),
                            ("development", 1024),
                            ("regression", 1024),
                            ("withheld", 1024),
                        )
                    ),
                    "Check staggered writes, paired triggers and actual sample switches.",
                )
            if name == "attacks":
                check(
                    data["tests"]["plain"]["cases"] == 15
                    and data["tests"]["plain"]["max_error_samples"] <= 1
                    and max(data["tests"][k]["max_error_samples"] for k in ("single", "multiple")) <= 2,
                    "Check chord timing.",
                )
            if name == "clock":
                check(
                    data["matched_grid"] == data["intervals"],
                    "Timing comparison failed.",
                )
    for path in (Path("docs", name + ".md") for name in ("Authenticity", "Building", "Hardware", "Playing")):
        check(path.is_file(), f"Missing {path}.")


def screenshots():
    output = Path("docs/screens")
    output.mkdir(parents=True, exist_ok=True)
    shots = {name: f"build/screens/{name}.png" for name in PANELS}
    shots.update(SCREENS)
    for name, filename in shots.items():
        dest = output / (name + ".png")
        if name in PANELS:
            # Host writes full-size PNG blocks. Re-encode losslessly.
            with Image.open(filename) as shot:
                check(shot.size == (240, 240), f"Wrong LCD size in {filename}.")
                shot.save(dest, optimize=True)
        else:
            shutil.copyfile(filename, dest)
        yield dest


def check_links(files):
    for path in files:
        if path.suffix != ".md":
            continue
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if target.startswith(("#", "https:", "http:")):
                continue
            short = Path(os.path.normpath(path.parent / target.split("#")[0]))
            check(
                short in files or any(short in child.parents for child in files),
                f"{path} has a broken link to {target}.",
            )


def assemble():
    verify()
    update_measurements()
    files = set()
    for pattern in SOURCES:
        found = list(Path().glob(pattern))
        check(found, f"Missing distribution source {pattern}.")
        files.update(found)
    files.update(screenshots())
    names = REPORTS + [name + "-" + model for model in MODELS for name in COMPARISONS]
    files.update(Path("docs", name + ".json") for name in names)
    for name, src in EXPORTS.items():
        shutil.copyfile(src, RELEASE / name)
    deliver = sorted(RELEASE / name for name in [*EXPORTS, "Nibble.html", "Compare.html"])
    manifest = RELEASE / "SHA256SUMS"
    manifest.write_text("".join(f"{sha(f)}  {f.name}\n" for f in deliver))
    files.update(deliver + [manifest])
    check_links(files)
    # Stable timestamps and explicit POSIX executable bits make the source usable
    # immediately after unpacking. Keep the archive itself out of the archive.
    archive = RELEASE / (VERSION + ".zip")
    temp = archive.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for path in sorted(files):
            check(
                path.is_file() and not path.is_symlink(),
                f"Refuse nonregular file {path}.",
            )
            item = zipfile.ZipInfo("Nibble/" + path.as_posix(), date_time=(2026, 12, 30, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (0o100755 if os.access(path, os.X_OK) else 0o100644) << 16
            out.writestr(
                item,
                path.read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )
    with zipfile.ZipFile(temp) as check_zip:
        check(check_zip.testzip() is None, "ZIP integrity failure.")
        for path in files:
            check(
                check_zip.read("Nibble/" + path.as_posix()) == path.read_bytes(),
                f"{path} changed.",
            )
    temp.replace(archive)
    print(f"{archive} · {len(files)} files · {archive.stat().st_size:,} bytes")
    print("SHA-256", sha(archive))
    print(manifest.read_text(), end="")


if __name__ == "__main__":
    assemble()
