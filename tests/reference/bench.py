# SPDX-License-Identifier: MPL-2.0
"""Run a supplied tracker in an isolated, headless Game Boy. No production dependencies."""

import ctypes as ct
import os
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / "build/ref"
CACHE = Path(os.environ.get("NIBBLE_CACHE", ROOT.parent / ".cache/nibble"))
SB = Path(os.environ.get("SAMEBOY_DIR", CACHE / "ref/sameboy"))
ROM = Path(os.environ.get("LSDJ_ROM", CACHE / "ref/lsdj9_4_2.gb"))
backend = ct.CDLL(str(BUILD / "gbbench.so"))
for name in ("gb_ram", "gb_display", "gb_events", "gb_audio"):
    getattr(backend, name).restype = ct.c_void_p


def start(model="dmg"):
    boot = SB / f"build/bin/BootROMs/{model}_boot.bin"
    size = backend.gb_begin(bytes(boot), bytes(ROM), model == "cgb")
    if size != 131072:
        raise RuntimeError(
            f"Check SameBoy boot file ({boot}) and LSDJ_ROM. Expected 128 KiB SRAM, got {size}"
        )
    return (ct.c_ubyte * size).from_address(backend.gb_ram())


def capture():
    frames, writes = backend.gb_samples(), backend.gb_writes()
    aud = np.frombuffer(ct.string_at(backend.gb_audio(), frames * 4), dtype="<i2").reshape(-1, 2)
    reg = np.frombuffer(ct.string_at(backend.gb_events(), writes * 8), dtype="<u4").reshape(-1, 2)
    data = np.column_stack((reg[:, 0], reg[:, 1] >> 8, reg[:, 1] & 255))
    assert frames < 44100 * 40 and writes < 1 << 19, "measurement buffer full"
    return aud, data


def view(path="reference.png"):
    from PIL import Image

    rgba = ct.string_at(backend.gb_display(), 160 * 144 * 4)
    Image.frombytes("RGBA", (160, 144), rgba).save(BUILD / path)


def run(buttons="", frames=6):
    mask = sum(1 << "rludabst".index(b) for b in buttons)
    backend.gb_run(mask, frames)


def tap(buttons, frames=6):
    run(buttons, frames)
    run("", frames)


def restore():
    if backend.gb_restore():
        raise RuntimeError("SameBoy checkpoint load failed")


if __name__ == "__main__":
    ram = start()
    run("", 240)
    print("Boot", bytes(ram[0x7FF0:0x8000]).hex(), len(capture()[1]))
    view()


def navigate(direction):
    # The tracker waits for SELECT to be held before it reads the direction.
    run("s")
    run("s" + direction, 4)
    run("s", 3)
    run("", 13)


class Cartridge:
    """Start with freshly initialized save memory and enter four single-note phrases by hand."""

    def __init__(self, model="dmg"):
        self.model = model
        ram = start(model)
        blank = BUILD / ("blank-" + model + ".sav")
        if blank.exists():
            ram[:] = blank.read_bytes()
            run("", 330)
        else:
            run("", 2100)
            assert bytes(ram[0x7FF0:0x7FF2]) == b"rb"
            blank.write_bytes(bytes(ram))
        for ch in range(4):
            if ch:
                tap("r")
            tap("a")
            for _ in range(2):
                navigate("r")
                tap("a")
            for _ in range(2):
                navigate("l")
        assert ram[0x1290:0x1294] == [0, 1, 2, 3]
        assert [ram[i * 16] for i in range(4)] == [1, 1, 1, 49]
        self.ram = ram
        self.defaults = bytes(ram[:0x8000])
        backend.gb_mark()

    def reset(self, channels=(0,)):
        restore()
        # Direct access is to the cartridge project data only. The executable is untouched.
        self.ram = (ct.c_ubyte * 131072).from_address(backend.gb_ram())
        self.ram[:0x8000] = self.defaults
        for ch in range(4):
            if ch not in channels:
                self.ram[0x1290 + ch] = 255
        return self.ram

    def play(self, frames=35):
        backend.gb_zero()
        run("t", 5)
        run("", frames - 5)
        return capture()
