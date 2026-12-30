#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Optional end-to-end verification using the official Java sample encoder.

No ROM input, playback or user audio. The only input is BankCheck's test ramp.
Only the small, hash-pinned Java sources live in the temporary directory.
"""

from hashlib import sha256
from pathlib import Path
import os
import shutil
import subprocess as sp
import tempfile
from urllib.request import urlopen

REV = "f6a2d01b0a1af1edfa897b36f0bdd6dcb57ecf81"
URL = "https://raw.githubusercontent.com/jkotlinski/lsdpatch/" + REV + "/src/main/java/"
ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "kitEditor/sbc": "df73874903cf74a3bb2edd90a41eaa6189881d2c0a8ffef2da0d1512fbed22f7",
    "kitEditor/Sample": "d1cf64d3a2f93be6a2d692074ed4899a14a8cf6a38b4d58d4b618954a122f138",
    "kitEditor/Sound": "a044d28b0c98ac632086eb5872f079ff9be7ff48f8a3ac944791e32341ab7503",
    "com/laszlosystems/libresample4j/Resampler": "51192b80e886cdbbd17f00978be44552502f4ebd523d44130d90591429475248",
    "com/laszlosystems/libresample4j/FilterKit": "c5117fcf013f807b94eed28e4d49d7fe834763d20360659bebdefdcf8b19402f",
    "com/laszlosystems/libresample4j/SampleBuffers": "02d9606939c49c2b910c68c3407ce6f49ed3529ea2b7bf8d65adef9cfb4ccda1",
}


def main():
    java = Path(os.environ.get("JAVA_HOME", "/opt/homebrew/opt/openjdk@17")) / "bin"
    javac = java / "javac" if (java / "javac").is_file() else shutil.which("javac")
    if not javac:
        raise SystemExit("Set JAVA_HOME to a JDK for the optional Patcher test.")
    sp.run(["node", "tests/kits.cjs"], cwd=ROOT, check=True)
    sample = (ROOT / "build/browser/check.kit").read_bytes()[0x60:]
    assert len(sample) == 16288
    with tempfile.TemporaryDirectory() as tmp:
        sources = [Path(__file__).with_name("BankCheck.java").resolve()]
        for source, digest in FILES.items():
            with urlopen(URL + source + ".java", timeout=30) as response:
                src = response.read(1_000_000)
            if sha256(src).hexdigest() != digest:
                raise SystemExit("Unexpected source file at pinned revision " + source)
            filename = Path(tmp, Path(source).name + ".java")
            filename.write_bytes(src)
            sources.append(filename)
        sp.run([javac, "-proc:none", "-d", tmp, *sources], cwd=tmp, check=True)
        result = sp.check_output(
            [Path(javac).with_name("java"), "-cp", tmp, "kitEditor.BankCheck"],
            cwd=tmp,
            text=True,
        )
    assert result.strip() == sha256(sample).hexdigest()
    print("All 16,288 PCM bytes matched LSDj Patcher", REV, result.strip())


if __name__ == "__main__":
    main()
