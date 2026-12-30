# SPDX-License-Identifier: MPL-2.0
"""Build the private song comparator from public source. No tracker or boot ROM inputs."""

from base64 import b64encode
from pathlib import Path
import os
import subprocess


def compile_worker(root, cache):
    sb = Path(os.environ.get("SAMEBOY_DIR", cache / "ref/sameboy")).resolve()
    zig = os.environ.get("ZIG", cache / "base/.toolchain/zig/zig")
    out = root / "build/ref/duet.wasm"
    out.parent.mkdir(exist_ok=True, parents=True)
    parts = (
        "apu camera display gb joypad mbc memory printer random rumble save_state sgb sm83_cpu timing workboy"
    )
    disable = "DEBUGGER TIMEKEEPING REWIND CHEATS CHEAT_SEARCH"
    subprocess.run(
        [
            zig,
            "cc",
            "-target",
            "wasm32-wasi",
            "-mexec-model=reactor",
            "-O3",
            "-flto",
            "-Wl,--strip-all",
            "-Wno-missing-braces",
            "-Wno-multichar",
            "-fno-strict-aliasing",
            "-ffp-contract=off",
            "-D_GNU_SOURCE",
            '-DGB_VERSION="1.0.5"',
            '-DGB_COPYRIGHT_YEAR="2026"',
            "-DNDEBUG",
            "-DGB_INTERNAL",
            *(f"-DGB_DISABLE_{item}" for item in disable.split()),
            f"-I{sb}",
            "-Ifm1",
            "web/duet.c",
            "fm1/engine.c",
            "fm1/project.c",
            "fm1/tone.c",
            *(sb / f"Core/{item}.c" for item in parts.split()),
            "-o",
            out,
        ],
        check=True,
        cwd=root,
    )
    return out.read_bytes()


def embed(page, root, cache):
    def web(name, stop=None):
        src = (root / "web" / name).read_text()
        if stop:
            assert stop in src
            src = src.split(stop, 1)[0]
        assert "</script" not in src.lower()
        return src

    worker = "\n".join(
        [
            web("binary.js"),
            web("cartridge.js"),
            web("lsdsng.js", "async function exportLsdj()"),
            web("scope.js", "function scopeText()"),
            web("duet-worker.js"),
        ]
    )
    notices = "\n".join(
        (root / "LICENSES" / name).read_text()
        for name in ["SameBoy.txt", "Zig.txt", "wasi-libc.txt", "Apache-2.0.txt", "libLSDJ-MIT.txt"]
    )
    for key, value in [
        ("/* SONG_CSS */", web("duet.css")),
        ("/* SONG_JS */", web("duet.js")),
        ("BUILT_WORKER", worker),
        ("BUILT_DUET", b64encode(compile_worker(root, cache)).decode("ascii")),
        ("BUILT_CREDITS", notices.replace("--", "- -")),
    ]:
        assert page.count(key) == 1, key
        page = page.replace(key, value)
    return page
