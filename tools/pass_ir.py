# SPDX-License-Identifier: MPL-2.0
"""Preserve optimised IR for fm1-base's stack check. The pi32v2 disassembler
can consume the first byte of code after inline dispatch tables as data. Use
branches for the panel's two button switches so it can bound every path.
Synchronise the codec's first render at boot in the pinned platform build.
"""

from pathlib import Path
from sys import argv

source = Path(argv[1]).read_text()
if len(argv) == 3:
    lines = source.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith("define ") and "@nb_button_press(" in line:
            lines[i] = line.replace(" {", ' "no-jump-tables"="true" {')
    # fm1-base clocks the DMA with two zeroed halves throughout app_init
    # while interrupts are disabled. Its stale request could put the first
    # render a few cycles before the next half ends. Publish the existing
    # zeros using the BSP's normal acknowledgement, then allow interrupts.
    # Only at full boot (priority 4), never at reboot or on the audio path.
    boot = [
        i
        for i in range(2, len(lines))
        if "call void @fm1_irq_enable_all()" in lines[i]
        and "call void @fm1_guard_lock_top()" in lines[i - 1]
        and "@fm1_timer5_start(ptr noundef @isr_timer5, i32 noundef 4)" in lines[i - 2]
    ]
    if len(boot) != 1 or "define internal void @fm1_audio_ack_half()" not in source:
        raise SystemExit("Review audio startup for this fm1-base/toolchain revision.")
    lines.insert(boot[0], lines[boot[0]].replace("@fm1_irq_enable_all()", "@fm1_audio_ack_half()"))
    source = "".join(lines)
Path(argv[2]).write_text(source)
