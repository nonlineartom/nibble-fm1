#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Generate a static Pages tree from the verified release downloads, without changing them."""

from base64 import b64decode
from hashlib import sha256
from html import escape
import gzip
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INPUT = ROOT / "release"
SITE = ROOT / "build/pages"
FIRMWARE = "Nibble-FM1-1.0-rc1.fwsc"
REPO = "https://github.com/nonlineartom/nibble-fm1"
URL = "https://nonlineartom.github.io/nibble-fm1/"
STYLE = (HERE / "hosted.css").read_text()
LOGO = """<svg viewBox="0 0 36 36" xmlns="http://www.w3.org/2000/svg"><rect width="36" height="36"
 rx="9" fill="#202620"/><path d="M6 24h5V12h6v12h6V12h7" stroke="#d4f877" stroke-width="3.3"
 fill="none"/></svg>"""
links = """<nav id="host-links" aria-label="Project links">
    <a href="Compare.html" class="compare-link" target="_blank" rel="noopener">Listen A/B ↗</a>
    <a class="github" href="REPO" target="_blank" rel="noopener">GitHub ↗</a>
</nav>""".replace("REPO", REPO)


def change(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old[:65]!r}")
    return source.replace(old, new, 1)


def read(name):
    sums = dict((line[66:], line[:64]) for line in (INPUT / "SHA256SUMS").read_text().splitlines())
    data = (INPUT / name).read_bytes()
    if sha256(data).hexdigest() != sums[name]:
        raise ValueError(f"Release checksum mismatch in {name}")
    return data


def page(name, source, title, description):
    base = URL + ("" if name == "index.html" else name)
    meta = f"""
<meta name="description" content="{escape(description)}">
<meta name="referrer" content="no-referrer">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{base}">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="license" href="{REPO}/blob/main/NOTICE.md">
<meta property="og:type" content="website">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{base}">
<meta property="og:image" content="{URL}cover.png">
<meta property="og:image:width" content="1280">
<meta property="og:image:height" content="640">
<meta property="og:image:alt" content="Nibble playing a four-channel phrase on the virtual FM-1 keyboard.">
<meta name="twitter:card" content="summary_large_image">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; font-src data:; style-src 'unsafe-inline'; script-src 'self' blob: 'unsafe-inline' 'wasm-unsafe-eval'; connect-src 'self' blob:; worker-src blob:; img-src 'self' data:; media-src blob:; base-uri 'none'; form-action 'none'">
<style>
{STYLE}
</style>
"""
    source = change(source, "</head>", meta + "</head>")
    (SITE / name).write_text(source)


def editor():
    source = read("Nibble.html").decode()
    source = change(
        source,
        '<a class="compare-link" href="Compare.html" target="_blank" rel="noopener">Listen A/B ↗</a>',
        links,
    )
    # The portable worklet uses a data URL. Use an in-memory blob on Pages so
    # the site policy can disallow data URLs for executable JavaScript.
    source = change(
        source,
        "const uri = 'data:text/javascript;base64,' + asBase64(new TextEncoder().encode(js))",
        "const uri = URL.createObjectURL(new Blob([js], { type: 'text/javascript' }))",
    )
    source = change(
        source,
        "console.warn('Using audio fallback', err)\n        }",
        "console.warn('Using audio fallback', err)\n        } finally { URL.revokeObjectURL(uri) }",
    )
    page(
        "index.html",
        source,
        "Nibble · Play the FM-1 tracker",
        "Play a four-channel Game Boy tracker on a virtual M-VAVE FM-1. Write a loop, draw your waves and export stems right in the browser.",
    )
    # A direct alias also keeps links from offline files and existing bookmarks working.
    shutil.copyfile(SITE / "index.html", SITE / "Nibble.html")


def packer():
    path = SITE / "audio"
    path.mkdir(exist_ok=True)
    names = set()

    def pack(node):
        if isinstance(node, dict):
            return {key: pack(value) for key, value in node.items()}
        if isinstance(node, list):
            return [pack(v) for v in node]
        if isinstance(node, str) and len(node) > 10000:
            samples = b64decode(node, validate=True)
            digest = sha256(samples).hexdigest()
            target = path / (digest + ".bin")
            if digest not in names:
                blob = gzip.compress(samples, compresslevel=6, mtime=0)
                if gzip.decompress(blob) != samples:
                    raise ValueError("Invalid compressed PCM")
                if not target.is_file() or target.read_bytes() != blob:
                    target.write_bytes(blob)
                names.add(digest)
            return "@" + digest
        return node

    return pack, names


def json_data(obj):
    return json.dumps(obj, separators=(",", ":")).replace("</", "<\\/")


def listening():
    pack, names = packer()
    html = read("Compare.html").decode()
    start = html.index("const takes=") + len("const takes=")
    end = html.index(",hardware=", start)
    clips = json.loads(html[start:end])
    if len(clips) != 22 or clips[0]["name"] != "Bit Test":
        raise ValueError("Review the listening page before publishing this version.")
    main = clips[0].pop("data")
    clips = pack(clips)
    clips[0]["data"] = main
    html = html[:start] + json_data(clips) + html[end:]
    start = html.index("const boardExample = ") + len("const boardExample = ")
    end = html.index(" /* BOARD_EXAMPLE */", start)
    board = json.loads(html[start:end])
    html = html[:start] + json_data(pack(board)) + html[end:]
    # Reuse the exact offline controls, sample decoder and measurements. Only
    # storage and waiting for missing clips differ on the public site.
    html = change(
        html,
        '<script type="application/octet-stream" id="bench-wasm">',
        (HERE / "bench-dialog.html").read_text() + '<script type="application/octet-stream" id="bench-wasm">',
    )
    html = change(html, "const takes=", (HERE / "bench-media.js").read_text() + "\nconst takes=")
    html = change(
        html,
        "const data = Uint8Array.from(atob(str), c => c.charCodeAt(0))",
        "const data = mediaClips.get(str) || Uint8Array.from(atob(str), c => c.charCodeAt(0))",
    )
    html = change(
        html,
        "function load(i, solo = 0, at = 0, variant) {",
        "function load(i, solo = 0, at = 0, variant) {\n    if (mediaClips.before(i, solo, at, variant)) return",
    )
    html = change(
        html, "if (playColor === color) return", "if (playColor === color || mediaClips.chip(color)) return"
    )
    html = change(
        html,
        "const input = await readCapture(file)",
        "const input = await readCapture(file)\n        if (token !== pendingFile) return\n        await mediaClips.references($('rec-kind').value === 'chip')",
    )
    html = change(
        html,
        "window.addEventListener('hashchange', openExercise)",
        "if(location.hash) load(0)\nwindow.addEventListener('hashchange', openExercise)",
    )
    html = change(html, 'href="Nibble.html"', 'href="./"')
    page(
        "Compare.html",
        html,
        "Nibble · Compare LSDj and FM-1",
        "Switch between Little Sound Dj 9.4.2 in emulation and Nibble on one playhead. Try 22 synchronized comparisons or a blind test.",
    )
    count = len(names)
    print(f"{count} unique recordings, fetched on demand")
    leftovers = [p.name for p in (SITE / "audio").glob("*.bin") if p.stem not in names]
    if leftovers:
        raise ValueError("Stale files in build/pages/audio. Start from an empty output directory.")


def main():
    SITE.mkdir(parents=True, exist_ok=True)
    editor()
    listening()
    (SITE / ".nojekyll").write_text("")
    (SITE / "icon.svg").write_text(LOGO)
    (SITE / "Chip-Check.gb").write_bytes(read("Chip-Check.gb"))
    # Browser emulators need a versioned, CORS-readable copy of the release.
    (SITE / FIRMWARE).write_bytes(read(FIRMWARE))
    shutil.copyfile(ROOT / "docs/media/nibble.png", SITE / "cover.png")
    # Publish only the static site, never private ROMs or untracked output.
    files = [f for f in SITE.rglob("*") if f.is_file() and ".git" not in f.parts]
    for f in files:
        if (
            f.is_symlink()
            or (
                f.parent == SITE
                and f.name
                not in {
                    "index.html",
                    "Nibble.html",
                    "Compare.html",
                    ".nojekyll",
                    "icon.svg",
                    "cover.png",
                    "Chip-Check.gb",
                    FIRMWARE,
                }
            )
            or (f.parent != SITE and (f.parent != SITE / "audio" or f.suffix != ".bin"))
        ):
            raise ValueError(f"Unexpected file in the publication directory: {f.name}")
    print(f"{len(files)} files   {sum(f.stat().st_size for f in files):,} bytes")
    print(
        "Simulator and listening page",
        (SITE / "index.html").stat().st_size,
        (SITE / "Compare.html").stat().st_size,
    )


if __name__ == "__main__":
    main()
