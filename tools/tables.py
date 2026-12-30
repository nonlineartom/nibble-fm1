#!/usr/bin/env python3
"""Build Nibble's oscillator periods and individual four-bit percussion hits.
No samples from another instrument or audio files are used.
"""

from pathlib import Path
import math, random
from itertools import chain


def array(name, kind, nums, width=16):
    nums = list(nums)
    lines = [f"static const {kind} {name}[{len(nums)}]={{"]
    for i in range(0, len(nums), width):
        lines.append("    " + ",".join(str(x) for x in nums[i : i + width]) + ",")
    return "\n".join(lines + ["};", ""])


def tone(m):
    return 440 * 2 ** ((m - 69) / 12)


def hit(bank, n):
    # One transient per pad. Decay and noise bandwidth distinguish the three sets.
    rate = 11468
    seed = random.Random(457 * bank + 71 * n + 13)
    lp, phase = 0.0, 0.0
    data = []
    for i in range(2048):
        t = i / rate
        raw = seed.uniform(-1, 1)
        lp += (raw - lp) * [0.42, 0.24, 0.66][bank]
        bright = raw - lp
        freq = [53, 178, 6120, 5040, 129, 188, 243, 980, 1270, 425, 720, 343, 97, 382, 320][n] * [
            1,
            0.82,
            1.25,
        ][bank]
        f = freq * (1 + (4.4 if n in (0, 12) else 0.68) * math.exp(-t * 95))
        phase += f * math.tau / rate
        wave = math.sin(phase)
        if bank == 1:
            wave = 0.8 * wave + 0.35 * math.sin(phase * 2 + 0.23)
        if bank == 2:
            wave = 0.73 * wave + 0.38 * math.sin(phase * 3.26) + 0.21 * math.sin(phase * 7.61)
        if n == 0:
            x = wave * math.exp(-t * 18) + raw * 0.55 * math.exp(-t * 525)
        elif n == 1:
            x = (lp * 1.7 + raw * 0.48) * math.exp(-t * 21) + wave * 0.9 * math.exp(-t * 44)
        elif n in (2, 3):
            x = (bright * 1.65 + wave * 0.28) * math.exp(-t * (110 if n == 2 else 20))
        elif n in (4, 5, 6):
            x = (wave + 0.32 * lp) * math.exp(-t * 21)
        elif n == 7:
            x = (wave + 0.32 * raw) * math.exp(-t * 84)
        elif n == 8:
            x = (lp * 1.5 + bright * 0.35) * sum(
                math.exp(-s * 58) for s in [t, t - 0.009, t - 0.021] if s >= 0
            )
        elif n == 9:
            x = (wave + 0.7 * math.sin(phase * 1.46)) * math.exp(-t * 24)
        elif n == 10:
            x = (wave + 0.5 * math.sin(phase * 2.73)) * math.exp(-t * 19)
        elif n == 11:
            x = (wave * 0.6 + raw * 0.5) * math.exp(-t * 52)
        elif n == 12:
            x = (1 if wave > 0 else -1) * math.exp(-t * 25)
        elif n == 13:
            x = math.sin(phase * (1 + 8 * t)) * math.exp(-t * 24)
        else:
            x = bright * math.exp(-t * 15) * (1 if i % 238 < 155 else 0.2)
        x *= min(1, (2048 - i) / 144)
        data.append(max(0, min(15, round(8 + x * 7))))
    while len(data) > 64 and data[-32:] == [8] * 32:
        data = data[:-32]
    return [a * 16 + b for a, b in zip(data[::2], data[1::2])]


def impulse_table(taps):
    # Fractional-delay impulses for band-limiting instantaneous DAC transitions.
    # DC gain is *exactly* one for every sub-sample offset. A small table also
    # keeps the audio interrupt independent of runtime trig and allocation.
    for n in range(33):
        h = []
        for j in range(taps):
            x = j - (taps // 2 - 1) - n / 32
            window = 0.42 + 0.5 * math.cos(math.tau * x / taps) + 0.08 * math.cos(2 * math.tau * x / taps)

            # Integrate across a sample to match the measured rolloff in the
            # reference's upper octaves. The aperture response is sinc(f/Fs).
            def lowpass(u):
                return math.sin(0.94 * math.pi * u) / (math.pi * u) if u else 0.94

            h.append(window * sum(lowpass(x + (k - 3.5) / 8) for k in range(8)) / 8)
        q = [round(16384 * val / sum(h)) for val in h]
        q[taps // 2 - int(n < 16)] += 16384 - sum(q)
        yield from q


def partial_tables():
    """Additive wave bases, independently calculated from the Fourier series.

    Each row holds 32 signed points before phase shaping, volume and distortion.
    Round full sums once. Individual resonance components truncate instead.
    Eight decimal places of pi reproduce the measured peak quantization of
    the third, seventh and ninth partials in this fixed-point setting.
    """
    low, high, harmonics = [], [], []
    for series in ("saw", "square", "triangle"):
        step = 1 if series == "saw" else 2
        frequencies = range(1, 18, step)
        nrows = 16 // step
        for h in range(nrows):
            for j in range(32):

                def component(k, pi):
                    value = 63 * math.sin(pi * k * j / 16) / k
                    if series == "triangle":
                        value *= (-1 if k & 2 else 1) / k
                    return value

                # High pass includes the 17th partial, which aliases to
                # the 15th with reversed sign at this wavelength.
                values = [component(k, math.pi) for k in frequencies]
                low.append(round(sum(values[:h])))
                high.append(round(sum(values[h:])))
                harmonics.append(int(component(frequencies[h - 1], 3.14159265)) if h else 0)
        harmonics.extend(
            int(63 * math.sin(3.14159265 * 15 * j / 16) / 15) if step == 2 and series != "triangle" else 0
            for j in range(32)
        )
    return [
        array("bank_low", "int8_t", low),
        array("bank_high", "int8_t", high),
        array("bank_part", "int8_t", harmonics),
    ]


def make():
    out = ["// Generated by tools/tables.py. SPDX-License-Identifier: MPL-2.0\n"]
    # DMG periods through the extended arpeggio octave, with the end guard. Fractional
    # pitch interpolates between the rounded timers, not the ideal frequencies.
    out.append(
        array("nb_period", "uint16_t", [min(2048, round(131072 / tone(m))) for m in range(35, 144)] + [0])
    )
    # All unique NR43 rates, sorted low to high. Prefer smaller divider codes
    # for the same frequency so that Sxy changes have the expected result.
    noise = {}
    for shift in range(14):
        for code in range(8):
            noise[(code * 2 or 1) << shift] = shift * 16 + code
    assert len(noise) == 60
    out.append(array("noise_shape", "uint8_t", [noise[d] for d in sorted(noise, reverse=True)]))
    out.append(array("impulse", "int16_t", impulse_table(48)))
    out.append(array("noise_impulse", "int16_t", impulse_table(24)))
    # The periodic high-register WAV path feeds the reconstructed voltage
    # through the same FIR at once per host sample. Undo that additional
    # sample-and-hold aperture only for harmonics below Nyquist.
    gains = []
    for divisor in range(16):
        for harmonic in range(1, 6):
            if harmonic > divisor // 3:
                gains.append(0)
            else:
                x = math.pi * harmonic * 65536 / (44100 * divisor)
                gains.append(round(4096 * x / math.sin(x)))
    out.append(array("wave_gain", "uint16_t", gains))
    out.append(array("nb_sine", "int8_t", (round(127 * math.sin(i * math.tau / 256)) for i in range(256))))
    out.extend(partial_tables())
    sounds = [hit(b, n) for b in range(3) for n in range(15)]
    ends = [0]
    for x in sounds:
        ends.append(ends[-1] + len(x) * 2)
    out.append(array("hit_ends", "uint32_t", ends))
    out.append(array("hit_data", "uint8_t", chain.from_iterable(sounds), 24))
    dst = Path(__file__).resolve().parents[1] / "fm1" / "tables.h"
    src = "\n".join(out).replace("static const int8_t nb_sine", "const int8_t nb_sine")
    src = src.replace("static const int8_t bank_", "const int8_t bank_")
    if not dst.exists() or dst.read_text() != src:
        dst.write_text(src)
    print(f"Pitch tables and {len(sounds)} hits, {ends[-1] // 2} bytes of packed samples.")


if __name__ == "__main__":
    make()
