# SPDX-License-Identifier: MPL-2.0
"""Keep the numeric listening tables in the guide tied to the release reports."""

from pathlib import Path
import json

DOCS = Path(__file__).resolve().parents[1] / "docs"


def read(name):
    return json.loads((DOCS / (name + ".json")).read_text())


def table(headings, rows):
    out = [headings, ["---"] + ["---:"] * (len(headings) - 1), *rows]
    return "\n".join("| " + " | ".join(str(value) for value in row) + " |" for row in out)


def mixes():
    native = read("native")
    for model, label, source in [("dmg", "DMG-B", native), ("cgb", "CGB-E", native["color"])]:
        mix = read("mix-" + model)
        if mix["voices"]["raw_usb_stems_sha256"] != source["listening_page_stems_sha256"]:
            raise ValueError("Compare and native captures must refer to the same instrument revision")
        yield label, mix, source


def summary():
    columns = [
        ("LSDj to Nibble engine", "lsdj_to_host"),
        ("LSDj to FM-1 package", "lsdj_to_fm1"),
        ("Engine to FM-1 package", "host_to_fm1"),
    ]

    def pair(values, spec):
        return " / ".join(format(n, spec).replace("-", "−") for n in values)

    rows = []
    notes = []
    for label, _, source in mixes():
        for name, key in columns:
            record = source[key]
            rows.append(
                (
                    label,
                    name,
                    pair(record["rms_correlation_by_row"], ".6f"),
                    pair(record["spectral_cosine"], ".6f"),
                    pair(record["raw_waveform_correlation"], ".8f"),
                    pair(record["relative_db"], "+.3f"),
                )
            )
        filename = "FM1-Emulator.wav" if label == "DMG-B" else "FM1-Color.wav"
        gain = source["after_fitted_gain"]
        notes.append(
            f"The [{label} speaker capture](https://github.com/nonlineartom/nibble-fm1/releases/download/"
            f"v1.0-rc1/{filename}) starts its {source['test_frames']:,}-frame exercise at sample "
            f"{source['source_start_samples']:,}. The residual is {gain['rms_pcm16']:.3f} PCM16 units RMS."
        )
    out = table(
        ["Model", "Stereo pair", "Row RMS", "Spectral cosine", "Raw samples", "Level change, dB"], rows
    )
    return out + (
        "\n\nBoth speaker captures use MASTER 850/1023 in the emulator. All levels above use the original "
        "recording gain. The residuals below are a separate check of the port after fitting one common gain "
        "to the engine render.\n\n" + "\n\n".join(notes) + "\n\n"
        "[CPU measurements](native.json) · [Analysis](../tests/native_compare.py)"
    )


def lanes():
    rows, notes = [], []
    for model, data, source in mixes():
        voices = data["voices"]
        for label, rec in voices["tracks"].items():
            register = data["registers"][label]
            rows.append(
                (
                    model,
                    label,
                    f"{register['matched']} / {register['tested']}",
                    f"{rec['row_rms_correlation']:.6f}",
                    f"{rec['spectral_cosine']:.6f}",
                    f"{rec['waveform_correlation']:.6f}",
                    f"{rec['level_difference_db']:+.3f}".replace("-", "−"),
                )
            )
        err = voices["recombined_rms_error_pcm16"]
        notes.append(f"{model} left / right {err[0]:.3f} / {err[1]:.3f}")
    out = table(
        ["Model", "Solo", "Events", "Row RMS", "Spectral cosine", "Raw samples", "Level change, dB"], rows
    )
    return out + (
        "\n\nRecombining the four solos with the muted baseline left this much RMS error in PCM16 units "
        "against the full tracker pass, " + ", ".join(notes) + ". "
        f"The test checked all {source['verified_usb_samples']:,} unscaled Nibble stem samples per timer "
        "against the emulated USB audio port on each flash model. [DMG results](mix-dmg.json) · [Color results](mix-cgb.json)"
    )


def triggers():
    rows = []
    for model, mix, _ in mixes():
        src = mix["event_log"]["rows"]
        for ch, label in enumerate(["PU1", "PU2", "WAV", "NOI", "All four"]):
            group = [
                c for row in src for k, c in enumerate(row["cells"]) if c["note"] and (k == ch or ch == 4)
            ]
            mistakes = [abs(c["scheduled_start"] - c["tracker_start"]) for c in group]
            rows.append(
                [
                    model,
                    label,
                    len(group),
                    sum(t <= 2 for t in mistakes),
                    f"{sum(mistakes) / len(group):.3f}",
                    max(mistakes),
                    f"{max(mistakes) / 44.1:.3f}",
                ]
            )
    return table(
        [
            "Model",
            "Voice",
            "Notes",
            "Within 2 samples",
            "Mean absolute error",
            "Largest error",
            "Largest, ms",
        ],
        rows,
    )


def signals():
    data = read("measurements-dmg")["waveforms"]
    names = [
        ("PU1 A4 duty 0", "PU1 A4 at 12.5%"),
        ("PU1 A4 duty 2", "PU1 A4 at 50%"),
        ("PU2 A4 duty 2", "PU2 A4 at 50%"),
        ("WAV A3 triangle", "32-point WAV triangle at A3"),
        ("NOI 30 15-bit", "15-bit noise, note 30 hex"),
        ("NOI 36 15-bit", "15-bit noise, note 36 hex"),
        ("NOI 38 15-bit", "15-bit noise, note 38 hex"),
        ("NOI 3B 15-bit", "15-bit noise, fastest clock"),
        ("NOI 3B 7-bit", "7-bit noise, fastest clock"),
    ]
    rows = []
    for key, name in names:
        rec = next(r for r in data if r["source"] == key)
        rows.append(
            (
                name,
                f"{rec['unshifted_correlation']:.6f}",
                f"{rec['correlation']:.6f}",
                f"{rec['reference_lag_samples']:.4f}",
                f"{rec['level_difference_db']:+.3f}".replace("-", "−"),
            )
        )
    return table(["Signal", "Unshifted", "Aligned", "Lag, samples", "Level change, dB"], rows)


def direct():
    tests = read("chipcheck")["models"]
    columns = [
        "Signal",
        "Chip",
        "LSDj vs direct",
        "LSDj vs Nibble",
        "Direct vs Nibble",
        "Direct vs Nibble, unshifted",
        "Lag, samples",
        "Δ dB",
    ]
    rows = []
    for model, sounds in tests.items():
        for name, results in sounds.items():
            t = results["tracker_to_direct"]
            b = results["tracker_to_nibble"]
            d = results["direct_to_nibble"]
            rows.append(
                [
                    name,
                    "DMG-B" if model == "dmg" else "CGB-E",
                    f"{t['correlation']:.6f}",
                    f"{b['correlation']:.6f}",
                    f"{d['correlation']:.6f}",
                    f"{d['unshifted_correlation']:.6f}",
                    d["reference_lag_samples"],
                    f"{d['level_difference_db']:+.3f}",
                ]
            )
    return table(columns, rows)


def high_notes():
    mono, color = (read("treble-" + m) for m in ("dmg", "cgb"))
    worst = max(c["max_abs_delta_db"] for c in (mono, color))
    return (
        "The [upper register test](../tests/reference/treble_test.py) repeats this comparison at eight high "
        "notes with all four duty cycles on both pulses, plus four WAV shapes at three volume levels. "
        f"Across {mono['signals']} cases per chip the lowest aligned waveform correlations were "
        f"[{mono['min_correlation']:.6f} on DMG](treble-dmg.json) and "
        f"[{color['min_correlation']:.6f} on CGB](treble-cgb.json). The largest level difference was {worst:.3f} dB."
    )


def gates():
    data = read("gates")
    rows = []
    for t in data["tests"]:
        rows.append(
            [
                t["name"],
                f"{t['steps']:,} × {t['clocks_per_step']:,}",
                t["repetitions"],
                f"{t['matching_codes']:,} / {t['transitions']:,}",
                f"{t['min_error_us']:+.4f}",
                f"{t['max_error_us']:+.4f}",
            ]
        )
    return (
        f"All {data['total']:,} transitions reached the same four-bit value. "
        f"The largest relative time difference was {data['worst_us']:.4f} µs. "
        "Negative values mean Nibble switched earlier.\n\n"
        + table(["Signal", "Steps × clocks", "Periods", "Levels matched", "Earliest, µs", "Latest, µs"], rows)
    )


def sweep_clock():
    commands, tempos, attacks = [], [], []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        timing = read("tempo-gates-" + model)
        sweeps = read("sweeps-" + model)["tests"]
        changes = read("sweep-change-" + model)
        attached, held = (changes["tests"][name] for name in ("attached", "held"))
        assert not attached["wrong_register_or_gate"] and not held["wrong_register_or_gate"]
        assert all(not v["failed_cases"] and not v["attack_sample_mismatches"] for v in sweeps.values())
        commands.append(
            [
                label,
                f"{attached['commands']:,}",
                attached["max_time_error"],
                f"{held['commands']:,}",
                held["max_time_error"],
                changes["bursts"]["matched_writes"],
                sum(len(b["firmware_deltas"]) for b in changes["bursts"]["examples"]),
            ]
        )
        attacks.append(
            [
                label,
                f"{sum(t['exact_attacks'] for t in sweeps.values()):,}",
                f"{sum(t['attack_samples_compared'] for t in sweeps.values()):,}",
                f"{sum(t['transitions'] for t in sweeps.values()):,}",
                max(t["max_error_samples"] for t in sweeps.values()),
                sum(t["one_sample_pre_shutdown_pulses"] for t in sweeps.values()),
            ]
        )
        gates = timing["tests"].values()
        groups = timing["startup"].values()
        assert sorted(t for group in groups for t in group["tempos"]) == list(range(40, 296))
        tempos.append(
            [
                label,
                max(
                    abs(group["firmware_2mhz"] - int(clock))
                    for group in groups
                    for clock in group["observed_2mhz"]
                ),
                max(abs(group["difference_2mhz"]) for group in groups),
                sum(t["tempos"] for t in gates),
                max(t["gate_worst_samples"] for t in gates),
                f"{sum(t['timer_changes'] for t in gates):,}",
                max(t["timer_worst_samples"] for t in gates),
            ]
        )
    return "\n\n".join(
        [
            table(
                ["Chip", "Attacks", "Matching samples", "Later edges", "Worst Δ", "One-sample exceptions"],
                attacks,
            ),
            table(
                [
                    "Chip",
                    "Note + S",
                    "Worst Δ",
                    "Held S",
                    "Worst Δ",
                    "Timed writes",
                    "Early sample differences",
                ],
                commands,
            ),
            table(
                [
                    "Chip",
                    "Boot error, clocks",
                    "Directory shift, clocks",
                    "Gate endings",
                    "Worst Δ",
                    "Timer changes",
                    "Worst Δ",
                ],
                tempos,
            ),
        ]
    )


def speech():
    primary, secondary = [], []
    for model, name in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("speech-" + model)
        primary.append(
            [
                name,
                len(data["sounds"]),
                len(data["patterns"]),
                f"{data['transfers']:,}",
                f"{data['mean_error_samples']:.3f}",
                data["max_error_samples"],
                f"{data['median_abs_level_db']:.2f}",
                f"{data['max_abs_level_db']:.2f}",
            ]
        )
        clock = data["tempo_checks"].values()
        collisions = data["coincidence"]
        secondary.append(
            [
                name,
                f"{sum(s['transfers'] for s in clock):,}",
                sum(len(v) for s in clock for v in s["missing"].values()),
                max(s["max_error_samples"] for s in clock),
                f"{collisions['matched']}/{collisions['cases']}",
                f"{collisions['reference_blocks']:,}",
                collisions["missing_blocks"],
                collisions["extra_blocks"],
            ]
        )
    return "\n\n".join(
        [
            table(
                [
                    "128 BPM",
                    "Sounds",
                    "Words",
                    "Blocks",
                    "Mean abs. Δ (samples)",
                    "Worst Δ (samples)",
                    "Median level error (dB)",
                    "Worst level error (dB)",
                ],
                primary,
            ),
            "The next two tests use 12 tempos and 107 deliberately difficult changes. Each change coincides with the end of a finite sound during the screen update interval. The final four columns describe those 107 cases.",
            table(
                [
                    "Chip",
                    "Paired blocks",
                    "Missing",
                    "Worst Δ (samples)",
                    "Matching counts",
                    "LSDj blocks",
                    "Missing",
                    "Extra",
                ],
                secondary,
            ),
        ]
    )


def pulse_sweep():
    live = read("native")["pulsesweep"]
    pairs, family = [], []
    for model in ("dmg", "cgb"):
        test = read("pulsesweep-" + model)
        chip = test["profile"]
        cpu = live[model]
        trace, variants = test["trace"], test["variations"]
        assert test["frames"] == cpu["frames"] == 82000
        pairs.append(
            [
                chip,
                trace["matching_steps"],
                trace["max_error_samples"],
                f"{test['stats']['waveform_correlation']:.7f}",
                f"{cpu['score']:.7f}",
                f"{cpu['db']:+.4f}",
            ]
        )
        family.append(
            [
                chip,
                variants["cases"],
                f"{variants['mean_raw']:.6f}",
                f"{variants['median_raw']:.6f}",
                f"{variants['minimum_raw']:.6f}",
                f"{variants['mean_spectrum']:.6f}",
                f"{variants['worst_db']:.4f}",
            ]
        )
    return (
        table(["Chip", "Steps matched", "Worst Δ", "C engine", "FM-1 USB", "USB Δ dB"], pairs)
        + "\n\n"
        + table(
            ["Chip", "Variants", "Mean r", "Median r", "Lowest r", "Mean spectrum", "Largest Δ dB"], family
        )
    )


def manual():
    live = read("native")["keywaves"]
    pairs, trials = [], []
    n = close = words = error = 0
    for model in ("dmg", "cgb"):
        key = read("keywaves-" + model)
        cpu = live[model]
        pairs.append(
            [
                key["profile"],
                f"{key['level_matches']} / 64",
                f"{key['trigger_samples'][1]:,}",
                f"{key['stats']['waveform_correlation']:.7f}",
                f"{cpu['score']:.7f}",
                f"{cpu['db']:+.4f}",
            ]
        )
        data = read("manual-" + model)
        for test, label in [
            ("phrase", "Six phrase patterns"),
            ("offsets", "F00 through FFF"),
            ("mixed", "Vary pitch, step and tempo"),
            ("tables", "Fifteen table patterns"),
            ("sweep", "One or two columns at all tempos"),
        ]:
            report = data[test].get("summary", data[test])
            n += report["trials"]
            close += report["within_two"]
            words += report["writes"]
            error = max(error, report["max_error_samples"])
            trials.append(
                [
                    key["profile"],
                    label,
                    report["trials"],
                    f"{report['within_two']:,} / {report['writes']:,}",
                    report["max_error_samples"],
                    f"{report['mean_raw']:.5f}",
                    f"{report['mean_spectrum']:.5f}",
                ]
            )
    return "\n\n".join(
        [
            table(
                ["Chip", "Levels", "Ramp at sample", "C, full window", "USB, one second", "USB Δ dB"], pairs
            ),
            "The broader F command test covers "
            f"{n:,} trials. All {words:,} transfers had the expected frame in order. "
            f"{close:,} were within two samples. The largest timing difference was "
            f"{error} samples ({error / 44.1:.3f} ms at 44.1 kHz).",
            table(
                [
                    "Chip",
                    "Test",
                    "Trials",
                    "Within 2 / writes",
                    "Worst, samples",
                    "Mean raw",
                    "Mean spectrum",
                ],
                trials,
            ),
        ]
    )


def wave_sound():
    rows = []
    details = []
    for model, chip in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        groups = read("refresh-" + model)["tests"]
        for set_name, name in [("all", "Held"), ("upper", "Held, top 12")]:
            held = groups["single_wave"][set_name]
            rows.append(
                (
                    chip,
                    name,
                    held["cases"],
                    f"{held['mean_raw']:.5f}",
                    f"{held['worst_raw']:.5f}",
                    f"{held['mean_spectrum']:.6f}",
                    f"{held['mean_abs_db']:.3f}",
                    "–",
                    "–",
                )
            )
        motion = [group for group in groups.values() if "paired" in group]
        for fast, label in ((True, "Every tick"), (False, "Slower")):
            subset = [group for group in motion if (group["speed"] == 1) == fast]

            def combine(name):
                trials = [t for g in subset for t in g[name]["trials"]]
                return (
                    len(trials),
                    sum(t["raw"] for t in trials) / len(trials),
                    min(t["raw"] for t in trials),
                    sum(t["spectrum"] for t in trials) / len(trials),
                    sum(abs(t["db"]) for t in trials) / len(trials),
                )

            n, raw, low, spec, db = combine("firmware")
            _, forced, _, spectrum, _ = combine("bus_clock")
            rows.append(
                (
                    chip,
                    label,
                    n,
                    f"{raw:.5f}",
                    f"{low:.5f}",
                    f"{spec:.6f}",
                    f"{db:.3f}",
                    f"{forced:.5f}",
                    f"{spectrum:.6f}",
                )
            )
        count = sum(g["paired"] for g in motion)
        ref = sum(g["reference_transfers"] for g in motion)
        extras = sum(g["only_in_nibble"] for g in motion)
        worst = max(g["worst_abs_samples"] for g in motion)
        details.append(
            f"{chip} paired {count:,} of {ref:,} frame changes, with {extras} extra and a worst timing error of {worst:,} samples ({worst / 44.1:.2f} ms)."
        )
    return (
        table(
            [
                "Model",
                "Input",
                "Signals",
                "Raw",
                "Lowest raw",
                "Spectrum",
                "Mean abs dB",
                "Timed raw",
                "Timed spectrum",
            ],
            rows,
        )
        + "\n\n"
        + " ".join(details)
    )


def low_waves():
    rows = []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("bass-" + model)["all"]
        audio = data["sound"]
        rows.append(
            (
                label,
                f"{data['paired']:,} / {data['paired'] + data['only_in_lsdj']:,}",
                data["only_in_nibble"],
                f"{data['median_abs_samples']:g}",
                f"{data['p95_abs_samples']:g}",
                f"{data['worst_abs_samples']:,}",
                f"{audio['mean_raw']:.5f}",
                f"{audio['worst_raw']:.5f}",
                f"{audio['mean_spectrum']:.6f}",
                f"{audio['mean_abs_db']:.3f}",
            )
        )
    return table(
        [
            "Model",
            "Paired / reference",
            "Extras",
            "Median",
            "95th percentile",
            "Worst",
            "Raw",
            "Lowest raw",
            "Spectrum",
            "Mean abs dB",
        ],
        rows,
    )


def transfers():
    rows = []
    for model in ("dmg", "cgb"):
        data = read("refresh-" + model)["tests"]
        for speed in (1, 4):
            test = data["LOOP speed " + str(speed)]
            rows.append(
                (
                    model.upper() + " × " + str(speed),
                    f"{test['paired']:,} / {test['reference_transfers']:,}",
                    test["only_in_nibble"],
                    f"{test['median_abs_samples']:g}",
                    f"{test['p95_abs_samples']:g}",
                    test["worst_abs_samples"],
                )
            )
    return table(
        ["Model × speed", "Paired / reference", "Extras", "Median", "95th percentile", "Worst"], rows
    )


def pulse_widths():
    commands = []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        report = read("widths-" + model)["tests"]
        for kind, title in (("struck", "New notes"), ("held", "Held notes")):
            rows = [report[lane + "_" + kind] for lane in ("PU1", "PU2")]
            n = sum(r["cases"] for r in rows)
            good = n - sum(r["mismatches"] for r in rows)
            attacks = sum(r["high_writes"] for r in rows)
            commands.append((label, title, f"{good:,} / {n:,}", f"{attacks:,}"))
    output = table(["Model", "Phrase", "Width and trigger count matched", "Total triggers"], commands)
    board = []
    for model in read("performance"):
        keys = model["widths"]
        hz = max(abs(k["device"][0] - k["player"][0]) for k in keys)
        duty = max(abs(k["device"][1] - k["player"][1]) for k in keys)
        nominal = max(abs(k["device"][1] - k["target"]) for k in keys)
        board.append((model["model"], len(keys), f"{hz:.3f} Hz", f"{100 * duty:.3f}", f"{100 * nominal:.3f}"))
    return (
        output
        + "\n\nThe second table gives the largest differences across the 32 key presses. The last two columns use percentage points of duty cycle.\n\n"
        + table(["Emulated flash", "Keys", "Pitch vs player", "Width vs player", "Width vs setting"], board)
    )


def start_spacing():
    precise, varied, samples = [], [], []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        starts = read("attacks-" + model)["tests"]
        samples.append(
            (label, *[starts[test]["max_error_samples"] for test in ("plain", "single", "multiple")])
        )
        report = read("spacing-" + model)
        for key, title in (
            ("sweep", "S27"),
            ("envelope", "E70–E7F"),
            ("pairs", "Command pairs"),
            ("octaves", "WAV pitch"),
            ("boundary", "Interrupt boundary"),
            ("vibrato", "V00–VFF"),
            ("bends", "P across 97 pitches"),
            ("rates", "P00–PFF"),
            ("mixed", "Mixed"),
            ("development", "Development"),
            ("regression", "Regression"),
            ("withheld", "Held back"),
        ):
            row = report[key]
            n = row["intervals"]
            target = varied if key in ("mixed", "development", "regression", "withheld") else precise
            target.append(
                (
                    label,
                    title,
                    f"{row['cases']:,}",
                    f"{row['exact']:,} / {n:,}",
                    f"{row['within_one']:,} / {n:,}",
                    f"{row['mean_samples']:.3f}",
                    row["worst_samples"],
                )
            )
    headers = ["Model", "Test", "Starts", "Exact cycles", "Within one sample", "Mean error", "Maximum"]
    return "\n\n".join(
        [
            table(headers, precise),
            "The next runs vary several notes, commands, patch envelopes and lengths together. The regression run includes cases that exposed earlier errors. The last seed on each model was reserved for evaluation.",
            table(headers, varied),
            "A separate check varies which of the four channels actually start. These numbers are the largest errors in samples for each group.",
            table(
                ["Model", "15 plain combinations", "48 single commands", "44 combinations of commands"],
                samples,
            ),
        ]
    )


def multi_voice():
    timing, audio, tuned = [], [], []
    for model, label in [("dmg", "DMG-B"), ("cgb", "CGB-E")]:
        report = read("activity-" + model)
        group = report["phrases"]
        snapshot = group["timing"]
        timing.append(
            [
                label,
                f"{snapshot['triggers']:,}",
                f"{snapshot['mean_abs']:.3f}",
                f"{snapshot['median']:g}",
                f"{snapshot['p95']:g}",
                snapshot["max"],
                f"{100 * snapshot['within_two'] / snapshot['triggers']:.2f}%",
            ]
        )
        for lane, part in group["audio"].items():
            audio.append(
                [
                    label,
                    lane,
                    part["cases"],
                    part["raw"],
                    part["worst_raw"],
                    part["spectrum"],
                    part["mean_abs_db"],
                ]
            )
        for lane, part in report["fine"]["audio"].items():
            tuned.append(
                [
                    label,
                    lane,
                    part["cases"],
                    part["raw"],
                    part["spectrum"],
                    part["update_time_mean_abs"],
                    part["update_time_max"],
                ]
            )
    return "\n\n".join(
        [
            table(
                [
                    "Model",
                    "Trigger rows",
                    "Mean error",
                    "Median",
                    "95th percentile",
                    "Maximum",
                    "Within 2 samples",
                ],
                timing,
            ),
            "The same phrases were recorded one solo at a time. Every row stays in place when measuring these unshifted correlations. The minimum is the lowest whole-phrase result for that solo.",
            table(
                ["Model", "Solo", "Phrases", "Mean waveform", "Minimum", "Spectrum", "Mean absolute dB"],
                audio,
            ),
            "A separate test starts a single voice at seven pitches and five fine settings. It then repeats each combination with C37, V34 and P02. All 630 timer values checked per model matched. The last two columns measure absolute error in samples for the first update after the starting pitch.",
            table(
                ["Model", "Channel", "Signals", "Mean waveform", "Spectrum", "Mean time error", "Maximum"],
                tuned,
            ),
        ]
    )


def chance():
    reports = [read("chance-" + model) for model in ("dmg", "cgb")]
    a, b = reports
    checks = []
    for label, test in zip(("DMG-B", "CGB-E"), reports):
        values = [v for group in test["phrase"].values() for v in group.values()]
        groups = list(test["transitions"]["groups"].values())
        checks.append(
            [
                label,
                f"{sum(v['cases'] for v in groups):,}",
                f"{sum(v['ticks'] for v in groups):,}",
                f"{sum(v['trials'] for v in values):,}",
                f"{max(abs(v['tracker'] / v['trials'] - v['chance']) for v in values):.2%}",
                f"{max(abs(v['firmware'] / v['trials'] - v['chance']) for v in values):.2%}",
            ]
        )

    def line(label, pair):
        left, right = pair
        if (
            left["firmware"] != right["firmware"]
            or left["trials"] != right["trials"]
            or left["chance"] != right["chance"]
        ):
            raise ValueError(f"Different targets for {label}")
        n = left["trials"]
        return [
            label,
            f"{n:,}",
            f"{left['chance']:.2%}",
            f"{left['tracker'] / n:.2%}",
            f"{right['tracker'] / n:.2%}",
            f"{left['firmware'] / n:.2%}",
        ]

    rows = []
    for section, key in (
        ("0y", "B00"),
        ("x0", "B80"),
        ("0y", "B08"),
        ("xx", "B88"),
        ("x0", "BF0"),
        ("0y", "B0F"),
    ):
        rows.append(line(f"Note {key}", (d["phrase"][section][key] for d in (a, b))))
    for label, key in [
        ("Silent", "silent"),
        ("Left only", "left"),
        ("Right only", "right"),
        ("Both hits", "both"),
    ]:
        rows.append(line(f"Kit B88 · {label}", (d["kit"]["counts"]["B88"][key] for d in (a, b))))
    for key in ("B02", "B82", "BF2"):
        rows.append(line(f"Table {key}", (d["table"][key] for d in (a, b))))
    return "\n\n".join(
        [
            table(["Event", "Trials each", "Rule", "LSDj DMG-B", "LSDj CGB-E", "Nibble"], rows),
            "The last two columns below give the largest absolute difference from the predicted event rate over 80 phrase settings. The pattern and tick counts cover deterministic commands. All those tick comparisons passed.",
            table(["Chip", "Patterns", "Ticks", "Note decisions", "LSDj error", "Nibble error"], checks),
        ]
    )


def arpeggios():
    timers, audio = [], []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("arpeggios-" + model)
        hits = data["tests"]["pitches"]
        t = data["tests"]["updates"]
        timers.append(
            [
                label,
                f"{hits['tested'] - hits['mismatches']:,} / {hits['tested']:,}",
                f"{t['triggers']:,}",
                f"{t['within_two']:,}",
                f"{t['mean_abs']:.3f}",
                f"{t['p95']:.0f}",
                t["max"],
            ]
        )
        for name, tag in [
            ("pulse", "Pulse alone"),
            ("plain", "Plain notes"),
            ("mixed", "Mixed commands"),
            ("repeat", "Other pulse repeats"),
            ("PU1", "All PU1"),
            ("PU2", "All PU2"),
        ]:
            a = data["audio"][name]
            audio.append(
                [
                    label,
                    tag,
                    a["cases"],
                    f"{a['raw']:.5f}",
                    f"{a['worst_raw']:.5f}",
                    f"{a['spectrum']:.5f}",
                    f"{a['mean_abs_db']:.4f}",
                ]
            )
    return "\n\n".join(
        [
            table(
                [
                    "Model",
                    "Pitch values",
                    "Updates",
                    "Within 2 samples",
                    "Mean absolute error",
                    "95th percentile",
                    "Worst",
                ],
                timers,
            ),
            "The audio covers the attacks as well as the intervening pitch changes. The two pulse rows pool the four groups by output channel. The worst waveform score is the lowest unshifted correlation of any phrase.",
            table(
                [
                    "Model",
                    "Accompaniment",
                    "Phrases",
                    "Mean waveform",
                    "Worst waveform",
                    "Spectrum",
                    "Mean absolute dB",
                ],
                audio,
            ),
        ]
    )


def onsets():
    reports = [read("onset-" + model) for model in ("dmg", "cgb")]
    rows = []
    for model, report in zip(("DMG-B", "CGB-E"), reports):
        for name, stats in report["summary"].items():
            rows.append(
                (
                    model,
                    name.capitalize(),
                    stats["cases"],
                    f"{stats['mean_abs_db']:.4f}",
                    f"{stats['worst_abs_db']:.4f}",
                    f"{stats['spectrum']:.5f}",
                    f"{stats['raw']:.4f}",
                    f"{stats['earliest']:+} to {stats['latest']:+}",
                )
            )
    first = table(
        [
            "Chip",
            "Later voice",
            "Runs",
            "Mean abs dB",
            "Worst abs dB",
            "Spectrum",
            "Raw",
            "Start error, samples",
        ],
        rows,
    )
    a, b = reports
    peak = max(abs(v[k][0] - v[k][1]) for r in reports for v in r["cold"] for k in ("early", "settled"))

    def pair(v):
        return " / ".join(f"{x:,.0f}" for x in v["settled"])

    return first + (
        f"\n\nIn the cold start on PU1 at 50% duty, the later window measured **{pair(a['cold'][1])}** "
        f"on DMG-B and **{pair(b['cold'][1])}** on CGB-E. Pairs are LSDj / Nibble, in signed 16-bit PCM units. "
        f"The largest difference between window means across all 16 cold starts was **{peak:.2f}**."
    )


def resync():
    rows, errors, timing, notes = [], [], [], []
    reports = [("DMG-B", read("resync-dmg")), ("CGB-E", read("resync-cgb"))]
    for label, data in reports:
        for bpm in ("128", "Other"):
            control = bpm != "128"
            key = "controls" if control else "signals"
            signal = data[key] if control else data[key]["128"]
            for ch, entry in signal.items():
                s = entry if control else entry["summary"]
                rows.append(
                    (
                        label + " " + ch,
                        bpm,
                        f"{s['audible']} / {s['count']}",
                        f"{s['mean_raw']:.4f}",
                        f"{s['worst_raw']:.4f}",
                        f"{s['mean_spectrum']:.4f}",
                        f"{s['mean_abs_db']:.3f}",
                        f"{s['worst_abs_db']:.3f}",
                        s["peak_exact"],
                        s["peak_max_error"],
                    )
                )
            summaries = [v if control else v["summary"] for v in signal.values()]
            count = sum(v["restarts"] for v in summaries)
            mean = sum(v["mean_abs_time"] * v["restarts"] for v in summaries) / count
            timing.append(
                (
                    label,
                    bpm,
                    f"{count:,}",
                    sum(v["unpaired"] for v in summaries),
                    f"{mean:.3f}",
                    max(v["worst_abs_time"] for v in summaries),
                    sum(v["quiet_mismatches"] for v in summaries),
                )
            )
            everything = [
                (tempo, ch, row)
                for tempo, group in data["signals"].items()
                if (tempo != "128") == control
                for ch, v in group.items()
                for row in v["trials"]
                if row[8] is not None
            ]
            at, ch, row = max(everything, key=lambda v: abs(v[2][10]))
            errors.append((label, bpm, at, ch, row[0], row[1], f"{row[10]:+.3f}", row[11], row[12]))
        starts = data["startup"]
        notes.append(
            f"At all {starts['tempos']} starting tempos, the first six R80 writes on each {label} voice "
            f"gave {starts['count']:,} timings with mean absolute error {starts['mean_samples']:.3f} "
            f"and maximum error {starts['max_samples']} samples."
        )
        moves = data["boundaries"]["tests"]
        movement = sum(v[2] for v in moves)
        notes.append(
            f"{label} matched {sum(v[2] == v[3] for v in moves)} of {len(moves)} boundary counts "
            f"({movement:,} reference restarts, largest paired offset {max(v[4] for v in moves)} samples)."
        )
    phase = reports[0][1]["shifted_starts"]["152"]["trials"]
    old = [v[11] for v in phase]
    new = {v[12] for v in phase}
    if len(new) != 1:
        raise ValueError("The deterministic start changed")
    return "\n\n".join(
        [
            table(
                [
                    "Chip",
                    "BPM",
                    "Restarts",
                    "Unpaired",
                    "Mean error, samples",
                    "Max, samples",
                    "Quiet mismatches",
                ],
                timing,
            ),
            " ".join(notes),
            table(
                [
                    "Chip and lane",
                    "BPM",
                    "Audible / total",
                    "Raw",
                    "Lowest",
                    "Spectrum",
                    "Mean dB",
                    "Max dB",
                    "Same peak",
                    "Max Δ Hz",
                ],
                rows,
            ),
            "These are the largest absolute level differences in each group. The key is the decimal tracker note code. "
            "The signed value is Nibble minus LSDj. A large change in the strongest noise bin may have little effect on the broad spectrum.",
            table(["Chip", "Group", "BPM", "Lane", "Key", "Command", "Δ dB", "LSDj Hz", "Nibble Hz"], errors),
            f"With the same B3 triangle and R80 at 152 BPM, the DMG-B tracker peaked at 358 Hz on {old.count(358)} "
            f"of {len(old)} starts and 717 Hz on {old.count(717)}. Nibble peaked at {new.pop()} Hz every time. "
            "These use delays of 0 through 23 display frames before Play. They sample one launch sequence, "
            "so the counts do not establish probabilities for an individual Game Boy.",
        ]
    )


def timed_pitch():
    reports = [read("pulse-audio-" + model)["summary"] for model in ("dmg", "cgb")]
    labels = {"grid": "Pulse", "extra": "Extra pulse", "wave": "WAV", "stacked": "Mixed triggers"}
    descriptions = {"C": "C", "P": "P", "V": "V", "R": "R8x"}
    rows = []
    for name, first in reports[0].items():
        group, _, command = name.partition(" ")
        label = labels[group] + (" " + descriptions[command] if command else "")
        second = reports[1][name]

        def pair(key):
            return f"{first[key]:.4f} / {second[key]:.4f}"

        rows.append((label, first["cases"], pair("raw"), pair("aligned"), pair("spectrum")))
    return table(["Signal", "Runs per chip", "At trigger", "Fixed lag", "Spectrum"], rows)


def physical():
    data = read("dmg-01")
    lines = ["| DMG-01 test | Result |", "| --- | --- |"]
    for pulse in data["cases"]:
        name = {1: "steady", 2: "narrow and rising", 5: "rising sweep", 6: "falling sweep"}[pulse["preset"]]
        if "correlation" in pulse:
            f, g = pulse["frequency_hz"]
            detail = f"**{f:.4f} Hz** on the recorded unit, **{g:.4f} Hz** in Nibble. "
            if pulse["preset"] == 1:
                a, b = pulse["negative_fraction"]
                detail += f"Negative for {a:.3%} and {b:.3%} of the window. "
            detail += f"Waveform correlation {pulse['correlation']:.6f}."
            if pulse["preset"] == 2:
                detail += (
                    f" Mean absolute normalized envelope error {pulse['normalized_level_mean_error']:.4f}."
                )
        else:
            detail = (
                f"Median frequency difference {pulse['median_relative_error_pct']:.3f}%, "
                f"worst {pulse['worst_relative_error_pct']:.3f}%."
            )
        lines.append(f"| Pulse {pulse['preset']}, {name} | {detail} |")
    for signal in data["noise"]:
        name = signal["name"].removesuffix(" noise")
        score = signal["full_correlation"]
        lines.append(f"| Noise {signal['preset']}, {name} | Whole-recording correlation {score:.6f}. |")
    return "\n".join(lines)


def analog():
    rows = []
    for case in read("analog")["cases"]:
        errors = case["relative_error_pct"]
        rows.append(
            (
                f"[{case['unit']}]({case['source']})",
                case["use"],
                *(f"{errors[model]:.3f}%" for model in ("DMG", "Pocket", "Color")),
            )
        )
    return table(["Measured unit", "Use", "DMG setting", "Pocket setting", "Color setting"], rows)


def noise_modes():
    rows = []
    for model in ("dmg", "cgb"):
        data = read("noise-modes-" + model)["tests"]
        for key, group in data.items():
            records = group["settings"]
            locks = group["clocks"]["silent_final_quarter"]
            rows.append(
                (
                    model.upper() + " " + key,
                    records["cases"],
                    records["pooled_cosine"],
                    records["mean_cosine_audible"],
                    records["both_quiet"],
                    records["single_quiet"],
                    f"{locks[0]} / {locks[1]}",
                )
            )
    return table(["Pitch", "Tests", "Pooled", "Mean", "Both quiet", "One quiet", "C37 tails, A / B"], rows)


def divider():
    rows = []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("divider-" + model)
        for mode in ("FREE", "SAFE"):
            sets = [data["standard"][mode], data["expanded"][mode]]
            varied = [part[mode] for part in data["varied"].values()]
            all_runs = [*sets, *varied]
            n = sum(s["trace"]["observations"] for s in all_runs)
            bad = sum(s["trace"]["different"] for s in all_runs)
            a = sets[1]["audio"]
            scores = [r["audio"]["pooled_cosine"] for r in varied]
            quiet = sum(s["audio"]["tail_disagree"] for s in all_runs)
            rows.append(
                (
                    label + " " + mode,
                    f"{n - bad:,} / {n:,}",
                    f"{a['pooled_cosine']:.5f}",
                    f"{a['mean_waveform_correlation_both_audible']:.5f}",
                    f"{a['mean_abs_db_both_audible']:.3f}",
                    f"{min(scores):.5f}–{max(scores):.5f}",
                    f"{quiet} / {sum(s['audio']['cases'] for s in all_runs)}",
                )
            )
    return table(
        ["Test", "State matches", "Spectrum", "Waveform", "Mean abs dB", "Other tempos", "Tails differ"], rows
    )


def chord_results():
    rows = []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("divider-" + model)
        for mode in ("FREE", "SAFE"):
            run = data["chords"][mode]
            check = run["independent_writes"]
            audio = run["audio"]
            n = check["tested"]
            rows.append(
                (
                    label + " " + mode,
                    audio["cases"],
                    f"{n - check['differences']:,} / {n:,}",
                    f"{audio['pooled_cosine']:.5f}",
                    f"{audio['mean_waveform_correlation_both_audible']:.5f}",
                    f"{audio['mean_abs_db_both_audible']:.3f}",
                    audio["tail_disagree"],
                )
            )
    return table(
        ["Test", "Notes", "Write delays matched", "Spectrum", "Waveform", "Mean abs dB", "Tails differ"], rows
    )


def repeated_noise():
    states, timing, audio, extremes = [], [], [], []
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("noise-hits-" + model)
        held = data["replay"]["held"]
        gated = data["replay"]["gated"]
        for detail, r, total, errors in (
            ("Both writes", held, "bus_checkpoints", "bus_mismatches"),
            ("New notes", held, "checkpoints", "mismatches"),
            ("After gate", gated, "checkpoints", "mismatches"),
        ):
            n = r[total]
            states.append([label, detail, r["phrases"], f"{r['same_pitch']:,}", f"{n - r[errors]:,} / {n:,}"])
        for group, name in (("development", "Development"), ("withheld", "Held back")):
            d = data[group]
            n = d["triggers"]
            timing.append(
                [
                    label,
                    name,
                    f"{n:,}",
                    f"{d['mean_abs_samples']:.3f}",
                    f"{d['max_abs_samples']:.3f}",
                    f"{100 * d['within_two'] / n:.2f}%",
                ]
            )
            a = d["all"]
            audio.append(
                [
                    label,
                    name,
                    a["cases"],
                    f"{a['raw']:.5f}",
                    f"{a['worst_raw']:.5f}",
                    f"{a['spectrum']:.5f}",
                    f"{a['mean_abs_db']:.4f}",
                ]
            )
            if group == "withheld":
                for title, k in (("Closest", "closest"), ("Least similar", "least_similar")):
                    row = d["hit_examples"][k]
                    extremes.append(
                        [
                            label,
                            title,
                            row["tempo"],
                            row["phrase"],
                            f"{row['row']:X}",
                            f"{row['waveform']:.5f}",
                            f"{row['delta']:+.3f}",
                        ]
                    )
    return "\n\n".join(
        [
            table(["Chip", "Check", "Phrases", "Repeated pitch", "Matching states"], states),
            "**Independent scheduling.** Each engine plays 16-row patterns with four active tracks. Only noise goes to the recorder. The development tempos were 131, 168 and 99 BPM. A second seed at 107, 137 and 157 BPM was held back. Each group has 96 phrases per tempo. Timing compares the final NR44 trigger on each row to its scheduled sample in Nibble. The reference uses 2 MHz bus timestamps relative to the first trigger.",
            table(["Chip", "Set", "Trigger rows", "Mean abs samples", "Max samples", "Within two"], timing),
            "Audio scores use the same first trigger and no further alignment. Each phrase has equal weight. The spectrum column compares successive overlapping windows. Noise can have nearly the same spectrum while yielding quite different sample values.",
            table(["Chip", "Set", "Phrases", "Mean waveform", "Minimum", "Spectrum", "Mean abs dB"], audio),
            "The extreme hits below use the first 1,024 samples from the final write on each row in the held-back set. Both windows must have a standard deviation above 100 PCM16 units. The phrase index starts at zero within the listed tempo. A positive timing difference means Nibble was late.",
            table(["Chip", "Hit", "BPM", "Phrase", "Row", "Waveform", "Δ samples"], extremes),
        ]
    )


def key_noise():
    rows = []
    native = read("native")["noise_pairs"]
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("noise-keys-" + model)
        for source, record in (
            ("Offline player", data["tracker_to_player"]),
            ("FM-1 USB", native[model]["tracker_to_usb"]),
        ):
            values = record["cosine"]
            n = len(values) // 2
            rows.append(
                [
                    label,
                    source,
                    f"{sum(values[::2]) / n:.5f}",
                    f"{sum(values[1::2]) / n:.5f}",
                    f"{record['score']:.5f}",
                    f"{record['minimum']:.5f}",
                    f"{record['mean_abs_db']:.3f}",
                ]
            )
    return table(["Chip", "Output vs LSDj", "15-bit", "7-bit", "All", "Minimum", "Mean abs dB"], rows)


def synth_keys():
    rows, clocks = [], []
    captured = read("native")["wave_keys"]
    for model, label in (("dmg", "DMG-B"), ("cgb", "CGB-E")):
        data = read("wave-keys-" + model)
        for source, record in (
            ("Player", data["tracker_to_player"]),
            ("FM-1 USB", captured[model]["tracker_to_usb"]),
        ):
            worst = record["raw"].index(min(record["raw"]))
            rows.append(
                [
                    label,
                    source,
                    f"{record['score']:.6f}",
                    f"{record['weakest_frame']:.6f}",
                    f"{record['mean_abs_db']:.3f}",
                    f"{record['raw_mean']:.4f}",
                    f"{record['raw'][worst]:.4f} ({worst:02X})",
                ]
            )
        delta = [
            abs(a - b) for key in data["contacts"] for a, b in zip(key["tracker"], key["player"], strict=True)
        ]
        clocks.append(
            [
                label,
                len(delta),
                sum(v <= 1 for v in delta),
                f"{sum(delta) / len(delta):.2f}",
                max(delta),
                f"{captured[model]['high_usb']['pitch_hz'][0]:.3f} Hz",
                f"{max(map(abs, captured[model]['high_change_db'])):.3f} dB",
            ]
        )
    return "\n\n".join(
        [
            table(
                ["Chip", "Output", "Spectrum", "Weakest window", "Mean abs dB", "Waveform", "Lowest (bank)"],
                rows,
            ),
            "The timing table compares each NR34 restart with the corresponding frame in the C renderer, relative to the initial attack. Each frame index also has to appear in order in the player. USB supplies audio only. The last two columns use 16 additional Manual strikes at C9. The timer selects 8,192 Hz. The measured peak uses a 0.336 Hz bin and the level column shows the largest absolute difference from LSDj.",
            table(
                ["Chip", "Transfers", "Within 1 sample", "Mean abs Δ", "Worst Δ", "USB peak", "C9 level"],
                clocks,
            ),
        ]
    )


def synthetic_noise():
    rows = []
    for model in ("dmg", "cgb"):
        data = read("noise-audio-" + model)["tests"]
        for group, label in [("changes", "Grid"), ("other", "Extra")]:
            moving = data[group]
            rows.append(
                (
                    model.upper() + " " + label,
                    moving["cases"],
                    moving["mean_spectral_cosine"],
                    moving["min_spectral_cosine"],
                    moving["mean_abs_level_db"],
                    moving["worst_abs_level_db"],
                )
            )
    return table(
        ["Model and set", "Runs", "Mean spectral cosine", "Lowest", "Mean absolute dB", "Worst dB"], rows
    )


def personal():
    records = []
    for m in read("personal")["models"]:
        model = {"dmg": "DMG-B", "cgb": "CGB-E"}[m["chip"]]
        for title, key in [
            ("Full boot to silent startup", "full_boot_to_browser"),
            ("LSDj to Nibble", "tracker_to_firmware"),
        ]:
            s = m[key]
            records.append(
                (
                    model,
                    title,
                    " / ".join(f"{v:.6f}" for v in s["row_rms_lr"]),
                    f"{s['spectrum']:.5f}",
                    f"{s['waveform']:.5f}",
                    f"{s['level_db']:+.3f}".replace("-", "−"),
                )
            )
    return table(
        ["Model", "Comparison", "Row RMS L / R", "Spectrum", "Waveform", "Level change (dB)"], records
    )


def release_summary():
    rows = []
    for chip, mix, run in mixes():
        scores = run["lsdj_to_fm1"]
        matched = sum(r["matched"] for r in mix["registers"].values())
        total = sum(r["tested"] for r in mix["registers"].values())

        def stereo(key):
            return " / ".join(f"{v:.4f}" for v in scores[key])

        rows.append(
            [chip, f"{matched}/{total}", stereo("spectral_cosine"), stereo("raw_waveform_correlation")]
        )
    gates = read("gates")
    board = read("build")
    stress = read("stress")
    tried = sum(len(r["cases"]) for r in stress)
    cuts = [sum(r["tested_cuts"] for r in read(tag)) for tag in ("power", "kit-power")]
    model = board["build_id"]
    return (
        f"Build **{model}** occupies {board['sizes']['flash']:,} bytes in the application slot and leaves "
        f"{board['sram_bytes']['free']:,} bytes of SRAM free. Both emulated flash models booted it. "
        f"The {tried} [audio stress runs](docs/stress.json) reported {sum(r['total_xruns'] for r in stress)} "
        f"underruns. The recovery tests interrupted [project saves](docs/power.json) at {cuts[0]} points "
        f"and [kit saves](docs/kit-power.json) at {cuts[1]} points across those models.\n\n"
        "For **Bit Test**, the unmodified LSDj program ran in SameBoy. The other side is the speaker stream "
        "from the compiled FM-1 package in emulation. Each pair below is left / right. A score of 1 means "
        "a perfect match on that measure.\n\n"
        + table(
            ["Game Boy model", "Pitch and noise settings", "Spectral cosine", "Waveform correlation"], rows
        )
        + "\n\nThe same notes can start with different oscillator phases. The spectrum and the individual "
        "samples measure different aspects of that sound. A separate [DMG-B circuit test](docs/gates.json) "
        f"matched the four-bit level at all {gates['total']:,} tested transitions. After lining up the first "
        f"edge of each signal, the largest timing difference was {gates['worst_us']:.4f} µs. "
        "[See the methods, exceptions and physical Game Boy measurements](docs/Authenticity.md)."
    )


def update_measurements():
    page = DOCS / "Authenticity.md"
    text = page.read_text()
    for name, builder in [
        ("mix", summary),
        ("solos", lanes),
        ("triggers", triggers),
        ("tones", signals),
        ("direct", direct),
        ("gates", gates),
        ("frames", transfers),
        ("high-notes", high_notes),
        ("sweep-clock", sweep_clock),
        ("speech", speech),
        ("pulse-sweep", pulse_sweep),
        ("manual", manual),
        ("wave-sound", wave_sound),
        ("bass", low_waves),
        ("noise", synthetic_noise),
        ("noise-hits", repeated_noise),
        ("noise-keys", key_noise),
        ("wave-keys", synth_keys),
        ("noise-modes", noise_modes),
        ("divider", divider),
        ("chords", chord_results),
        ("physical", physical),
        ("analog", analog),
        ("pitch", timed_pitch),
        ("resync", resync),
        ("onsets", onsets),
        ("spacing", start_spacing),
        ("widths", pulse_widths),
        ("activity", multi_voice),
        ("arpeggios", arpeggios),
        ("chance", chance),
        ("personal", personal),
    ]:
        opening = "<!-- begin " + name + " -->"
        closing = "<!-- end " + name + " -->"
        if text.count(opening) != 1 or text.count(closing) != 1:
            raise ValueError("Missing report section " + name)
        before = text.index(opening) + len(opening)
        after = text.index(closing, before)
        text = text[:before] + "\n" + builder() + "\n" + text[after:]
    if text != page.read_text():
        page.write_text(text)
    readme = DOCS.parent / "README.md"
    raw = readme.read_text()
    first, last = "<!-- begin rc -->", "<!-- end rc -->"
    if raw.count(first) != 1 or raw.count(last) != 1:
        raise ValueError("Missing RC results in README.md")
    start = raw.index(first) + len(first)
    body = raw[:start] + "\n" + release_summary() + "\n" + raw[raw.index(last, start) :]
    if raw != body:
        readme.write_text(body)


if __name__ == "__main__":
    update_measurements()
