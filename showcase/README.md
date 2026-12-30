# How the public demo works

[Play Nibble](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/index.html) · [Open the listening bench](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html) · [Firmware and test setup](../docs/Building.md)

The guest links open the public GitHub files through raw.githack.com. Choose **Open the page**. Export songs before closing the preview. For persistent slots, MIDI and file imports use the [offline player](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble.html) and [full bench](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html).

The GitHub Pages site is static. The [site builder](pages.py) verifies the release files against the [published hashes](../release/SHA256SUMS). It adds navigation, an icon and a link preview. The player runs the same WebAssembly as the offline copy. Its AudioWorklet loads from an in-memory blob to keep executable data URLs out of the hosted content policy.

The first recording pair travels with the comparison page. Other examples use [on-demand loading](bench-media.js). Each file contains losslessly compressed PCM from the release. The browser checks the uncompressed bytes against their SHA-256 filename before passing them to the existing decoder. Selecting a recording or project sends no file contents to the server. For offline use, download [the standalone files](https://github.com/nonlineartom/nibble-fm1/releases/tag/v1.0-rc1).

## Preview the site

Run these commands at the repository root. They need Python 3.10 or later and the GitHub CLI. You can also copy the four files from the [offline bundle](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble-FM1-1.0-rc1.zip) into the same directory.

```sh
gh release download v1.0-rc1 --dir release --skip-existing \
  --pattern Nibble.html --pattern Compare.html \
  --pattern Chip-Check.gb --pattern Bit-Test-6ch.wav
python3 showcase/pages.py
python3 -m http.server --bind 127.0.0.1 --directory build/pages 8080
```

Open [localhost](http://127.0.0.1:8080/). A secure context such as localhost or HTTPS is required for the audio processor and sample integrity checks. The hosted copy uses HTTP requests for additional comparisons. Open the original `release/Compare.html` for a single-file version.

## Reproduce the animations

The [cover](capture.cjs) advances the actual simulator in 3,528-sample increments, exactly 80 ms at 44.1 kHz. It uses the four separate voices in Bit-Test-6ch.wav for the small traces. The [three displays](trio.js) run independent copies of the firmware engine, driven by the same button, key and dial events as the player. The [A/B strip](bench.js) draws the left channel of the two captures using the listening bench’s level matching. All three GIFs are silent.

The browser tests use Playwright and a local installation of Chrome. The captures also need FFmpeg with the palettegen and paletteuse filters. After [setting up the browser dependencies](../docs/Building.md#build), run the following from the repository root.

```sh
export NODE_PATH="${NIBBLE_CACHE:-$PWD/../.cache/nibble}/dev/node_modules"
node showcase/capture.cjs
python3 showcase/pages.py
node showcase/check.cjs
```

The capture script accepts `cover`, `panels` or `bench` to regenerate one loop. It writes frames to `build/showcase` and the GIFs and static alternatives to [docs/media](../docs/media). The [site test](check.cjs) starts a loopback server under the same project path as GitHub Pages. It exercises audio, saving, project export, solo channels, both chip models, blind mode and every example. The local run also simulates a missing and a damaged recording to check the cancel and retry controls. Run `node showcase/check.cjs https://nonlineartom.github.io/nibble-fm1/` to exercise the live site. Both tests check that a local WAV aligns correctly without sending the file over the network. The release checks in [Building](../docs/Building.md) cover the native firmware separately.

## Guest preview

The [preview builder](preview.py) makes a separate version for shared hosting. Run `python3 showcase/preview.py` after building the Pages site. The three files in `build/guest` correspond to the public [preview branch](https://github.com/nonlineartom/nibble-fm1/tree/preview).

The guest player keeps slots in memory until reload. It disables imports, Web MIDI and hardware transfers. Use **Export** to keep a project. The listening bench gets only the requested recording IDs from [the first published commit](https://github.com/nonlineartom/nibble-fm1/tree/cde713b29b201dba7b8d6360baa8a7b75c26c173/audio) through GitHub's raw file service. The browser omits credentials, rejects redirects and verifies the decompressed PCM against its expected SHA-256. The offline files support local imports and persistent slots.

## Deployment

GitHub Pages publishes the root of the dedicated `gh-pages` branch. It contains the generated files from `build/pages`, including `.nojekyll`, and the manual publishing workflow. The main branch contains source, documentation, measurements, animations and the release manifest. The downloadable RC1 archive is the original offline distribution with its own local guide.

If the default Pages build stalls, a maintainer can select **Actions → Publish the existing simulator → Run workflow** and choose **gh-pages**. The default runner for this manual job is a lightweight Linux container. The menu also offers a Linux ARM virtual machine. It checks and publishes the same static files from the selected commit. It can only deploy from `gh-pages`. Keep `.github/workflows/publish-pages.yml` identical on both branches so that it appears in the main branch’s Actions menu and can run from the site branch.

When publishing a different version, use a new output directory, check the project and release URLs and verify the new firmware identity in the tests. The branch contains no browser storage, project uploads, credentials or copy of LSDj.
