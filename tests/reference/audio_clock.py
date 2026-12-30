# SPDX-License-Identifier: MPL-2.0
"""Measure NR43/44 write times from the emulator, with no instruction trace."""

import ctypes as ct
import numpy as np
from bench import backend

backend.gb_clocks.restype = ct.c_void_p


def clocks(bus):
    size = backend.gb_times()
    assert 1 < size < 4096
    data = np.frombuffer(ct.string_at(backend.gb_clocks(), size * 36), "<u4").reshape(-1, 9).astype(np.int64)
    expected = bus[(bus[:, 1] == 0x22) | (bus[:, 1] == 0x23)]
    assert np.array_equal(expected, data[:, :3])
    assert list(data[:2, 1]) == [0x22, 0x23] and data[1, 2] >= 128
    # The low byte of the 2 MHz divider is enough to disambiguate the
    # 47.55 clocks within a sample. APU work pending at the CPU write
    # contributes to the edge time, independently of the last sample.
    samples, phase, pending = data[:, 0], data[:, 3], data[:, 4]
    coarse = ((samples - samples[1]) * 2097152 + 22050) // 44100
    sub = phase + pending
    offset = (sub - sub[1] - coarse + 128) % 256 - 128
    assert np.max(np.abs(offset)) <= 49
    data[:, 0] = coarse + offset
    return data
