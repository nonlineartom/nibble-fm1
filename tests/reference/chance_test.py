# SPDX-License-Identifier: MPL-2.0
"""Compare chance behavior on real LSDj and Nibble without assuming shared RNG state."""

import argparse
import ctypes as ct
import hashlib
import json
import random
from itertools import chain
from pathlib import Path

import numpy as np
from bench import ROM, Cartridge
from formats import FAST, FX, NB, periods, rows
from kit_test import play

SEED = 3047
COUNT = 1792
STRIDES = (1, 7, 11, 13, 5)
NOTES = (34, 34, 34, 55)
TIMER = {"dmg": 1, "cgb": 2}


def setup(cart, voices=range(4)):
    data = cart.reset(voices)
    data[0x1090:0x1092] = 1, 0
    for i in voices:
        j = i * 16
        data[j : j + 16] = [NOTES[i]] * 16
        data[0x7000 + j : 0x7010 + j] = [i] * 16
    return data


def triggers(bus, ch):
    return bus[(bus[:, 1] == [20, 25, 30, 35][ch]) & (bus[:, 2] >= 128), 0].astype(int)


def sample_at(series, ts):
    index = np.searchsorted(series[:, 0], ts + 320, side="right") - 1
    assert index.min() >= 0
    return series[index, 1]


def capture_notes(cart, args, n):
    data = setup(cart)
    for ch, values in enumerate(args):
        data[0x4000 + 16 * ch : 0x4010 + 16 * ch] = [FX.index("B")] * 16
        data[0x4FF0 + 16 * ch : 0x5000 + 16 * ch] = list(map(int, values))
    _, bus = cart.play(int(1.17 * n) + 12)
    # PU1 starts with a guaranteed note. Group triggers by the actual
    # 128 BPM timer lattice, leaving room for code between APU writes.
    assert (args[0, 0] & 15) == 15 or (args[0, 0] >> 4) == 15
    start = int(triggers(bus, 0)[0])
    period = round(1834828 / 128)
    times = start + np.rint(((np.arange(1, n + 1) * period) // 2048 - period // 2048) * FAST).astype(int)
    activity = []
    for ch in range(4):
        t = triggers(bus, ch)
        a = np.searchsorted(t, times + 320) - np.searchsorted(t, times - 320)
        assert a.max() <= 1 and a.sum() == (t < times[-1] + 320).sum()
        pitch = periods(bus, ch) if ch != 3 else rows(bus, 34)[:, [0, 2]]
        assert np.all(sample_at(pitch, t[: a.sum()]) == (298 if ch != 3 else 5))
        activity.append(a)
    return np.array(activity)


def firmware(model, args, kit, n):
    events = np.zeros(n, np.uint8)
    assert len(args) == 64
    assert NB.chances(args, TIMER[model], int(kit), n, ct.c_void_p(events.ctypes.data)) == 1
    if kit:
        return events
    return ((events[:, None] >> np.arange(4)) & 1).T


def summary(probability, observations, n):
    counts = np.array(observations).astype(int)
    error = np.abs(counts / n - probability)
    if probability in (0, 1):
        assert not np.any(error)
    else:
        assert error.max() < 0.055, (counts, n, probability)
    return {
        "trials": n,
        "chance": probability,
        "tracker": int(counts[0]),
        "firmware": int(counts[1]),
        "max_error": float(error.max()),
    }


def phrase(cart):
    bets = {}
    for group in ("0y", "x0", "xx", "sum15", "x8"):
        count = np.zeros((2, 4, 16), int)
        for r, stride in enumerate(STRIDES):
            # Rotate each value through different tracks and positions.
            index = np.array([(stride * (np.arange(16) + ch * (r + 3)) + 15) % 16 for ch in range(4)])
            choice = np.arange(16)
            args = {
                "0y": choice,
                "x0": choice * 16,
                "xx": choice * 17,
                "sum15": 15 * choice + 15,
                "x8": choice * 16 + 8,
            }[group]
            pattern = args[index].astype(np.uint8)
            observed = capture_notes(cart, pattern, COUNT)
            # Give each rotation its own part of the seeded stream by playing
            # a whole number of additional phrase cycles before counting.
            other = firmware(cart.model, pattern.tobytes(), False, COUNT * (r + 1))[:, -COUNT:]
            for i, data in enumerate((observed, other)):
                for ch in range(4):
                    count[i, ch, index[ch]] += data[ch].reshape(-1, 16).sum(0)
        result = {}
        for k, a in enumerate(args):
            x, y = divmod(int(a), 16)
            prob = 1 - (15 - x) * (15 - y) / 225
            trials = COUNT // 16 * len(STRIDES)
            stats = summary(prob, count[:, :, k].sum(1), 4 * trials)
            assert np.max(np.abs(count[:, :, k] / trials - prob)) < 0.11
            result[f"B{a:02X}"] = stats
        bets[group] = result
        print(cart.model, group, max(it["max_error"] for it in result.values()), flush=True)
    return bets


def kit(cart):
    # Compare the cartridge with itself in memory to infer which hit(s)
    # it kept. Only the hit masks enter the report.
    def stream(note, cmd="-", arg=0):
        bus = play(cart, note=note, fx=cmd, arg=arg, length=2, frames=8)
        return bus[bus[:, 1] >= 48, 2]

    trials = {}
    baseline = {note: stream(note) for note in (0x10, 0x02, 0x12)}
    assert min(map(len, baseline.values())) > 0
    for arg, expected in ((0, 0), (0xF0, 0x10), (0x0F, 2), (0xFF, 0x12)):
        writes = stream(0x12, "B", arg)
        matches = [i for i, samples in baseline.items() if np.array_equal(samples, writes)]
        assert (matches == [expected]) if expected else not writes.size
        simulated = firmware(cart.model, bytes([arg] * 64), True, 32)
        assert np.all(simulated == expected)
        trials[f"B{arg:02X}"] = f"{expected:02X}"
    # Use a continuous PU1 trigger as a timing reference. Identify the
    # two-block wave write at each step from the tracker's own controls.
    signatures = {bytes(v.astype(np.uint8)): note for note, v in baseline.items()}
    signatures[b""] = 0
    assert len(signatures) == 4
    outcomes = {}
    for arg in (8, 0x80, 0x88, 0xAA, 0x18, 0x3B):
        data = setup(cart, [0, 2])
        data[32:48] = [0x12] * 16
        data[0x4020:0x4030] = [FX.index("B")] * 16
        data[0x5010:0x5020] = [arg] * 16
        data[0x30A0:0x30B0] = [2, 0xA8, 0, 2, 255, 1, 0, 3, 0, 0, 0xD0, 2, 0, 0, 0, 0]
        _, bus = cart.play(int(1.17 * COUNT) + 18)
        pulses = triggers(bus, 0)
        wave = bus[bus[:, 1] >= 48]
        cuts = np.searchsorted(wave[:, 0], pulses - 275)
        assert len(cuts) > COUNT
        observed = np.array(
            [
                signatures[bytes(wave[left:right, 2].astype(np.uint8))]
                for left, right in zip(cuts[:COUNT], cuts[1 : COUNT + 1])
            ]
        )
        simulated = firmware(cart.model, bytes([arg] * 64), True, COUNT)
        assert np.isin(simulated, list(signatures.values())).all()
        left, right = (arg >> 4) / 15, (arg & 15) / 15
        outcomes[f"B{arg:02X}"] = {}
        for label, mask, prob in [
            ("silent", 0, (1 - left) * (1 - right)),
            ("left", 0x10, left * (1 - right)),
            ("right", 2, (1 - left) * right),
            ("both", 0x12, left * right),
        ]:
            scores = [(v == mask).sum() for v in (observed, simulated)]
            outcomes[f"B{arg:02X}"][label] = summary(prob, scores, COUNT)
    return {"masks": trials, "counts": outcomes}


def sequence(cells, table=None, n=COUNT):
    NB.sequence_setup(cells, bytes(table or bytes(96)), bytes([1] + [0] * 31), int(table is not None), 0, 0)
    return np.array([NB.sequence_step() for i in range(n)])


def jumps(cart):
    result = {}
    for arg in (2, 0x12, 0x82, 0xE2, 0xF2):
        data = setup(cart, [0])
        data[0x3086] = 32
        table = bytearray(96)
        data[0x3482] = table[6 * 2 + 1] = 12
        data[0x3680] = table[2] = FX.index("B")
        data[0x3880] = table[3] = arg
        _, bus = cart.play(int(1.17 * COUNT) + 12)
        observed = sample_at(periods(bus), triggers(bus, 0)[:COUNT])
        simulated = sequence(bytes([34, 0, 0, 0] * 16), table) & 4095
        counts = []
        for v in (observed, simulated):
            assert len(v) == COUNT and np.isin(v, [298, 149]).all()
            counts.append((v == 149).sum())
        result[f"B{arg:02X}"] = summary((arg >> 4) / 16, counts, COUNT)
    return result


def offsets(cart):
    result = {}
    for start, arg in ((0x12, 0x22), (0x15, 0x30), (0x31, 4), (0x12, 0)):
        data = setup(cart, [0])
        data[0x4000:0x4010] = [FX.index("M")] + [FX.index("Z")] * 15
        data[0x4FF0:0x5000] = [start] + [arg] * 15
        _, bus = cart.play(int(1.17 * COUNT) + 12)
        observed = sample_at(rows(bus, 36)[:, [0, 2]], triggers(bus, 0)[:COUNT])
        cells = bytes([34, 0, FX.index("M"), start] + [34, 0, FX.index("Z"), arg] * 15)
        simulated = (sequence(cells) >> 16) & 119
        group = {}
        expected = [start + 16 * x + y for x in range((arg >> 4) + 1) for y in range((arg & 15) + 1)]
        for label, z in (("tracker", observed), ("firmware", simulated)):
            assert len(z) == COUNT and np.all(z[::16] == start)
            v = z[np.arange(COUNT) % 16 != 0]
            values, counts = np.unique(v, return_counts=True)
            assert values.tolist() == expected
            assert np.max(np.abs(counts / len(v) - 1 / len(values))) < 0.055
            group[label] = dict(zip(map(lambda k: f"{k:02X}", expected), counts.tolist()))
        result[f"M{start:02X} Z{arg:02X}"] = group
    return result


def varied(count=64, seed=SEED):
    rand = random.Random(seed)
    for shape in ["chords", "slide", "hop", "table", "twist", "tablehop"]:
        for i in range(count):
            groove = rand.choice([1, 2, 3, 4])
            notes = [rand.randint(12, 39) for _ in range(16)]
            ids = [0] * 16
            kw = {}

            def gen(codes):
                return {j: rand.choice(codes) for j in range(16) if rand.random() < 0.63}

            if shape == "chords":
                for j in range(1, 16):
                    if rand.random() < 0.66:
                        notes[j] = 0
                    if not notes[j] or rand.random() < 0.5:
                        ids[j] = 255
                kw["commands"] = gen(["C47", "C00", "C30", "C74", "C01", "C07", "C37", "Z00"])
            if shape == "slide":
                for j in range(1, 16):
                    if rand.random() < 0.49:
                        ids[j] = 255
                kw["commands"] = gen(["L01", "L02", "L04", "L06", "L09", "L10", "Z00"])
            if shape == "hop":
                kw["commands"] = {
                    j: f"H{rand.randint(1, 4):x}{rand.randint(j + 1, 15):x}"
                    for j in rand.sample(range(15), 4)
                }
            if shape == "table":
                kw["left"] = gen(["C47", "C00", "C30", "C74", "C01", "C07", "C37", "Z00"])
                kw["right"] = gen(["W01", "W03", "Z00", "M10", "M53", "O02", "O01", "O03"])
                kw["step"] = bool(i % 2)
                if not kw["step"]:
                    notes = [13]
                    ids = [0]
                kw["table"] = [rand.randint(0, 9) for _ in range(16)]
            if shape == "twist":
                kw["commands"] = gen(
                    [
                        "B00",
                        "BF0",
                        "B0F",
                        "BFF",
                        "D01",
                        "D02",
                        "D07",
                        "M12",
                        "W02",
                        "K01",
                        "O01",
                        "Z00",
                        "Z00",
                        "Z00",
                    ]
                )
            if shape == "tablehop":
                kw["left"] = {
                    j: f"H{rand.randint(1, 4):x}{rand.randint(j + 1, 15):x}"
                    for j in rand.sample(range(15), 4)
                }
                kw["table"] = [rand.randint(0, 9) for _ in range(16)]
                notes = [13]
                ids = [0]
            yield shape, dict(notes=notes, ids=ids, count=74, groove=(groove,), **kw)


def scripts():
    # Change only one class of command at a time. Check empty rows, rests,
    # two forms of note re-attack, loop boundaries and both table columns.
    for cmd in ("B00", "B0F", "BF0", "D02", "D06", "D0A", "K02", "C47", "M20", "O01", "W03", "L01", "L06"):
        for gap in (1, 2, 6):
            yield "repeat", {"commands": {0: cmd, **{i: "Z00" for i in range(gap, 16)}}}
    for cmd in ("B00", "D02", "C47", "W01"):
        yield "forward", {"commands": {0: cmd, 2: "H14", 4: "Z00", 5: "Z00", 7: "Z00", 8: "Z00"}}
        yield "wrap", {"commands": {0: "Z00", 1: "Z00", 15: cmd}}
    for cmd in ("O01", "M20", "W01", "C47", "L02", "B02"):
        for step in (False, True):
            repeat = {0: cmd, 1: "Z00", 2: "Z00"}
            yield "left", dict(left=repeat, step=step, table=[0, 3, 7])
            yield "right", dict(right=repeat, step=step)
    for col in (
        {2: "H14", 6: "H18"},
        {2: "H24", 6: "H10"},
        {2: "H10", 6: "H23"},
        {2: "H23", 6: "H17"},
        {2: "H36"},
        {2: "H14", 6: "H00"},
        {2: "H14", 4: "H16"},
        {2: "H24", 4: "H36"},
    ):
        yield "track_hops", dict(commands=col, groove=(1,))
        yield "table_hops", dict(notes=[13], ids=[0], left=col, table=list(range(16)), groove=(6,))
    for cmd in ("H00", "H10", "H20", "HF0"):
        yield "self", dict(commands={0: cmd}, groove=(1,))
    for delay in ("D02", "D03", "D04", "D06"):
        yield "missed", dict(commands={1: delay, 2: "B00", 3: "Z00"}, groove=(2,))
    for cmds in (
        {0: "C47", 1: "C37"},
        {0: "C47", 2: "C30"},
        {0: "C30", 2: "C47"},
        {0: "C47", 2: "C00", 5: "C37"},
        {0: "C47", 1: "C00", 4: "C37"},
        {0: "C47", 2: "C36"},
    ):
        yield "held_chord", dict(commands=cmds, notes=[13], ids=[0], groove=(1,))
        yield "tied_chord", dict(commands=cmds, ids=[0] + [255] * 15, groove=(1,))


def transitions(cart):
    from sequence_test import compare

    data = cart.reset()
    data[0] = 13
    _, bus = cart.play(8)
    origin = int(periods(bus)[0, 0])
    results = {}
    digest = hashlib.sha256()
    for name, patch in chain(scripts(), varied()):
        case = dict(notes=list(range(13, 29)), ids=[0] * 16, count=68, groove=(3,))
        case.update(patch)
        digest.update(json.dumps(case, sort_keys=True, separators=(",", ":")).encode())
        diff = compare(cart, origin, **case)
        assert not diff, (name, patch, diff[:1])
        summary = results.setdefault(name, {"cases": 0, "ticks": 0})
        summary["cases"] += 1
        summary["ticks"] += case["count"]
    return {"seed": SEED, "pattern_sha256": digest.hexdigest(), "groups": results}


def study(cart):
    return {
        "model": cart.model,
        "reference_sha256": hashlib.sha256(ROM.read_bytes()).hexdigest(),
        "stride": list(STRIDES),
        "count": COUNT,
        "transitions": transitions(cart),
        "phrase": phrase(cart),
        "kit": kit(cart),
        "table": jumps(cart),
        "offsets": offsets(cart),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=TIMER, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = study(Cartridge(args.model))
    args.out.write_text(json.dumps(result, indent=2) + "\n")
