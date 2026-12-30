# Build and reproduce

The [player](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble.html) and [listening bench](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html) work straight from disk. Development tools are needed only to change or verify the project. Run the following from the Nibble directory. The normal workflow never talks to physical MIDI ports. It does not flash a unit.

The repository contains the source and [release checksums](../release/SHA256SUMS). Use the [RC1 ZIP](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble-FM1-1.0-rc1.zip) for ready-to-run offline files. See the [Pages and README notes](../showcase/README.md) to recreate the web publication.

## Build

The tested platform is macOS on Apple silicon. The setup script also pins Linux x86-64 downloads. Linux has not been exercised in this build. Install Git, a C compiler with address and undefined behavior sanitizers, make, Python 3, [uv](https://docs.astral.sh/uv/), curl, tar with xz support, unzip, Node.js and npm. Browser tests use a local desktop Google Chrome. FFmpeg is used to decode the published DMG-01 measurements. On macOS the command line developer tools provide the native compiler. The FM-1 compiler is the open pi32v2 toolchain.

```sh
tools/setup --browser
tools/test --quick
```

Setup downloads the fixed platform and board revisions, their build dependencies, LLVM for pi32v2 and the FM-1 emulator. It verifies the pinned tool archives. The optional browser flag installs Playwright in the dependency cache. The source package stays independent of a parent project's Node modules. The default cache is `../.cache/nibble`. To change it, export **an absolute** `NIBBLE_CACHE` path before setup and keep using it for all commands. Choose an empty location for a clean bootstrap.

| Command | Result |
| --- | --- |
| `tools/build` | Native FM-1 application, OTA loader and `fm1/build/nibble.fwsc` |
| `tools/build --host` | Scriptable host binary in `fm1/build/host/nibble_host` |
| `tools/build --web && tools/assemble` | WebAssembly panel and one-file player in `release/Nibble.html` |
| `python3 tools/tables.py` | Regenerate the checked-in pitch, band-limiting, partial and synthesized percussion data |
| `python3 tools/voice.py` | Regenerate the four-bit voice with the Python standard library. The generator has no input files. |
| `tools/test --headless` | Sanitized engine and panel tests, host scripts, USB stem checks, WebAssembly and package checks without opening Chrome |
| `tools/test --quick` | Adds headless Chrome tests, AudioWorklet and simulated USB project exchange |
| `tools/test` | Adds native firmware playback, USB file and audio checks, keyboard performance, extreme pitches and exhaustive interrupted-save tests |
| `tools/check-chip --inspect` | Re-check existing CPU captures against the exact .fwsc hash and the offline mix |
| `tools/check-flash` | Exercise the serial flash controller in a temporary emulator build. Requires Cargo and rustc. |
| `tools/check-gates` | Compare digital transitions in the C engine to stored DMG-B gate observations, offline |
| `tools/chip-rom` | Assemble the independent Game Boy test ROM with the RGBDS tools from `tools/setup --reference`. No copy of LSDj is needed. |
| `tools/check-song` | Compare a local copy of LSDj with Nibble in the listening page, then verify both outputs independently |
| `tools/package` | Assemble the verified files and source ZIP after all suites below |

Run `tools/test` for the full suite. It writes logs to `build/logs`, LCD captures to `build/screens`, and browser renders to `build/browser`. Use `EVENTS=100000 tools/test` to increase mixed input coverage. A supported installed Playwright channel can be chosen with `PW_CHANNEL`. These tests have no external browser dependencies after setup. They use a temporary browser profile with audio muted. `tests/transfer.cjs` substitutes a virtual port before the page loads.

The project uses a private development identity. The platform may warn about missing public hub metadata and unused variables in the host. The development build does not create a public listing or upload files. The compiler's stack and memory checks stay enabled. [The build pass](../tools/pass_ir.py) requests branches in the button handler so the platform disassembler can follow each execution path. It also inserts one call to the board’s existing audio half-buffer acknowledgement at full startup. The codec is already clocking silence during initialization. This clears a pending request before interrupts are enabled so the first render starts at a fresh buffer boundary. The pass checks the exact pinned startup sequence and stops on an unfamiliar revision. The checkout in the dependency cache stays unchanged.

## Native firmware tests

The [package parser](../tests/firmware.py) checks the image and loader through the pinned installer's file parser. It never constructs a MIDI connection. It checks models, flash parts, size, SRAM and both stack bounds, then writes [build.json](build.json).

The [FM-1 board support notes](https://github.com/hugelton/felucca-bsp/blob/e2b245b032017b5978aca1dcdffe2be7933d0f48/docs/CPU.md) describe occasional register corruption when a 64-bit product overlaps a load. This matters in the high-frequency WAV oscillator. The default native build requires a clean proximity check. The package parser also reads the generated pi32v2 instructions for `wave_advance`. The helper must consume both register operands, shift the product by 21 bits and return without a memory access. See [the disassembly excerpt](build.json). This inspection cannot detect every physical CPU fault.

[tests/chip.py](../tests/chip.py) boots the exact package with [fm1-emu 0.6.1](https://github.com/joakimeriksson/fm1-emu/releases/tag/v0.6.1) and a scripted panel on each flash model. It records the speaker stream, rebuilds the LCD from the snapshots and reads the firmware's documented debug counters. On UC25HQ80, separate boots play all of BIT TEST with DMG and CGB timers at the same MASTER setting. Each recording is compared to its corresponding WebAssembly export after one integer delay chosen from the first 35,000 left-channel samples. There is no time stretching. A reboot, a late buffer, a bad frame, clipping or correlation below 0.98 fails this test. Unknown peripheral accesses are reported separately. See [fm1.json](fm1.json).

Run `tools/check-flash` after building a changed .fwsc and before packaging it. With Cargo and rustc on PATH, [the script](../tests/flash_bus.py) compiles four local crates from a pinned [fm1-emu source archive](https://github.com/joakimeriksson/fm1-emu/tree/c782d1ea02d02b65b957e5b54378220f407d2886). It clones that revision into the cache if needed. Set FM1_EMU_SOURCE to use an existing Git checkout. Cargo runs offline. The checkout, normal emulator and firmware stay unchanged. The [register probe](../tests/flash_probe.rs) first checks its own guards against invalid accesses. Ten boots test busy waits, exact restoration, unsupported modes, the saved data and the LCD response. The [report](controller.json) includes the package hash. The ordinary test suite uses the published emulator binaries.

[tests/usb.py](../tests/usb.py) runs a virtual USB host against the compiled image with physical MIDI disabled. It uploads the browser project and a user kit over SysEx, reboots, reads back both objects, and uses the panel to select six-channel recording. It compares every mono track sample against the corresponding browser export. Separate boots select USER by MIDI program change and play the first and last hits of a full 15-sound .kit imported through the browser. All 6,144 and 120,320 output samples must match [the direct engine render](../tests/usb_render.c). A separate pair of tests sends opposing transport messages to USB and TRS. To measure two rows on the selected clock, the test first measures the intrinsic difference in WAV and PU2 attack times with twelve ideal ticks. That removes the silence at the beginning of the narrow pulse. [USB results](usb.json)

The [two-pass USB test](../tests/usb_render.c) sends a 32,536-byte exercise to a temporary copy of the emulated flash. It starts the transport twice with the PLAY button. A different take must result each time, with every sample on every stem matching its corresponding C render. It runs in both timer modes on both flash models.

[tests/performance.py](../tests/performance.py) drives the board’s own simulated keys and buttons. It checks all 27 pitches against measured tracker targets, strike levels, pressure, amplifier settings and recall, step editing, a saved project, live scene cues, mute and solo. Each run has private emulated flash. The wave test draws a triangle with the 16 white keys, saves it, holds A4, changes the triangle to a ramp and saves again. The test reads both 32-sample shapes and both CRCs from flash. It checks the pitch of both notes against 65,536 ÷ 149 Hz, verifies silence before the note and measures the second harmonic against the fundamental. The live test uses POST to verify mutes in the individual audio streams. [Performance results](performance.json)

[tests/native_compare.py](../tests/native_compare.py) checks the listening page’s four stem recordings against simulated six-channel USB on both flash models for each of the two timers. For each model it uses the single offset found by the CPU test and compares the speaker recording to the genuine tracker and the host engine. It reports raw sample correlation, spectral similarity, row energy and the remaining error after a single common gain adjustment. [CPU audio results](native.json)

[tests/stress.py](../tests/stress.py) loads 25 combinations of pulse and wave timers on each flash model while running all four channels, including the fastest noise clock and an alternating full-range wave. It prepares private emulated flash with an ordinary panel save, substitutes the test payload from [rates.c](../tests/rates.c) and updates both CRCs. The test reads CPU use and late-buffer counts from the rendered GLO page. These snapshots check simulated timing at the test points. They cannot predict every real-time load on an actual unit. See [stress.json](stress.json).

![Project page during an extreme pitch test](screens/stress.png)

[tests/power.py](../tests/power.py) uses the same release's `fm1-live --shot` CPU emulator with MIDI off and private temporary flash files. It writes successive notes into slot A across fresh processes, then interrupts a third overwrite on each erase and page program. A new process boots that flash and the first two displayed rows are compared against known saved versions. The test verifies the old copy, unrelated sectors, recovery after a payload bit flip and a subsequent successful save. This tests simulated file recovery. It says nothing about losing power while updating firmware. See [power.json](power.json).

The host harness also checks the complete save and transfer services, including CRC faults, disconnects and rejected writes. [tests/stems.py](../tests/stems.py) compares the simulated USB capture's four independent tracks with the browser's six-channel WAV and verifies the first pair against the stereo file. See [stems.json](stems.json).

[Word entry](../tests/words.txt) exercises the screen reader, first and last sound codes, held notes, key releases and clearing a step. [Word file exchange](../tests/words.cjs) tests all 224 sound and duration pairs against the cartridge addresses. [Live gestures](../tests/word_keys.cjs) supply a sensor script to the [FM-1 word test](../tests/word_keys.py). Both simulated boards save a sound and play it again after a cold boot. Results include sample spans, energy in 14 frequency bands and USB packet counts. See [word-keys.json](word-keys.json).

The [panel tests](../tests/panel_test.c) check all 16,384 combinations of start, finish and final level when drawing a wave. [The browser test](../tests/draw.cjs) verifies the sample data in exported projects after entering levels, undo, redo, copy, paste and a descending selection across the two halves. It runs with AudioWorklet and the fallback audio path.

The [pulse-width test](../tests/width.cjs) plays 32 combinations of pitch and duty on PU1 and PU2. It records the key sequence and player output for independent replay by the [board test](../tests/performance.py). The [browser test](../tests/width_view.cjs) checks the held-key layout, history, recording and edits during playback. [Panel script](../tests/width.txt)

[Noise pairs](../tests/noise_keys.cjs) exercises all 120 long and short settings through the white keys, checking the displayed pitch and running register. The [native key tests](../tests/performance.py) send the same 16 HISS key gestures to each simulated flash configuration. Each comparison uses the original captured USB samples. [Noise pairs on the keys](Authenticity.md#noise-pairs-on-the-keys) explains the alignment.

[Synth keys](../tests/wave_keys.cjs) plays all 256 Manual frames and all 16 banks in each animated mode. The [sample-zero probe](../tests/wave_probe.c) measures renderer delay and RAM changes directly in the C engine. The player and both board profiles replay the same contacts. The [reference test](../tests/reference/wave_keys_test.py) enters LSDj’s synth editor to regenerate every bank. It then plays each one, records the 16 writes per transfer and checks 16 further C9 strikes for high-frequency errors. [Measurement code](../tests/reference/wave_contact.py) uses independent onsets throughout.

[Pulse Sweep](../tests/pulsesweep.cjs) opens PU1SWEEP through Files, converts the patch to a single song and a fresh cartridge save and plays both timing profiles in the browser engine. [The CPU test](../tests/pulsesweep.py) checks the held S08 on the LCD, then compares four USB stems from the same panel actions on each flash variant.

[Key Waves](../tests/keywaves.cjs) generates an FM-1 key and encoder script, an equivalent host script, a native song, a compressed tracker song and a battery save. The host and [both virtual boards](../tests/keywaves.py) repeat the edits. The CPU check compares the display, flash readback, stereo mix and all four stems. [The template test](../tests/frames.txt) opens the built-in exercise, jumps from F01 to the ramp editor and checks the wrap and coarse controls. Run `tools/test` to repeat the whole path.

The panel tests also exercise [the reader](../fm1/reader.h) through the virtual MIDI transport, [the host panel](../tests/reader.txt) and both [browser audio runtimes](../tests/reader.cjs). The editor test checks that the resulting text is printable and fits the announcement buffer after mixed control inputs.

[Chip Check](../fm1/check.h) runs an independent project through the normal sequencer and mixer. The main loop prepares its project on entering the page. The audio callback chooses the next note at a sample boundary. [The calibration tests](../tests/calibration.py) run from the host and from the native image. They verify that each gate uses the expected track, that all gaps are silent and that the virtual USB taps are bit-identical between host and board at every frame. [The browser test](../tests/chipfile.cjs) imports the output and separately checks known artificial changes in speed and level.

## Repeat the Game Boy comparisons

```sh
tools/setup --browser --reference
tools/test --quick
export LSDJ_ROM="/absolute/path/to/your/lsdj9_4_2.gb"
tools/reference
tools/check-song
```

Use your own unmodified copy of [LSDj 9.4.2](https://www.littlesounddj.com/lsd/latest/rom_images/stable/) in accordance with its [license](https://www.littlesounddj.com/lsd/latest/rom_images/LICENSE.txt). Nothing in setup or the tests downloads LSDj. The runner checks its SHA-256 against the measured revision. `--reference` builds the pinned [SameBoy](https://github.com/LIJI32/SameBoy/tree/ea667ad79aa28409f034b1fd6da7304e1844750d) library and its open replacement boot programs with RGBDS 1.0.5. It requires a working GNU make installation and the usual native build headers.

- To split the independent tests into five processes per model, run `NIBBLE_PARALLEL=1 tools/reference`. This uses up to ten CPU cores. Each process writes its own log in `build/ref`. The models finish before the shared file exchange tests start.
- The [speech test](../tests/reference/speech_test.py) checks instrument 40 on screen, times the wave transfers and tests the end marker, skipped first tick, tick counter and the longest duration. Its screen update cases look for differences when a finite sound ends exactly on a transfer boundary. See [Words and speech](Authenticity.md#words-and-speech).
- `tools/reference dmg` and `tools/reference cgb` run one model. Use the full command to refresh the listening bench.
- `tools/reference physical` checks seven published DMG-01 calibration recordings and four [single-cycle waveform plots](Authenticity.md#low-pulse-and-the-output-stage) without requiring the tracker. It verifies the SHA-256 of every input. This also uses the reference build tools. It fetches test tones and plot images into the cache on first use.
- [tests/reference/arp_test.py](../tests/reference/arp_test.py) checks each active arpeggio pitch, the scheduled times of the writes between attacks and the solo waveform. It covers four pulse widths and three tempos. Run it with `--model dmg --out build/arp.json` after the reference libraries are built, or use `tools/reference` for both chip models.
- [tests/reference/chance_test.py](../tests/reference/chance_test.py) compares B decisions, two-hit kit probabilities, conditional table jumps and Z offsets. A second group checks pitch, level, master volume, routing and duty after repeated commands, ties and jumps. The seed and input digest identify the exact patterns.
- [tests/reference/notes.py](../tests/reference/notes.py) records the per-row register values, the final LSDj trigger for each note and the logical trigger time in the Nibble sequencer. [tests/rows.cjs](../tests/rows.cjs) checks both model selectors, solos, 16-row loops, the recording importer and all 208 CSV entries against [DMG](mix-dmg.json) and [Color](mix-cgb.json).
- `tools/reference` runs the tracker, save-format comparisons, oscillator and timing tests on both models, plus the physical recording analysis and generation of Compare.html. Re-run `tools/test` to verify the refreshed page and package. Then use `tools/package` to assemble the archive.
- [The song comparison test](../tests/duet.cjs) checks the local file picker, file rejection, cancellation, stereo listening, blind playback, CSV and offline operation. [The second pass](../tests/reference/browser_test.py) verifies every CSV entry, compares browser audio to a full open-source boot, checks the native C output sample by sample and independently recomputes the displayed FFT and level statistics with NumPy. The embedded worker is built by [duet.py](../tests/reference/duet.py) from the same SameBoy checkout and the Zig compiler supplied by the base. Set `ZIG` to override the compiler path.
- The comparison page includes audio from the exact engine being tested. After changing the synth, refresh the bench before expecting the recording alignment and stem equality checks to pass. A listener-only rebuild after `tests/reference/compile` can use `"$NIBBLE_CACHE/base/.venv/bin/python" tests/reference/listen.py` when the absolute cache path is set and the matching project exports exist.
- [The label checks](../tests/reference/labels_test.py) read the tracker display while it runs. They identify letters and digits using the same session's row numbers and a few calibration notes. No Game Boy fonts or display images are packaged.
- [The WAV test](../tests/reference/refresh_test.py) counts 16-byte transfers and compares audio for 970 moving signals on each chip model. It uses the Project screen to set five tempos. [The associated DAC tests](../tests/reference/wave_output.py) play four held shapes at 97 pitches. For a control, they substitute only the observed frame numbers and trigger times during moving playback. The firmware, player and ordinary comparisons receive no such information.
- [The W test](../tests/reference/width_test.py) reads the duty bits in NR11 and NR21 and counts triggers in NR14 and NR24. Use `tools/reference` to repeat all four patch settings and all 256 W arguments on both pulse channels.
- [The simultaneous start test](../tests/reference/spacing_test.py) logs each early trigger on the tracker bus and in a host build with `NB_TRACE_TIMING`. The C probe gets only the input cells. It reports both the scheduled machine cycles and the sample when the oscillator switches. The [comparison guide](Authenticity.md#timing-the-first-chord) separates calibration runs and independent tests.
- [The PU1 attack test](../tests/reference/sweep_test.py) checks the first 24 samples from the initial trigger. [The S command test](../tests/reference/sweep_change_test.py) covers all 128 × 256 starting register and command combinations plus 16 changes on a held note. [Tempo and length](../tests/reference/tempo_gate_test.py) makes one cold boot at each tempo, then independently sets every tempo via the Project page. [Pulse Sweep](../tests/reference/pulsesweep_test.py) scores audio from the exported example and 108 variants. See [the results](Authenticity.md#pulse-sweep).
- [The low-octave test](../tests/reference/bass_test.py) covers a second bank, C1–B1 and 24 other tempos. It compares the frame sequence, arrival times and unshifted sound with the cartridge at 288 settings on each model.
- [Key Waves](../tests/reference/keywaves_test.py) boots the generated save, reads wave RAM, checks the pitch and compares 82,000 audio frames. The [manual wave test](../tests/reference/manual_test.py) checks frame, timing and audio for phrases and tables. Both run in `tools/reference` for DMG and Color. Run `tools/test` again after refreshing the listening bench to embed the simulated FM-1 USB excerpt.
- [The restart tests](../tests/reference/resync_test.py) compare timing and audio independently at seven tempos. The [timing pass](../tests/reference/resync_timing.py) measures the offset of NR14, NR24, NR34 and NR44 writes from the interrupt grid. Run `tests/reference/resync_timing.py` with the reference Python interpreter and `--header` to regenerate `fm1/resync_times.h` from the two checked reports. Rebuild and rerun the full comparison if calibration changes. The packager checks that the header matches both sets of measurements.
- [Repeated noise strikes](../tests/reference/repeated_noise.py) check the handoff between notes with and without a length gate. A separate four-track pass measures waveform, spectrum, level and scheduling against two independent seeds. The [key comparison](../tests/reference/noise_keys_test.py) plays each initial HISS key on LSDj using the patch envelope and length.
- The [noise divider test](../tests/reference/divider_test.py) runs the production oscillator with measured register timing. A separate run measures its audio with the firmware clock. The [calibration](../tests/reference/noise_timing.py) records interrupt delays only. The reference command writes its reports without changing the firmware. To deliberately refresh the table after inspecting those reports, run `"${NIBBLE_CACHE:-$PWD/../.cache/nibble}/base/.venv/bin/python" tests/reference/noise_timing.py --write` and rebuild. The packager verifies the compiled delay data against both reports.
- [The multi-track test](../tests/reference/busy_test.py) uses unmodified playback with generated working-memory data. It checks 800 deterministic 16-row phrases and 840 fine-tuned signals. Run `tests/reference/compile` first to enable the test-only trigger logger. The two streams are aligned once at the first trigger, without shifting individual notes.
- [The DAC tests](../tests/reference/onset_test.py) start each cold run with a fresh emulator. They compare 16 cold starts and 568 entrances into an already playing mix, including raw waveform and timing error.
- [The save tests](../tests/saves.cjs) generate fresh single-song and five-song SRAM files entirely from Nibble data. [The cold boot test](../tests/reference/save_boot_test.py) starts the tracker from these images and loads each song using the file menu.
- Temporary reference saves, the ROM, cached recordings and the dependency cache stay outside the distribution. The exporter constructs three fresh saves from the included projects, Bit Test, Key Waves and Pulse Sweep.

### Standalone sound-register test

```sh
tools/setup --reference
tools/chip-rom
```

The output is `build/chipcheck/check.gb`. Set `RGBDS_DIR` to a directory containing rgbasm, rgblink and rgbfix to use existing tools. The build converts the original Nibble font to Game Boy tiles, assembles the test and fixes the standard header. [The test harness](../tests/reference/chipcheck.py) checks the header, controls, register writes and signal levels. During a full `tools/reference` run it also supplies the held tones for Compare.html. Run `NODE_PATH=../.cache/nibble/dev/node_modules node tests/chipfile.cjs --raw` to import both complete emulator WAVs after that run.

### Digital oscillator check

Run `tools/check-gates` to compile the [test driver](../tests/gates/dac.c). It uses the normal C files with a test-only hook in `deposit` to observe values and sub-sample phases before band limiting. The call disappears without `NB_TRACE_DAC`. Both the normal test suite and the listening page builder use the [stored gate observations](../tests/gates/dmg.json). No Game Boy emulator, boot ROM or cartridge file is required for this check.

To recreate the independent simulation, install Icarus Verilog and make. We used Icarus 13.0 on arm64 macOS. Run `tools/check-gates --simulate`. By default this downloads a pinned [dmg-sim archive](https://github.com/msinger/dmg-sim/tree/786f8c8aaac7ae507eac2a59f2a7d3d5e91dfe66) into memory and verifies its SHA-256. For offline use set `DMG_SIM_TGZ` to the same [source tarball](https://codeload.github.com/msinger/dmg-sim/tar.gz/786f8c8aaac7ae507eac2a59f2a7d3d5e91dfe66). Each run builds in a private temporary directory. If using an unpacked Icarus toolchain, put its bin directory on PATH and set `IVERILOG_LIB` to its absolute lib/ivl directory.

The [circuit harness](../tests/gates/circuit.py) uses default propagation delays, full wave RAM and simplified sprite RAM. The screen remains off. Icarus 13 has no String.tolower method, so the harness omits one lowercase conversion in the unused event file reader. It leaves the chip netlist alone. An independent SystemVerilog monitor reads four digital levels on the positive edge of the input clock. The original 256-byte diagnostic stimuli run from reset with no game loaded. The test verifies all stored transition times and levels, then reruns Nibble. Only the explicit `--refresh` option replaces the reference after a passing comparison.

The [pulse reload test](../tests/gates/reload.py) generates 14 short diagnostics with the second and third triggers around the end of a pulse period. It compares every timer rollover and the four-bit latch, including cycles with no level change. [The stored measurements](../tests/gates/dmg-reload.json) let the default check run without a Verilog installation. Use `--simulate` to regenerate them in memory and require identical results.

The trace format uses a Base64 sequence of three-byte records. Two bytes give the little-endian clock delta and the last gives the code, 0–15. The first delta is zero. The repeated closing edge checks the period. The [browser test](../tests/pins.cjs) verifies every CSV row, largest difference and magnified edge against the results. The [release report](gates.json) includes the digital timings and hashes of the measured USB stems.

### Additional sample-bank checks

[Kit power tests](../tests/kit_power.py) fill both banks, corrupt a byte, repair the newest bank and interrupt an upload at every flash operation. The checks cover the file service’s length and CRC at cold boot, unchanged unrelated sectors and the gaps for loader records. [Results](kit-power.json)

[The file-format test](../tests/kits.cjs) verifies the SHA-256 digest of an independently encoded full bank. To regenerate the comparison with JDK 17 and the official [LSDj Patcher packer](https://github.com/jkotlinski/lsdpatch/blob/f6a2d01b0a1af1edfa897b36f0bdd6dcb57ecf81/src/main/java/kitEditor/sbc.java), run `python3 tests/reference/patcher.py` after `tools/build --web`. Set JAVA_HOME if needed. It fetches six checksum-pinned Java sources into a temporary folder. [The fixture](../tests/reference/BankCheck.java) supplies a deterministic set of sample codes directly to the encoder. It exercises DMG polarity and frame rotation. It does not resample files, open the editor or touch a ROM.

## Packaging

Run `tools/test`, `tools/check-flash`, `tools/reference` and `tools/check-song` before `tools/package`. The cartridge and controller checks have their own dependencies as described above. The packager checks the image hashes, compares the CPU audio and embeds both unscaled, aligned speaker streams in Compare.html as **FM-1 sim**. It updates the numerical tables in the listening report with [results.py](../tools/results.py), verifies local links and collects files using a fixed allowlist. It writes the ZIP beside the firmware. Run `(cd release && shasum -a 256 -c SHA256SUMS)` to verify each of the standalone exports. For another build, use a separate unpacked folder and the same absolute dependency cache. The ZIP contains the Nibble sources, scripts, reports and redistributable artifacts. The toolchains, cached dependencies and proprietary reference inputs stay outside it.

## Source map

| Location | Responsibilities |
| --- | --- |
| [fm1/nibble.h](../fm1/nibble.h), [project.c](../fm1/project.c) | Byte-oriented project records, CRC, allocation, clone, cleanup, synth frame generation, starter projects |
| [engine.c](../fm1/engine.c) | Song traversal, live queue, tempo grid, tables, effects, mixing, monophonic stems |
| [writes.h](../fm1/writes.h), [pulse.h](../fm1/pulse.h) | Spacing between simultaneous triggers, timer reloads and duty counter state on a new note |
| [manual.h](../fm1/manual.h) | F commands on manual wave instruments and timing of successive frame transfers |
| [resync.h](../fm1/resync.h) | R8x write scheduling and preview of the next instrument boundary |
| [tone.c](../fm1/tone.c) | Timer quantization, envelope, sweep, sample and speech voices, band-limited DAC transitions |
| [app.c](../fm1/app.c), [panel.h](../fm1/panel.h), [editor.h](../fm1/editor.h) | FM-1 input and interrupt adapter, gestures, real-time recording, edit operations |
| [screen.h](../fm1/screen.h), [pixels.h](../fm1/pixels.h) | Native LCD pages, cursor, context help and meters |
| [check.h](../fm1/check.h), [gameboy](../gameboy) | Seven calibration settings on FM-1 and matching Game Boy test program |
| [reader.h](../fm1/reader.h) | Text equivalents of the selected page, row and control over the platform reader protocol |
| [store.h](../fm1/store.h), [probe.h](../fm1/probe.h) | Flash recovery, history, file transport and host-only test hooks |
| [web](../web) | Panel, audio worklet, file conversion, sample bank, MIDI transfer and comparison player |
| [tests/reference](../tests/reference) | Black-box calibration against actual LSDj playback and published Game Boy measurements |

[Listening and methodology](Authenticity.md) · [FM-1 trial checklist](Hardware.md) · [Licenses](../NOTICE.md)
