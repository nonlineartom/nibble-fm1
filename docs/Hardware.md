# FM-1 hardware notes

**This is an experimental firmware package. Physical acceptance testing is still pending.** The instrument was developed with no physical FM-1 attached. The browser and build tests use local simulations. Neither HTML file can install firmware.

## Identify the package

- Target M-VAVE **FM-1** only, using the FM-1 board target in [felucca-bsp](https://github.com/hugelton/felucca-bsp/tree/e2b245b032017b5978aca1dcdffe2be7933d0f48/boards/fm1).
- [Nibble-FM1-1.0-rc1.fwsc](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble-FM1-1.0-rc1.fwsc) is the complete update package. The development ID is `FM-1_74200`. This ID identifies the application family, so compare the package hash as well. No public firmware ID registration is implied.
- The simulated flash parts are the Puya P25Q80 (856014) and UC25HQ80 (B36014). See [the actual boot results](fm1.json). Compatibility with a particular unit can only be checked on that unit.
- Check the contents from the release folder with `shasum -a 256 -c SHA256SUMS` on macOS. Do not use a raw compiler output, an HTML file, a project or a WAV as firmware.

[Boot screenshots](#acceptance-test-for-a-future-unit) · [How the package was tested](Building.md) · [Controls](Playing.md)

## What ran without a unit

The emulated panel created an empty project, entered a note with REC, stamped steps on the 16 white keys, changed tracks from the black keys and saved to A. Separate runs checked all 27 keys, pressure, velocity, quantized scene switching and track isolation. The [USB tests](usb.json) used a virtual audio and MIDI host, with the physical MIDI backend disabled. They transferred the project and sample bank, power-cycled, read both back, then compared their audio. See the [control results](performance.json) and [test methods](Building.md#native-firmware-tests).

![Recorded step grid](screens/grid.png) ![Six-channel POST](screens/post.png) ![Second scene with PU1 solo](screens/scene.png)

The [word test](word-keys.json) uses the same panel gestures in both emulators. Each run saves ZZ to word 02, reboots from the simulated flash and plays the edited sound through USB. All four live key presses and the saved word were compared with the offline instrument.

For a pitch check, open [PU1SWEEP](Playing.md#hear-a-pulse-sweep) from Files. The four S commands on one C4 are easy to identify on the [timer plots](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#pulse-sweep). In the simulator both flash variants passed the [LCD and individual USB channel checks](pulsesweep.json).

The [boot logs](fm1.json) count unmodeled reads and writes. The [emulator](https://github.com/joakimeriksson/fm1-emu/blob/v0.6.1/crates/fm1-emu/src/main.rs#L828-L846) groups by address and direction, so three entries cover two addresses. Each boot reads [the reset source](https://github.com/hugelton/felucca-bsp/blob/e2b245b032017b5978aca1dcdffe2be7933d0f48/chip/fm1_sys.h#L212) at `0x100C0` once. All the other entries read or write [the serial flash controller](https://github.com/hugelton/felucca-bsp/blob/e2b245b032017b5978aca1dcdffe2be7933d0f48/chip/fm1_flash.h#L118-L145) at `0x40200`. The standard emulator returns zero and therefore skips any real wait for the controller to become idle. Our [boot test](../tests/chip.py) checks both addresses, the direction and the number of accesses.

A successful simulated boot and a parsed update package cannot establish whether a real device will install it or reproduce its timing. The interruption tests cover [project saves](power.json) and [sample bank replacements](kit-power.json) in simulation. They do not test loss of power during a firmware update.

### Saving while the flash controller is busy

[An additional test](controller.json) runs the same package in a private, instrumented build of the emulator. It supplies nonzero flash control values, reset flags and busy responses, and checks both data reads and the processor's instruction addresses. With simulated modes 0, 1 and 5 the recorded C♯4 survives. Modes 6 and 7 are unsupported by the platform's save routine. A D4 edit stays visible after a refused save and all 1,048,576 bytes of the simulated flash stay unchanged. The delayed responses test the save routine's decisions. Real bus delays, voltage changes and the actual flash mode on any particular unit remain unverified.

![Successful save after waiting for flash](screens/controller-save.png) ![Save refused with the unsaved D4 edit visible](screens/controller-refuse.png)

## Before any hardware trial

Installing third-party firmware replaces the synth application. **Export the current presets, sequences and other data using the tools for the firmware already installed.** Verify the backups away from the unit. Have a known working manufacturer firmware file, a reliable data cable, stable power and a recovery plan for the exact model and flash revision. A switch between firmwares can reuse or erase storage. Reinstalling a previous application may leave its previous sounds unavailable.

Review the [platform's installation and storage notes](https://github.com/tidelands/fm1-base/tree/7bc43d485ee4bc3e2735f05beab88d5e897e4940) and the [board support project's recovery documentation](https://github.com/hugelton/felucca-bsp/blob/e2b245b032017b5978aca1dcdffe2be7933d0f48/tools/fm1_rescue.py). The latter is a reference for recovery planning. No installation or recovery has been attempted on a real FM-1 for this project.

The following commands are for a **future, deliberate hardware trial only**. The normal build, player and tests never call them. After [setting up](Building.md), from the Nibble directory, close other MIDI applications, connect the intended unit and substitute the actual USB port name. The first group installs optional Python MIDI support into the build cache and queries the device.

```sh
base="${NIBBLE_CACHE:-$PWD/../.cache/nibble}/base"
(cd "$base" && uv sync --frozen --group extras --group device)
"$base/.venv/bin/python" "$base/tools/fm1_install.py" --info --port "YOUR FM-1 PORT"
```

Check the model, flash part if reported and installed firmware. Stop if the device is unidentified, the port is ambiguous, backups are incomplete, or a recovery image is unavailable. If you decide to install, the pinned [fm1-base installer](https://github.com/tidelands/fm1-base/blob/7bc43d485ee4bc3e2735f05beab88d5e897e4940/tools/fm1_install.py) accepts the packaged file and shows a confirmation prompt.

```sh
"$base/.venv/bin/python" "$base/tools/fm1_install.py" \
  release/Nibble-FM1-1.0-rc1.fwsc --port "YOUR FM-1 PORT"
```

Leave confirmation and model checks enabled. Keep the unit powered and connected during update and restart. Follow the installer's explicit errors if it fails. A power-loss test of saving a project does **not** assess interruption during a firmware install.

## Acceptance test for a future unit

The screenshots below come from executing the package in [fm1-emu](https://github.com/joakimeriksson/fm1-emu/releases/tag/v0.6.1). Use them to compare the screen layout. Meter values and battery symbols will vary.

![Native package on emulated Puya flash](screens/boot.png) ![Native package after a save](screens/saved.png) ![Earlier project after data corruption in the emulator](screens/recovered.png)

1. Check that the unit boots to Phrase and reports the Nibble identity. Begin with low MASTER. Play **BIT TEST**. Listen on speaker, headphones and USB. Confirm PU2 is on the right and the other lanes sound on both sides. Watch the XRUN indicator on GLO.
2. Test each knob slowly in both directions. Check octave shifts, all 27 keys, pressure, velocity, every button, the LEDs and the display backlight. Hold SEQ for the step grid and SEL for the selection and track shortcuts. Verify two-handed combinations.
3. Record a note on a new song, save to an unused slot and restart normally. Confirm the new note survives. Save a second time and reload. Leave deliberate power interruption and data damage to the simulator.
4. Test USB MIDI and TRS input separately. Allow for the 8 ms external clock scheduling window and the interface’s buffering. Verify start, clock, stop, clock loss, notes, pressure, pitch bend and output. Check MIDI clock behavior while editing, saving and changing pages.
5. Test the default stereo USB setup first. To record six channels, stop, select GLO row 5, hold SEL and turn K1 up. Re-select the reconnected interface at 44.1 kHz. Check the mix and four isolated tracks, performance mutes in PRE and POST and return volume. USB audio and MIDI enumeration are unverified on hardware.
6. Record the sound check digitally at a fixed gain and compare it with [the offline file](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test.wav). In [Compare.html](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html), open **Add a recording**, choose Nibble DMG or Nibble CGB to match GLO row 4 K4 and load the WAV. Use the same project, timer, levels and master. Listen for noise pitch, sweep tails, stereo routing, headroom and clicks across repeated starts. For a rehearsal use the virtual unit’s [DMG](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Emulator.wav) or [CGB](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Color.wav) recording. Test an extended performance before relying on the firmware live.
7. Stop the song and open [Chip Check](Playing.md#chip-check). Record white key 8 and then 16 as two separate WAVs. Verify the quiet intervals, LED positions, left and right channels, master at zero, and all four pre-master stems. Match your recording to the corresponding reference through **Add a recording → Chip Check**. [FM1-Check.wav](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Check.wav) is the DMG test on the simulated board.
8. If you use an FM-1 screen reader, test a position request and turn each edit knob. The package includes page, selection, note and control descriptions. USB reader validation so far has used a simulated client. Confirm the physical transport and reading order.
9. With recording off, open ENV on a PU1 instrument and select its first group. Hold SEQ and play all 16 white keys, releasing each before the next. Listen for the four widths repeating in four octaves. Check that one key per group lights up and that the sound stops after each release. Repeat on PU2. Confirm REC restores the step grid. [Pulse controls](Playing.md#choose-a-pulse-width)
10. On NOI, ENV group one of patch 03, hold SEQ and play adjacent white keys. Check that the [two feedback lengths](Playing.md#choose-a-noise-pair) sound different. Verify octave buttons scroll through banks and SELECT moves one pitch at a time. Compare the first 16 strikes with [Noise pairs](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#noise-pairs) before changing the patch.
11. On WAV, ENV group one of patch 02, play a note and hold SEQ. Try several [synth banks](Playing.md#play-the-synth-banks) at that pitch. Check each light against the numbered grid. Change K3 to Manual and use the same keys for individual frames. Check that OCT−/+ moves by bank and that SEL + OCT− after releasing SEQ undoes the selection.

## Back up or transfer a Nibble project

With Nibble running, stop playback and release all keys. In a Web MIDI capable browser open **Nibble.html → Open → FM-1 transfer**. Allow System Exclusive access and choose the matching USB input and output. The client checks the Nibble identity, format versions, file names and capacities before enabling file operations. Back up a slot first. A send requires confirmation and the browser checks the destination, then reads back and compares the result. A lost connection can leave the final state unknown. Reconnect and read the slot to confirm.

A received song updates a saved file. To make it current, use SEL + SAVE, choose the slot, select LOAD and press SAVE. A received user kit immediately affects all songs using it. Writing over the slot currently loaded in the editor detaches the editable copy, so a subsequent quick save cannot silently replace the incoming file.

The [companion CLI](https://github.com/tidelands/fm1-base/blob/7bc43d485ee4bc3e2735f05beab88d5e897e4940/tools/fm1_companion.py) can also list and read the files after the optional MIDI tools are installed. Choose a fresh destination filename for a backup.

```sh
"$base/.venv/bin/python" "$base/tools/fm1_companion.py" ls --port "YOUR FM-1 PORT"
"$base/.venv/bin/python" "$base/tools/fm1_companion.py" get A.nib "my-backup.nib" --port "YOUR FM-1 PORT"
```

## Storage map

The application uses the platform's normal app area ending at 0x93000. The file areas below contain two independently committed copies. Addresses are half-open. Each project payload is 32,536 bytes. The portable NBK2 bank is 16,392 bytes. Its on-flash payload is 16,424 bytes with four eight-byte gaps. A 32-byte platform file header is separate. Nibble checks format, references and CRC-32 before opening or accepting a file.

| File | First copy | Second copy | Bytes per copy |
| --- | --- | --- | --- |
| A.nib | 97000–9F000 | 9F000–A7000 | 32768 |
| B.nib | A7000–AF000 | AF000–B7000 | 32768 |
| C.nib | B7000–BF000 | BF000–C7000 | 32768 |
| D.nib | C7000–CF000 | CF000–D7000 | 32768 |
| user.nbk | E7000–EC000 | F2000–F7000 | 20480 |

The two kit copies use the [board’s extra data area](https://github.com/hugelton/felucca-bsp/blob/e2b245b032017b5978aca1dcdffe2be7933d0f48/docs/FLASH.md). Nibble leaves offsets F00–F07 erased in each sector as described by [the platform](https://github.com/tidelands/fm1-base/blob/7bc43d485ee4bc3e2735f05beab88d5e897e4940/include/plat.h). File data crosses these gaps without losing sample bytes. A first upload writes one copy. Each replacement writes the other. Earlier NBK1 banks at D7000–DD000 are read-only migration inputs. Boot skips them if the active format is present. The [USB tests](usb.json) use both new areas and verify the remaining flash byte for byte. The [kit recovery test](kit-power.json) separately interrupts replacements.

The application declares separate panel and preference objects at DE000 and FC000 through the platform store. An unknown format or failed CRC is never trusted as a project. The last good copy is used where possible. A failed load may open BIT TEST with a warning. This layout is specific to Nibble. Do not assume the space was unused by a previous firmware.
