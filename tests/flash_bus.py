# SPDX-License-Identifier: MPL-2.0
"""Check the two peripheral addresses left open by the stock FM-1 emulator."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tarfile
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("NIBBLE_CACHE", ROOT.parent / ".cache/nibble")).resolve()
REV = "c782d1ea02d02b65b957e5b54378220f407d2886"
SOURCE = Path(os.environ.get("FM1_EMU_SOURCE", CACHE / "emu-src"))
WORK = ROOT / "build/controller"
IMAGE = ROOT / "fm1/build/nibble.fwsc"
PROBE = ROOT / "tests/flash_probe.rs"


def insert(file, key, addition, before=False):
    data = file.read_text()
    assert data.count(key) == 1, (file, key)
    file.write_text(data.replace(key, addition + key if before else key + addition))


def prepare():
    # Use only an archive of the pinned revision. Do not edit a checkout.
    if not SOURCE.exists():
        sp.run(
            [
                "git",
                "clone",
                "--no-checkout",
                "--depth=1",
                "--branch",
                "v0.6.1",
                "https://github.com/joakimeriksson/fm1-emu.git",
                SOURCE,
            ],
            check=True,
        )
    parts = ["fm1-core", "fm1-isa", "fm1-soc", "fm1-emu"]
    dirs = ["crates/" + n for n in parts]
    data = sp.check_output(
        ["git", "-C", SOURCE, "archive", "--format=tar", REV, "Cargo.toml", "LICENSE", *dirs]
    )
    WORK.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as output:
        tmp = Path(output)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as f:
            f.extractall(tmp, filter="data")
        manifest = tmp / "Cargo.toml"
        data = manifest.read_text()
        manifest.write_text(
            data[: data.index("members =")]
            + f"members = {json.dumps(dirs)}\n"
            + data[data.index("[workspace.package]") :]
        )
        soc = tmp / "crates/fm1-soc/src/lib.rs"
        main = tmp / "crates/fm1-emu/src/main.rs"
        shutil.copyfile(PROBE, soc.parent / PROBE.name)
        insert(soc, "pub struct Soc {", "\n    pub nb_probe: flash_probe::FlashProbe,")
        insert(soc, "unknown_log: Vec::new(),", "\n            nb_probe: flash_probe::FlashProbe::new(),")
        with soc.open("a") as f:
            f.write("\npub mod flash_probe;\n")
        # All non-RAM byte and halfword reads pass through read32. The
        # runner checks the PC before each CPU step, including cache hits.
        insert(
            soc,
            "fn read32(&mut self, addr: u32) -> u32 {",
            """
        if addr.wrapping_sub(XIP_BASE) < 0x0100_0000 { self.nb_probe.data(addr); }
        if addr == 0x100c0 { return self.nb_probe.reset_source(); }
        if addr == 0x40200 { return self.nb_probe.read(); }
""",
        )
        insert(
            soc,
            "fn write32(&mut self, addr: u32, value: u32) {",
            """
        if addr == 0x40200 { self.nb_probe.write(value); return; }
""",
        )
        insert(
            main,
            "soc.take_boot(&cpus[0]);",
            """
    if let Ok(path) = std::env::var("NB_PREVIOUS") {
        soc.restore_flash(&std::fs::read(path).unwrap());
    }
    """,
            True,
        )
        insert(
            main,
            "let stepped = if cpu.core_id ==",
            """
            if cpu.pc.wrapping_sub(XIP_BASE) < 0x0100_0000 { soc.nb_probe.instruction(cpu.pc); }
            """,
            True,
        )
        insert(
            main,
            "let mmio = soc.unknown_accesses();",
            """
        soc.nb_probe.report();
        std::fs::write("state.bin", &soc.flash.mem).unwrap();
""",
        )
        # Four local crates only. Build products stay below build/controller.
        env = dict(
            os.environ,
            CARGO_TARGET_DIR=str(WORK / "target"),
            CARGO_HOME=str(WORK / "cargo"),
            CARGO_PROFILE_RELEASE_STRIP="none",
            RUSTFLAGS="-Cstrip=none",
        )
        tests = tmp / "probe-tests"
        sp.run(["rustc", "--test", "--edition=2021", PROBE, "-o", tests], env=env, check=True)
        sp.run([tests], env=dict(env, NB_FLASH_MODE="1", NB_FLASH_WAIT="1", NB_RESET="32"), check=True)
        sp.run(["cargo", "build", "--release", "--offline", "--bin", "fm1-emu"], cwd=tmp, env=env, check=True)
    return WORK / "target/release/fm1-emu"


def exercise(exe, chip, mode, wait, reset, keys, ms, previous=None):
    key = f"{chip}-{mode}-{wait}-{reset}"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FM1_", "NB_"))}
    env.update(FM1_STRICT="1", NB_FLASH_MODE=str(mode), NB_FLASH_WAIT=str(wait), NB_RESET=str(reset))
    if previous is not None:
        env["NB_PREVIOUS"] = str(previous)
    folder = WORK / key
    folder.mkdir(exist_ok=True, parents=True)
    state = folder / "state.bin"
    state.unlink(missing_ok=True)
    args = [
        exe,
        "--fwsc",
        IMAGE,
        "--ms",
        str(ms),
        "--flash-chip",
        chip,
        "--keys",
        keys,
        "--snap",
        str(ms - 40),
    ]
    (folder / "work").mkdir(exist_ok=True)
    result = sp.run(args, env=env, stdout=sp.PIPE, stderr=sp.STDOUT, cwd=folder, text=True, timeout=170)
    (folder / "run.log").write_text(result.stdout)
    assert result.returncode == 0, (key, result.stdout[-900:])
    text = result.stdout
    assert "display_on=true" in text and f"time {ms} ms" in text and "unknown MMIO" not in text, text[-1024:]
    fields = re.search(r"^NB_PROBE (.*)$", text, re.M)
    assert fields
    counts = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", fields[1])}
    assert min(counts["reads"], counts["fetches"]) > 0
    flash = state.read_bytes()
    assert len(flash) == 1048576
    print(key, counts, flush=True)
    with Image.open(folder / "work" / f"lcd_{ms - 40}.bmp") as capture:
        display = capture.convert("RGB")
        display.save(folder / "display.png")
        # Pinned LCD footer from a visually inspected save and refusal.
        expected = (
            "bcab99f86c5c697dd76ef5a1caa1370d037578a87d6aa944e2b386b9289e4d5d"
            if mode < 6
            else "626be5e91045b15852efd16171e0d6f0554e639908ba3229c842dd43efdf17bb"
        )
        assert digest(display.crop((0, 211, 240, 240)).tobytes()) == expected, "Check the LCD status"
    return counts, state


SETTINGS = [(0, 0, 0), (1, 3, 32), (5, 19, 0), (6, 0, 32), (7, 0, 0)]
DURATION = 2410


def digest(data):
    return hashlib.sha256(data).hexdigest()


def suite(exe, chip):
    attempts = []
    previous = None
    for mode, wait, reset in SETTINGS:
        valid = mode < 6
        note = 8 if valid else 9
        keys = f"150:pot:700,1040-1180:REC,1220-1350:n{note},1430-1550:REC,1650-1770:SAVE"
        counts, output = exercise(exe, chip, mode, wait, reset, keys, DURATION, None if valid else previous)
        state = output.read_bytes()
        start = 0x97000
        block = state[start : start + 32768]
        song = block[32 : 32 + 32536]
        assert block[:4] == b"FMF1" and song[:4] == b"NIB1" and song[8:16] == b"BIT TEST"
        assert song[5216] == 26 and zlib.crc32(song[8:]) == int.from_bytes(song[4:8], "little")
        if valid:
            assert counts["windows"] >= 200 and counts["refused"] == 0
            assert counts["stalls"] == 2 * wait * counts["windows"]
            if previous is not None:
                assert previous.read_bytes()[start : start + 32768] == block
            else:
                previous = output
        else:
            assert counts["windows"] == counts["stalls"] == 0 and counts["refused"] > 0
            assert state == previous.read_bytes(), "Unsupported mode changed flash"
        attempts.append(
            dict(
                mode=mode,
                reset=reset,
                busy_polls=wait,
                save="committed" if valid else "refused",
                song_sha256=digest(song),
                **counts,
            )
        )
    return dict(model=chip, tests=attempts)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "docs/controller.json")
    args = ap.parse_args()
    package = digest(IMAGE.read_bytes())
    exe = prepare()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda model: suite(exe, model), ["p25q80", "uc25hq80"]))
    assert package == digest(IMAGE.read_bytes())
    data = dict(
        sha256=package,
        emulator=REV,
        probe_sha256=digest(PROBE.read_bytes()),
        duration_ms=DURATION,
        models=results,
    )
    args.out.write_text(json.dumps(data, indent=2) + "\n")
    screens = args.out.parent / "screens"
    screens.mkdir(exist_ok=True)
    for key, name in [("p25q80-5-19-0", "controller-save"), ("uc25hq80-6-0-32", "controller-refuse")]:
        shutil.copyfile(WORK / key / "display.png", screens / (name + ".png"))
