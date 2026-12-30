# SPDX-License-Identifier: MPL-2.0
"""Create a guest player for shared-origin previews of the public GitHub files.

Build the regular Pages site first. This variant keeps a song in memory only,
omits file import and hardware access, and fetches the published recording IDs
directly from the original public commit. It never replaces the Pages site.
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "build/pages"
OUT = ROOT / "build/guest"
RELEASE = "https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/"
CLIPS = "https://raw.githubusercontent.com/nonlineartom/nibble-fm1/cde713b29b201dba7b8d6360baa8a7b75c26c173/audio/"
STYLE = """
<style>
.guest-info {display:flex;gap:6px 16px;align-items:baseline;flex-wrap:wrap;
  font:500 14px/1.4 system-ui,sans-serif;padding:10px 0 9px;border-bottom:1px solid #87908766}
.guest-info b {border-radius:4px;font-weight:700;background:#243125;color:#d1f678;
  padding:3px 8px;font-size:12px;letter-spacing:.03em}
.guest-info a {margin-left:auto;color:inherit;text-decoration:underline;text-underline-offset:3px}
.guest-info a:hover {opacity:.8}
#local, #compare-song, #usb-files, #midi { display:none!important }
@media(max-width:680px){
  .guest-info {font-size:13px;gap:4px 10px}
  .guest-info span {order:3;flex-basis:100%}
}
</style>
"""
BLOCK_DROP = """
<script>
for (const name of ['dragover','drop']) {
  window.addEventListener(name, ev => {
    if (!ev.dataTransfer?.types.includes('Files')) return
    ev.preventDefault()
    ev.stopImmediatePropagation()
  }, true)
}
</script>
"""


def change(html, old, new):
    if html.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old[:45]!r}")
    return html.replace(old, new)


def section(html, start, end, new):
    before, after = html.split(start)
    _, rest = after.split(end, 1)
    return before + new + end + rest


def write(name, html, message, app, allow_audio):
    allowed = "blob: " + CLIPS if allow_audio else "blob:"
    html = change(html, "connect-src 'self' blob:", "connect-src " + allowed)
    html = change(html, 'content="index,follow"', 'content="noindex,nofollow"')
    html = change(html, "</head>", STYLE + "</head>")
    info = (
        '<div role="note" class="guest-info" aria-label="Guest mode"><b>Preview</b>'
        f'<span>{message}</span><a href="{RELEASE}{app}" download>Download full app ↗</a></div>'
    )
    html = change(html, "<body>", "<body>" + BLOCK_DROP)
    html = change(html, "<main>", "<main>" + info)
    html = html.replace('type="file"', 'type="file" disabled')
    for token in ["localStorage", "sessionStorage", "indexedDB", "requestMIDIAccess"]:
        if token in html:
            raise ValueError("Guest mode must not access " + token)
    (OUT / name).write_text(html)


def editor():
    html = (SOURCE / "index.html").read_text()
    html = section(
        html,
        "const STORE = 'nibble.fm1.v1'",
        "function paint(pixels)",
        """function loadFlash() {
    canSave = false
    info('Press PLAY or Space to hear the song.')
    return null
}
function keepFlash(value) {
    flash = value
    info('Saved for this session. Export a project file to keep the song.')
}
""",
    )
    html = section(
        html,
        "function openMenu() {",
        "async function confirmFile(",
        """function openMenu() {
    dialog('Open a song', `
        <p>These slots last until you reload or close this page. Use New for the built-in songs.</p>
        <button id="open-slot" class="wide primary">Open a slot <span>A–D</span></button>
        <p>Download the standalone player to import files, connect MIDI or save projects in this browser.</p>`)
    $('open-slot').onclick = () => {
        dismiss()
        chord('SAVE')
    }
}
""",
    )
    html = change(html, 'title="Open a project, save or kit"', 'title="Open a slot in this session"')
    html = section(html, "$('midi').onclick = async () => {", "const NibbleCompanion=", "")
    html = section(
        html, "function transferMenu() {", "function showUsbPorts(", "function transferMenu() {}\n"
    )
    html = change(
        html,
        "Storage unavailable. Export a copy to keep changes.",
        "Slot saved in memory. Export before reloading.",
    )
    html = change(html, "SAVE writes to a browser-local slot", "SAVE writes to a temporary slot")
    html = change(
        html,
        "Open and export .nib files directly. The four A–D slots live in this browser profile and can disappear when site data is cleared or this page moves.",
        "The four A–D slots are cleared when the preview closes or reloads. Export .nib files to keep them. Open them in the standalone player.",
    )
    write("index.html", html, "Export your song before closing or refreshing.", "Nibble.html", False)


def bench():
    html = (SOURCE / "Compare.html").read_text()
    html = change(html, "fetch('audio/' + sum", "fetch('" + CLIPS + "' + sum")
    html = change(html, "mode: 'same-origin',", "mode: 'cors', redirect: 'error',")
    html = html.replace('href="Chip-Check.gb" download', f'href="{RELEASE}Chip-Check.gb" download')
    html = change(html, 'href="./"', 'href="index.html"')
    write("Compare.html", html, "Download the app to compare your own files.", "Compare.html", True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    editor()
    bench()
    shutil.copyfile(SOURCE / "icon.svg", OUT / "icon.svg")
    print("Guest pages are in build/guest.")
