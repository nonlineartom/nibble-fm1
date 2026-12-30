# SPDX-License-Identifier: MPL-2.0
"""Define matched test settings in the cartridge SRAM and FM-1 firmware."""

import ctypes as ct
import numpy as np
from bench import BUILD

NB = ct.CDLL(str(BUILD / "nbbench.so"))
NB.render.restype = ct.c_void_p
probe = NB.probe
FX = "-ABCDEFGHKLMOPRSTVWZ"
FAST = 44100 * 11704 / 4194304


def synth(n):
    return np.frombuffer(ct.string_at(NB.render(n), n * 8), dtype="<i4").reshape(-1, 2)


def case(
    cart, ch=0, code=34, duty=2, env=0xF0, fx="-", param=0, vib=1, pitch=0, frames=12, safe=None, idle=0
):
    ram = cart.reset([ch])
    p = 0x3080 + 16 * ch
    ram[ch * 16] = code
    ram[0x4000 + ch * 16] = FX.index(fx)
    ram[0x4FF0 + ch * 16] = param
    ram[p + 5] = vib | (0, 16, 128, 64)[pitch]
    if ch != 2:
        ram[p + 1] = env
    if ch < 2:
        ram[p + 7] = (duty << 6) | 3
    if ch == 2:
        # A triangular ramp written by the test, including its four-bit quantization.
        vals = list(range(16)) + list(reversed(range(16)))
        ram[0x6000:0x6010] = [x * 16 + y for x, y in zip(vals[::2], vals[1::2])]
    NB.prepare(ch, code, duty, env, FX.index(fx), param, vib | (pitch << 3))
    if safe is not None:
        assert ch == 3 and safe in (0, 1)
        ram[p + 2] = safe
        NB.player_model(1 if cart.model == "dmg" else 2, safe)
    if idle:
        from bench import run

        run("", idle)
    audio, bus = cart.play(frames)
    return audio, bus


def rows(bus, addr):
    return bus[bus[:, 1] == addr]


def periods(bus, ch=0):
    reg = 0x13 + 5 * ch
    out = []
    low = None
    for time, addr, b in bus.astype(int):
        if addr == reg:
            low = b
        if low is not None and addr == reg + 1:
            out.append((time, 2048 - 256 * (b & 7) - low))
    return np.array(out)


def pair(cart, **kwargs):
    a, b = case(cart, frames=75, **kwargs)
    ch = kwargs.get("ch", 0)
    start = rows(b, (0x14, 0x19, 0x1E, 0x23)[ch])[0, 0]
    NB.player_model(1 if cart.model == "dmg" else 2, 0)
    x = a[start : start + 44100, 0].astype(float)
    y = synth(44100)[:, 0].astype(float)
    return x, y, b
