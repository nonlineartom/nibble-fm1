# SPDX-License-Identifier: MPL-2.0
"""Compare independently rendered R8x voices and command boundaries."""

import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from bench import Cartridge, ROM
from formats import NB, FX, case, rows, FAST
from startup_test import tempo

NB.resync_render.restype = ct.c_void_p
TRACKS = ("PU1", "PU2", "WAV", "NOI")
SAMPLES = 16384
CONTROL = (96, 125, 152, 171, 196, 240)
COLUMNS = "note command restarts unpaired mean_abs_time worst_abs_time reference_rms nibble_rms raw spectrum delta_db reference_peak nibble_peak".split()


def simulate(model, ch, key, command, bpm, n, control=None):
    events = np.full(256, -1, dtype="<i4")
    ptr = NB.resync_render(
        key,
        ch,
        command,
        1 if model == "dmg" else 2,
        bpm,
        n,
        ct.c_void_p(events.ctypes.data),
        bytes(control) if control else None,
    )
    assert ptr
    signal = np.frombuffer(ct.string_at(ptr, n * 8), dtype="<i4")[::2].astype(float) / 256
    return signal, events[(events >= 0) & (events < n)]


def timestamp(bus, ch):
    writes = rows(bus, 0x14 + ch * 5)
    return writes[writes[:, 2] >= 128, 0].astype(int)


def stimuli(ch, primary):
    if primary:
        rates = range(16)
        keys = (
            [
                1,
                4,
                7,
                11,
                13,
                15,
                18,
                22,
                25,
                28,
                32,
                34,
                37,
                40,
                44,
                47,
                49,
                53,
                56,
                61,
                64,
                68,
                72,
                74,
                85,
                94,
            ]
            if ch < 3
            else [
                1,
                7,
                11,
                15,
                18,
                22,
                25,
                30,
                33,
                37,
                41,
                43,
                45,
                47,
                49,
                51,
                53,
                55,
                57,
                58,
                59,
                60,
                75,
                86,
                93,
                99,
                105,
                107,
                109,
                111,
                113,
                115,
                117,
                118,
                119,
                120,
            ]
        )
    else:
        rates = (0, 1, 3, 6, 10, 14, 15)
        keys = (
            [4, 11, 16, 22, 36, 42, 53, 65, 70, 79, 85, 91]
            if ch < 3
            else [27, 36, 46, 50, 54, 60, 75, 100, 105, 112, 117, 119]
        )
    for note in keys:
        for divider in rates:
            yield note, 0x80 + divider


def spectrum(x):
    return abs(np.fft.rfft(x.reshape(-1, 2048) * np.hanning(2048), axis=1)).ravel()


def peak(x):
    return int(abs(np.fft.rfft(x * np.hanning(len(x)), n=44100))[24:].argmax() + 24)


def cosine(x, y):
    return round(float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y))), 7)


def listen(cart, ch, note, effect, bpm, idle=0):
    audio, bus = case(cart, ch=ch, code=note, fx="R", param=effect, frames=28, idle=idle)
    events = timestamp(bus, ch)
    first = events[0]
    expected = events[1:] - first
    expected = expected[expected < SAMPLES]
    source = audio[first : first + SAMPLES, 0].astype(float)
    assert len(source) == SAMPLES
    signal, scheduled = simulate(cart.model, ch, note, effect, bpm, SAMPLES)
    n = min(len(expected), len(scheduled))
    delta = abs(expected[:n] - scheduled[:n])
    mismatch = len(scheduled) - len(expected)
    # Use the same window for every voice, without phase alignment.
    a = source[2048:]
    a -= a.mean()
    b = signal[2048:]
    b -= b.mean()
    x, y = float(a.std()), float(b.std())
    trial = [
        note,
        f"R{effect:02X}",
        len(expected),
        mismatch,
        round(float(delta.mean()), 4) if n else 0,
        int(delta.max()) if n else 0,
        round(x, 4),
        round(y, 4),
    ]
    # A very slow noise setting may never raise even one output bit.
    # Preserve both levels, and score silence agreement separately.
    if min(x, y) > 32:
        trial.extend(
            (
                cosine(a, b),
                cosine(spectrum(a), spectrum(b)),
                round(float(20 * np.log10(y / x)), 4),
                peak(a),
                peak(b),
            )
        )
    else:
        trial.extend([None] * 5)
    return trial


def score(trials):
    heard = np.array([t[8:] for t in trials if t[8] is not None])
    times = sum(t[2] for t in trials)
    return dict(
        count=len(trials),
        audible=len(heard),
        restarts=times,
        unpaired=sum(abs(t[3]) for t in trials),
        mean_abs_time=round(sum(t[4] * t[2] for t in trials) / max(1, times), 4),
        worst_abs_time=max(t[5] for t in trials),
        quiet_mismatches=sum((t[6] > 32) != (t[7] > 32) for t in trials),
        mean_raw=round(float(heard[:, 0].mean()), 7),
        worst_raw=round(float(heard[:, 0].min()), 7),
        mean_spectrum=round(float(heard[:, 1].mean()), 7),
        worst_spectrum=round(float(heard[:, 1].min()), 7),
        mean_abs_db=round(float(np.mean(abs(heard[:, 2]))), 5),
        worst_abs_db=round(float(np.max(abs(heard[:, 2]))), 5),
        peak_exact=int((heard[:, 3] == heard[:, 4]).sum()),
        peak_within_two=int((abs(heard[:, 3] - heard[:, 4]) <= 2).sum()),
        peak_max_error=int(np.max(abs(heard[:, 3] - heard[:, 4]))),
    )


def transition_cases(ch):
    # Start one held note with R80. Compare what happens before
    # another row or phrase. The last column counts new attacks.
    return [
        ("rest", 0, 6, 0, 255, "-", 0, 0),
        ("tie", 0, 6, 25, 255, "-", 0, 0),
        ("stop", 0, 6, 0, 255, "R", 143, 0),
        ("slower", 0, 6, 0, 255, "R", 131, 0),
        ("cut", 0, 6, 0, 255, "K", 0, 0),
        ("new", 0, 6, 25, ch, "-", 0, 1),
        ("same", 0, 6, 34, ch, "-", 0, 1),
        ("new speed", 0, 6, 25, ch, "R", 129, 1),
        ("patch", 0, 6, 0, ch, "-", 0, 0),
        ("short delay", 0, 6, 25, ch, "D", 3, 1),
        ("long delay", 0, 6, 25, ch, "D", 8, 1),
        ("tie delay", 0, 6, 25, 255, "D", 3, 0),
        ("miss", 0, 6, 25, ch, "B", 0, 0),
        ("next phrase", 1, 1, 25, ch, "-", 0, 1),
        ("next tie", 1, 1, 25, 255, "-", 0, 0),
        ("next blank", 1, 1, 0, 255, "-", 0, 0),
    ]


def verify_transition(cart, ch, spec):
    name, next_phrase, g, code, ins, cmd, arg, attacks = spec
    d = cart.reset([ch])
    d[0x1090:0x1092] = [g, 0]
    at = 16 * ch
    d[at] = 34
    d[0x4000 + at] = FX.index("R")
    d[0x4FF0 + at] = 0x80
    if next_phrase:
        # Allocate a separate phrase number in the next chain slot.
        d[0x2080 + 16 * ch + 1] = 4
        at = 64
    else:
        at += 1
    d[at] = code
    d[0x7000 + at] = ins
    d[0x4000 + at] = FX.index(cmd)
    d[0x4FF0 + at] = arg
    _, bus = cart.play(34)
    events = timestamp(bus, ch)
    frames = 17300 if next_phrase else 14700
    times = events[1:] - events[0]
    times = times[times < frames]
    # A new note's full trigger is distinct from a fast restart.
    if attacks:
        # Verify a unique ordinary attack near its own beat. At 128
        # BPM all of these notes arrive seven fast intervals per tick.
        tick = (16 if next_phrase else g) + (arg if cmd == "D" else 0)
        expected = round(tick * 7 * FAST)
        (idx,) = np.flatnonzero(abs(times - expected) < FAST / 3)
        times = np.delete(times, idx)
    _, rendered = simulate(
        cart.model, ch, 34, 128, 128, frames, (next_phrase, g, code, ins, FX.index(cmd), arg)
    )
    count = min(len(rendered), len(times))
    paired = abs(rendered[:count] - times[:count])
    return [TRACKS[ch], name, len(times), len(rendered), int(max(paired, default=0))]


def first_restarts(cart):
    # A song's first row can hide a short interrupt. Observe the first
    # six R80 writes themselves at every Project tempo on every lane.
    profiles = []
    for bpm in range(40, 296):
        tempo(cart, bpm)
        for ch, track in enumerate(TRACKS):
            _, bus = case(cart, ch=ch, code=36, fx="R", param=128, frames=8)
            ts = timestamp(bus, ch)
            a = ts[1:7] - ts[0]
            _, seen = simulate(cart.model, ch, 36, 128, bpm, 1000)
            b = seen[:6]
            assert len(a) == len(b) == 6
            profiles.append([bpm, track, a.tolist(), b.tolist()])
    diffs = np.array([np.subtract(r[2], r[3]) for r in profiles])
    return dict(
        tempos=256,
        count=diffs.size,
        max_samples=int(np.abs(diffs).max()),
        mean_samples=round(float(np.abs(diffs).mean()), 5),
        columns=["bpm", "lane", "tracker", "firmware"],
        profiles=profiles,
    )


def shifted_starts(cart, bpm):
    # Repeat the same phrase from an identical save. Change only
    # the idle time before pressing START in the original tracker.
    ch, key, effect = (2, 36, 0x80) if cart.model == "dmg" else (3, 36, 0x80)
    trials = [listen(cart, ch, key, effect, bpm, idle) for idle in range(24)]
    assert len({v[7] for v in trials}) == 1
    return dict(channel=TRACKS[ch], key=key, divider=effect - 127, delay_unit="LCD frames", trials=trials)


def measure(model):
    cart = Cartridge(model)
    signals = {}
    starts = {}
    for bpm in (128, *CONTROL):
        if bpm != 128:
            tempo(cart, bpm)
        signals[bpm] = {}
        for ch, name in enumerate(TRACKS):
            trials = [listen(cart, ch, note, cmd, bpm) for note, cmd in stimuli(ch, bpm == 128)]
            summary = score(trials)
            signals[bpm][name] = dict(summary=summary, trials=trials)
            print(bpm, name, summary, flush=True)
        starts[bpm] = shifted_starts(cart, bpm)
    other = {name: score([t for bpm in CONTROL for t in signals[bpm][name]["trials"]]) for name in TRACKS}
    cart = Cartridge(model)
    moves = [verify_transition(cart, ch, spec) for ch in range(4) for spec in transition_cases(ch)]
    check = [item for item in moves if item[2] != item[3]]
    print(model, "transition differences", check, flush=True)
    return dict(
        model=model,
        reference_sha256=sha256(ROM.read_bytes()).hexdigest(),
        columns=COLUMNS,
        samples=SAMPLES,
        skip=2048,
        control_tempos=list(CONTROL),
        controls=other,
        signals=signals,
        shifted_starts=starts,
        startup=first_restarts(cart),
        boundaries=dict(columns=["voice", "following", "reference", "firmware", "worst_time"], tests=moves),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=["dmg", "cgb"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    result = measure(args.model)
    args.out.write_text(json.dumps(result, separators=(",", ":")) + "\n")
