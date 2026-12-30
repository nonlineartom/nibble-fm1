# SPDX-License-Identifier: MPL-2.0
"""Read the finished package with the platform installer's offline parser.
No MIDI backend is constructed and no port is opened.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("NIBBLE_CACHE", ROOT.parent / ".cache/nibble")).resolve()
sys.path.insert(0, str(CACHE / "base/tools"))
from fm1_install import load_package

OUTPUT = ROOT / "fm1/build"
PKG = OUTPUT / "nibble.fwsc"
LOG = (ROOT / "build/logs/firmware.log").read_text()
product, image, digest = load_package(PKG, False)
assert product == "FM-1_74200"
assert len(image) == PKG.stat().st_size - 20
assert hashlib.sha256(PKG.read_bytes()).digest() == digest
manifest = json.loads((OUTPUT / "firmware.json").read_text())
assert manifest["hardware"]["models"] == ["FM-1"]
assert set(manifest["hardware"]["flash"]) == {"856014", "B36014"}
sizes = json.loads((OUTPUT / "sizes.json").read_text())
assert sizes["flash"] == (OUTPUT / "nibble.bin").stat().st_size
assert sizes["flash"] <= sizes["app_slot"]
assert sizes["app_slot"] + 0x5044 == 0x93000
stats = {
    "package": product,
    "sha256": digest.hex(),
    "package_bytes": PKG.stat().st_size,
    "build_id": re.search(r"build\s+([A-F\d]{8})\s+\(FM1B_BUILD", LOG)[1],
    "hardware": manifest["hardware"],
    "sizes": sizes,
}
for stack in ("main", "interrupt"):
    found = re.search(rf"{stack} stack: ([\d,]+) B at most \(static\) of ([\d,]+)", LOG)
    used, available = [int(value.replace(",", "")) for value in found.groups()]
    assert used < available
    stats[stack + "_stack_bytes"] = {"bound": used, "budget": available}
used, total = map(int, re.search(r"SRAM (\d+) B of (\d+)", LOG).groups())
assert used == sizes["pool"] + sizes["ramtext"] + sizes["ram"]
assert total - used >= 8192
stats["sram_bytes"] = {"used": used, "total": total, "free": total - used}
assert "register access: felucca-bsp only" in LOG
# In addition to the platform's load proximity check, verify the hot WAV
# helper uses two register inputs, consumes the product and returns.
assert "no 64-bit multiply inlined beside a load" in LOG
disassembly = (OUTPUT / "nibble.dis").read_text()
code = disassembly.split("\nwave_advance:\n", 1)[1].splitlines()[:3]
body = [line.split("\t")[-1].strip() for line in code]
pair = re.fullmatch(r"(r\d+_r\d+) = r\d+ \* r\d+ \(u\)", body[0])
assert pair and body[1:] == [pair[1] + " >>= 21", "rts"], body
stats["cpu"] = {"platform_load_check": True, "wave_advance": body}
print(stats)
(ROOT / "docs/build.json").write_text(json.dumps(stats, indent=2) + "\n")
