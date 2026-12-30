# SPDX-License-Identifier: MPL-2.0
"""Generate the firmware delay data and verify a release from the same reports."""

import hashlib


def header(mono, color):
    assert (mono["model"], color["model"]) == ("dmg", "cgb")
    assert mono["reference_sha256"] == color["reference_sha256"]
    keys = mono["chord_keys"]
    assert len(keys) == 186 and keys == sorted(set(keys)) == color["chord_keys"]
    for data, base in ((mono, 42), (color, 57)):
        assert data["base_rows"] == base and data["ticks_per_row"] == 64
        assert len(data["delays"]) == data["profile_rows"] == base + 2 * len(keys)
        assert all(len(row) == 64 for row in data["delays"])
        raw = bytes(value for row in data["delays"] for value in row)
        assert len(raw) == data["bytes"] and hashlib.sha256(raw).hexdigest() == data["table_sha256"]
    rows = mono["delays"][:42] + color["delays"][:57] + mono["delays"][42:] + color["delays"][57:]
    assert len(rows) == 843
    src = [
        "// SPDX-License-Identifier: MPL-2.0",
        "// Measured by tests/reference/noise_timing.py. Delays in APU clocks.",
        "// Decode as (100 + byte) x 2 on DMG or (100 + byte) on CGB.",
        "// A chord key holds the bands of the three notes and their direction.",
        "// clang-format off",
        "enum { NOISE_CHORD_BASE = 99, NOISE_CHORDS = 186 };",
        "static const uint16_t noise_keys[NOISE_CHORDS] = {",
    ]
    for i in range(0, len(keys), 12):
        src.append("    " + ",".join(f"0x{key:04x}" for key in keys[i : i + 12]) + ",")
    src += ["};", "static const uint8_t noise_delay[843][64] = {"]
    registers = ("long", "short low", "short high")
    for i, row in enumerate(rows):
        if i < 84 and i % 7 == 0:
            src.append(
                f"    // {('DMG', 'CGB')[i // 42]} {('FREE', 'SAFE')[i // 21 % 2]} {registers[i // 7 % 3]}"
            )
        elif 84 <= i < 99 and (i - 84) % 5 == 0:
            src.append(f"    // CGB SAFE vibrato {registers[(i - 84) // 5]}")
        elif i >= 99 and (i - 99) % len(keys) == 0:
            block = (i - 99) // len(keys)
            src.append(f"    // {('DMG', 'CGB')[block // 2]} {('FREE', 'SAFE')[block % 2]} chord directions")
        src.append("    {" + ",".join(map(str, row)) + "},")
    src.extend(["};", "// clang-format on", ""])
    return "\n".join(src)
