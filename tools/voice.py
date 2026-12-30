#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Create Nibble's original four-bit voice. No ROM, recordings or sample input.

Each consonant or vowel is excited by a glottal pulse train and/or a
shaped breath source. Three resonators move between two vowel shapes.
The frame counts and loop flags follow the WAV transfer counts observed
in instrument 40. A zero count means the allophone can be sustained.
"""

import math
from pathlib import Path

RATE = 32 * 4194304 / 11704
LOOP = 23  # seven pitch periods in 23 WAV frames

# Code, transfer count, level in tenths of a DAC step, start F1 F2 F3,
# end F1 F2, breath percentage, articulation.
SOUNDS = """
AA    0 29 750 1130 2460 750 1130  0 vowel
AE    0 24 670 1670 2480 670 1670  0 vowel
AO    0 31 640  940 2290 640  940  0 vowel
AR   72 20 720 1160 1740 430 1420  0 vowel
AW   93 21 760 1170 2260 340  910  0 dip
AX   65 15 440 1230 2150 390 1360  3 vowel
AY   62 30 760 1180 2400 330 2120  0 dip
BB1   3 21 360 1300 2110 490 1570 30 pop
BB2  18 18 300 1020 1820 550 1570 24 pop
CH   53  8 420 1450 2940 470 1520 98 hiss
DD1  16 18 250 1570 2570 460 1510 15 pop
DD2  16  5 340 1710 3380 450 1570 80 pop
DH1  76 12 270 1030 2380 360 1380 28 buzz
DH2  64 13 230 1070 2470 420 1280 24 buzz
EH    0 22 610 1730 2530 610 1730  0 vowel
EL   56 19 420 1090 2250 360  895  0 vowel
ER1  39 22 540 1310 1610 460 1290  0 vowel
ER2  76 21 555 1320 1660 390 1330  0 dip
EY   72 23 560 1750 2290 300 2230  0 dip
FF    0  5 460 1490 3050 460 1490 99 breath
GG1  26 10 270 1830 2250 520 1490 35 pop
GG2  18  6 320 1500 1690 460 1330 82 pop
GG3  25 16 290 1560 1770 460 1280 22 pop
HH1  42  9 330 1320 2060 560 1820 84 breath
HH2  46  6 510 1180 2020 330  910 92 breath
IH    0 19 410 1840 2630 410 1840  0 vowel
IY   62 21 310 2210 2770 250 2340  0 vowel
JH   35  6 330 1410 3220 380 1570 72 hiss
KK1  41  6 480 1560 2920 380 1920 99 pop
KK2  49  6 410 1470 2240 310 1520 99 pop
KK3  28  6 460 1320 1770 340 1180 96 pop
LL   20 20 430 1080 2490 400 1290  2 vowel
MM   67  6 240  950 1850 245 1090  8 nasal
NG   83 11 245  920 2420 280 1070  2 nasal
NN1  62  8 210 1550 2360 275 1510  4 nasal
NN2  50 19 270 1530 2230 435 1520  4 nasal
OR   86 22 520  910 1630 410 1210  0 vowel
OW   63 24 510  920 2140 310  850  0 dip
OY  105 23 530  890 2210 315 2190  0 dip
PP   53  6 380 1050 2180 490 1320 99 pop
RR1  72 26 410 1040 1690 485 1290  0 vowel
RR2  30 28 450  980 1810 400 1140  0 vowel
SH   95  8 480 1330 2400 510 1430 98 hiss
SS    0  6 490 1470 4150 490 1470 99 hiss
TH    0  5 430 1600 2970 430 1600 98 breath
TT1  11 28 310 1540 2300 420 1480 28 pop
TT2  28  6 420 1650 3400 440 1930 99 pop
UH    0 17 345 1130 2040 345 1130  0 vowel
UW1  23 30 430 1750 2270 320 1180  0 dip
UW2  63 20 350 1400 2100 310 1040  0 vowel
VV   87  6 240 1100 2380 335 1180 46 buzz
WH   41 16 360  850 2120 540 1140 27 breath
WW   53 27 310  790 2110 480 1020  0 vowel
XR  100 16 590 1660 1800 475 1320  2 dip
YR   89 20 340 2070 1810 540 1460  0 dip
YY1  33 12 260 2260 2440 355 1840  1 vowel
YY2  46 18 290 2120 2530 445 1730  0 vowel
ZH   26  9 370 1460 2440 440 1540 86 hiss
ZZ   34  9 280 1570 3940 355 1510 55 hiss
"""


def allophone(number, fields):
    name, *numbers, kind = fields
    count, loud, f1, f2, f3, end1, end2, breath = map(int, numbers)
    loop = not count
    length = (count or LOOP) * 32
    warmup = length if loop else 0
    seed = 0x6575 + number * 4817
    pitch = 7 / (LOOP * 32)
    history = [[0.0, 0.0] for _ in range(3)]
    samples = []
    phase = 0.0
    for i in range(-warmup, length):
        if loop and i == 0:
            phase = 0.0
            seed = 0x6575 + number * 4817
        x = (i % length) / length
        seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
        air = (seed / 2147483648 - 1) * 1.732
        t = max(0, min(1, (x - 0.12) / (0.56 if kind == "dip" else 0.78)))
        t = t * t * (3 - 2 * t)
        freq = (f1 + t * (end1 - f1), f2 + t * (end2 - f2), f3)
        advance = pitch * (1 if loop else 1.018 - 0.037 * x)
        pulse = max(0, 1 - min(phase, 1 - phase) / advance) * 10
        phase = (phase + advance) % 1
        amount = breath / 100
        if kind == "pop":
            amount = max(amount, 1 - x * 5)
        src = pulse * (1 - amount) + air * amount
        weights = (1, 0.46, 0.23)
        if kind == "hiss":
            weights = (0.12, 0.2, 1)
        elif kind == "nasal":
            weights = (1, 0.13, 0.1)
        elif kind in ("buzz", "breath"):
            weights = (0.75, 0.6, 0.5)
        # Damped, zero-DC, parallel formant resonators.
        level = 0.0
        for j, hz in enumerate(freq):
            width = (92, 126, 195)[j] + amount * 260
            r = math.exp(-math.pi * width / RATE)
            a, b = history[j]
            y = src + 2 * r * math.cos(math.tau * hz / RATE) * a - r * r * b
            history[j] = [y, a]
            level += weights[j] * (y - b) * math.sqrt(1 - r)
        level += air * amount * (0.85 if kind == "breath" else 0.2)
        if kind == "nasal":
            level += 0.55 * math.sin(math.tau * phase)
        if kind == "pop":
            level *= math.exp(-x * (4.5 if breath > 70 else 2.1))
        if not loop:
            level *= min(1, (i + 1) / (9 if kind == "pop" else 68), (length - i) / min(120, length * 0.23))
        if i >= 0:
            samples.append(level)
    mean = sum(samples) / length
    rms = math.sqrt(sum((x - mean) ** 2 for x in samples) / length)
    amplitude = loud / 10 / rms
    points = [max(0, min(15, round(7.5 + (x - mean) * amplitude))) for x in samples]
    out = []
    for i in range(0, len(points), 32):
        # The first read after triggering NR34 is sample 1.
        frame = [points[i + 31]] + points[i : i + 31]
        out.extend(16 * a + b for a, b in zip(frame[::2], frame[1::2]))
    return name, count, out


def header():
    info = ["    {0,0}, // empty"]
    data = []
    for n, spec in enumerate(SOUNDS.strip().splitlines(), 1):
        name, count, sound = allophone(n, spec.split())
        info.append(f"    {{{len(data) // 16},{count}}}, // {name}")
        data.extend(sound)
    assert len(info) == 60 and len(data) // 16 < 65536
    strings = [
        "// SPDX-License-Identifier: MPL-2.0",
        "// Generated by tools/voice.py. Original resonator synthesis.",
        "#pragma once",
        f"#define NB_VOICE_LOOP {LOOP}",
        "static const struct { uint16_t start, length; } nb_voice_blocks[NB_PHONES] = {",
        *info,
        "};",
        "static const uint8_t nb_voice_frames[][16] = {",
    ]
    for i in range(0, len(data), 16):
        strings.append("    {" + ",".join(map(str, data[i : i + 16])) + "},")
    return "\n".join(strings + ["};", ""])


if __name__ == "__main__":
    (Path(__file__).resolve().parents[1] / "fm1/voice_data.h").write_text(header())
