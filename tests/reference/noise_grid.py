# SPDX-License-Identifier: MPL-2.0
"""Derive chord timing classes without using any reference data."""

from collections import defaultdict
import random
from statistics import median


def band(note):
    # Long, short, short above the signed boundary, five fast settings,
    # and wrapped. Classification is prior to wrapping the offset.
    return 0 if note <= 60 else 1 if note < 96 else 2 if note < 116 else note - 113 if note <= 120 else 8


def timing_key(note, value):
    x, y = value >> 4, value & 15
    direction = 4 if not x else 2 if not y else 3 if x == y else int(y < x)
    return band(note) << 12 | band(note + x) << 8 | band(note + y) << 4 | direction


def buckets():
    # One key for each pattern of bands and motion. The tags are computed
    # from the control ranges. Do not select an example for its measured fit.
    pairs = defaultdict(list)
    for note in range(1, 121):
        for value in range(1, 256):
            pairs[timing_key(note, value)].append((note, value))
    assert len(pairs) == 186 and sum(map(len, pairs.values())) == 30600
    return pairs


def representatives():
    rows = []
    for tag, choices in sorted(buckets().items()):
        center = median(sorted({note for note, value in choices}))

        def rank(pair):
            note, value = pair
            x, y = value >> 4, value & 15
            return abs(note - center), abs(max(x, y) - 6) + abs(min(x, y) - 3), x + y, -note

        rows.append((tag, min(choices, key=rank)))
    return rows


def extra_chords():
    # Cover every class with a second example wherever one exists.
    ordered = buckets()
    calibration = dict(representatives())
    rng = random.Random(0x4E42434D)
    chosen = []
    for tag in sorted(ordered):
        ordered[tag].remove(calibration[tag])
        if ordered[tag]:
            chosen.append(rng.choice(ordered[tag]))
    others = [pair for row in ordered.values() for pair in row if pair not in chosen]
    chosen.extend(rng.sample(others, 64))
    assert len(set(chosen)) == len(chosen) == 200
    assert not (set(chosen) & set(calibration.values()))
    for note, value in chosen:
        yield note, "C", value
