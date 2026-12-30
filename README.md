# Nibble for M-VAVE FM-1

A four-channel tracker built for the FM-1 keyboard, knobs, buttons, key lights and 240 × 240 screen. Its reference is Little Sound Dj 9.4.2 on Game Boy. The firmware runs a native sequencer and chip synth. The offline player uses the same C engine, panel logic and project files.

**Version 1.0 RC1.** The update package has been run in an FM-1 emulator. Physical hardware testing is pending. No FM-1 was connected, scanned or flashed during development.

[Play Nibble](release/Nibble.html) · [Firmware](release/Nibble-FM1-1.0-rc1.fwsc) · [Hardware notes](docs/Hardware.md) · [Switch between LSDj and Nibble](release/Compare.html) · [Listen to Bit Test](release/Bit-Test.wav) · [Read the measurements](docs/Authenticity.md)

![The offline instrument, with four edit knobs above the illuminated keys and the phrase editor in the middle](docs/screens/player.png)

## Try it now

1. Open **release/Nibble.html** directly in desktop Chrome. Press Space to hear the editable four-channel sound check. The keys and LCD respond to mouse and touch. Click the LCD to enlarge it. Press Backslash to show a text description or `/` to read the current position with a screen reader.
2. Hit Space again. Choose **New**, start a blank song and press Enter to arm recording. Play some notes with **Z X C V B N M**. Each press advances the cursor. Press Enter again, then Space.
3. Press the right arrow for PU2. Arm recording and play a second part over the loop. Select WAV and NOI the same way. Each channel has one voice.
4. On the panel, **HOME** shows the song, **SEQ** opens a chain and **EDIT** returns to the phrase. Hold **SEQ** and tap white keys to toggle steps. Hold **SEL** and press **SEQ** to cue whole scenes on those same keys.
5. Stop and use **Export → .nib** to keep a portable copy. SAVE on the simulated panel writes a browser slot. Browser data can vanish when the file moves or storage is cleared. Export the user kit separately.

To compare a range of synth sounds, select **WAV**, press **ENV** and turn SELECT to the first group on instrument 02. Play a pitch, then hold **SEQ** with recording off. Each white key selects and plays a different synth at that pitch. Set K3 to **Manual** to choose a single frame. [Try all 16 banks](docs/Playing.md#play-the-synth-banks) or [compare the key presses to LSDj](release/Compare.html#synth-keys).

To [draw your own waveform](docs/Playing.md#draw-a-wave), choose WAV and tap FX twice. Hold SEQ and use the 16 white keys as the 16 levels of a four-bit waveform. Select two points to draw a ramp. You can hold a note as you draw to hear each change.

Try **New → Key Waves** or load **KEYWAVES** from the FM-1 Files menu. One held A4 plays two drawn shapes. On row 08, press FX to reach the second shape. [Play along](docs/Playing.md#hear-two-frames-in-one-note) or [listen to the same change on LSDj and the simulated FM-1](release/Compare.html#key-waves).

To audition a pulse patch, select **PU1** or **PU2**, press **ENV** and select the first group. With recording off, hold **SEQ**. The first four white keys play C2 at 12.5%, 25%, 50% and 75% duty. Each group repeats those shapes one octave higher. [See the keys and the pulse shapes](docs/Playing.md#choose-a-pulse-width).

To choose a noise sound, select **NOI**, open **ENV** and hold **SEQ** with recording off. Play the first two white keys. They share a clock and use different feedback taps. [Try all 120 settings](docs/Playing.md#choose-a-noise-pair) or [loop a pair against LSDj](release/Compare.html#noise-pairs).

Try the [word editor](docs/Playing.md#play-and-edit-a-word) with **WAV** selected. Turn PRESETS up to 40, press ENV then FX and play a key. Turn PRESETS to switch between BIT and GO. The cartridge and Nibble use the same sound numbers. Nibble synthesizes its own voice.

For a rising and falling slide, choose **New → Pulse Sweep**. Turn SELECT to row 04. Press **FX** to jump to the patch or turn K4 to change the sweep on that row. [Try the controls](docs/Playing.md#hear-a-pulse-sweep) or [compare all four pitch changes](release/Compare.html#pulse-sweep) with the tracker.

To hear your edits on the original tracker, use **Export → LSDj cartridge save**. Your current song starts in working memory and slot 00. Add other local slots only if you want them in the new file. [Cartridge exchange instructions](docs/Playing.md#saving-and-exchange)

To check the sound, open [the listening bench](release/Compare.html), press Play and switch between A and B. Select **FM-1 sim** above the plot to hear the compiled firmware against genuine LSDj in emulation. Select **Match level** to compensate for the simulated master volume. Try the eight-round blind test, or click PU1, PU2, WAV or NOI to isolate a voice without restarting. Use **Add a recording** to compare a capture with either reference.

On Bit Test, switch **DMG-B** and **CGB-E** to change both timer models. Open **Inspect note timing**, choose row 02 and select PU2 to hear the second pulse in isolation. **Loop 16 rows** repeats that phrase. **Save CSV** exports the 104 note and noise settings, their trigger times and the differences in samples. [How to read the timing table](docs/Authenticity.md#inspect-a-row)

For individual tones, try **Square** through **Fast noise**. Switch A between the tracker and a direct sound-register test on the original Game Boy or Color model. The [Chip Check ROM](release/Chip-Check.gb) runs that same test without LSDj. The FM-1 runs it from the mixer. Press **SEL + GLO** twice from Phrase, then **PLAY**. [Controls and recording instructions](docs/Playing.md#chip-check)

Try [Pulse restart](release/Compare.html#pulse-restart) and change DMG-B to CGB-E while it plays. Then choose [Start timing](release/Compare.html#start-timing) and compare immediate Play with a six-frame wait. The second test lets you hear an octave difference that Nibble can miss on the original Game Boy.

For a closer look, open [Four-bit wave](release/Compare.html#four-bit-wave) and expand **Inspect digital levels**. The upper line comes from a separate DMG-B circuit simulation. The lower one shows Nibble before filtering. **Largest gap** zooms in to eight chip clocks. [Read how the comparison works](docs/Authenticity.md#inside-the-sound-chip).

To hear **your own project** on both engines, choose **Compare a song** in the listening bench. Select your unmodified LSDj 9.4.2 `.gb` file and a `.nib`, `.lsdsng` or `.sav`. Pick the original Game Boy or Color and press **Compare**. The page runs your files locally. You can [inspect the register log](docs/Authenticity.md#compare-your-own-song) or clear both files when you finish.

The player and built-in listening tests are self-contained. They need no install, server, cartridge, MIDI device or network connection. Keep both HTML files beside one another for the cross-links. In a preview pane that blocks scripts, open the downloaded HTML in a browser.

## What RC1 passed

<!-- begin rc -->
Build **18EE65F0** occupies 465,108 bytes in the application slot and leaves 61,200 bytes of SRAM free. Both emulated flash models booted it. The 50 [audio stress runs](docs/stress.json) reported 0 underruns. The recovery tests interrupted [project saves](docs/power.json) at 406 points and [kit saves](docs/kit-power.json) at 206 points across those models.

For **Bit Test**, the unmodified LSDj program ran in SameBoy. The other side is the speaker stream from the compiled FM-1 package in emulation. Each pair below is left / right. A score of 1 means a perfect match on that measure.

| Game Boy model | Pitch and noise settings | Spectral cosine | Waveform correlation |
| --- | ---: | ---: | ---: |
| DMG-B | 104/104 | 0.9913 / 0.9906 | 0.8091 / 0.8088 |
| CGB-E | 104/104 | 0.9920 / 0.9910 | 0.8232 / 0.8189 |

The same notes can start with different oscillator phases. The spectrum and the individual samples measure different aspects of that sound. A separate [DMG-B circuit test](docs/gates.json) matched the four-bit level at all 35,016 tested transitions. After lining up the first edge of each signal, the largest timing difference was 0.7005 µs. [See the methods, exceptions and physical Game Boy measurements](docs/Authenticity.md).
<!-- end rc -->

## What's included

| File | Purpose |
| --- | --- |
| [Nibble.html](release/Nibble.html) | Offline instrument, guide, MIDI input, song and sample tools, WAV export, optional USB project transfer |
| [Compare.html](release/Compare.html) | Synchronized A/B and blind tests of Bit Test, its four solo tracks and 21 other tests, with waveform, spectrum and note timing views |
| [Nibble-FM1-1.0-rc1.fwsc](release/Nibble-FM1-1.0-rc1.fwsc) | Native release candidate for the M-VAVE FM-1. [Read the hardware notes first](docs/Hardware.md). |
| [Chip-Check.gb](release/Chip-Check.gb) | Original 32 KiB Game Boy test program with seven single-voice signals. Select a row and press A, or START for all seven. No save needed. |
| [FM1-Check.wav](release/FM1-Check.wav) | Same seven signals captured from the native FM-1 package in simulation. Try Add a recording → Chip Check on the listening page. |
| [Pulse-Sweep.nib](release/Pulse-Sweep.nib), [Pulse-Sweep.lsdsng](release/Pulse-Sweep.lsdsng) and [Pulse-Sweep.sav](release/Pulse-Sweep.sav) | Editable PU1 example with four sweep commands on one note |
| [Key-Waves.nib](release/Key-Waves.nib), [Key-Waves.lsdsng](release/Key-Waves.lsdsng) and [Key-Waves.sav](release/Key-Waves.sav) | Editable two-frame WAV example made with simulated FM-1 controls. Open the save in a separate emulator session. |
| [Bit-Test.nib](release/Bit-Test.nib), [Bit-Test-CGB.nib](release/Bit-Test-CGB.nib) and [Bit-Test.lsdsng](release/Bit-Test.lsdsng) | Same editable project with DMG timing, Color timing and in cartridge format |
| [Bit-Test.sav](release/Bit-Test.sav) | Fresh 128 KiB save for an isolated LSDj 9.4.2 emulator session. Back up your existing save before switching files. |
| [Bit-Test.wav](release/Bit-Test.wav) and [Bit-Test-6ch.wav](release/Bit-Test-6ch.wav) | Stereo and six-channel versions of the same exercise. Six-channel order is L, R, PU1, PU2, WAV, NOI. |
| [FM1-Emulator.wav](release/FM1-Emulator.wav) and [FM1-Color.wav](release/FM1-Color.wav) | DMG and Color speaker captures from the packaged app in the CPU emulator. Both include startup, playback and the stop. |
| [Playing](docs/Playing.md) | FM-1 panel map, recording, phrase commands, synthesis, live cues and file exchange |
| [Authenticity](docs/Authenticity.md) | Which observations match, which differ, the genuine tracker runs, DMG-01 recordings and raw results |
| [Building](docs/Building.md) | Pinned dependencies, compiler, emulator, measurements and automated checks |
| [Source and notices](NOTICE.md) | Licensing, credits and exact upstream sources |

## Design

Song rows point to chains. Chains hold up to 16 phrase references and transpositions. A phrase has 16 rows of note, instrument, command and argument. The two pulse channels, 32-sample 4-bit wave channel and shift-register noise channel keep their own playback positions. Tables can run two command loops, pitch and an envelope while a note is sounding.

Each of the four encoders above the buttons edits one field. The 16 white keys work as a step grid, range selector, patch selector, wave editor and scene launcher. The 11 black keys double as track selectors, mute, solo, undo and redo. Velocity and pressure can affect the sound. Try GLO row 3 to hear the difference. Choose DMG, CGB or a steady studio clock. Open the mixer with SEL + GLO and turn K4 while holding SEL for DMG, Pocket or Color bass response. Hear the difference in **Low pulse** on the listening bench. Stereo USB audio is the default. A six-channel option records the mix and individual voices at once. You can export the same layout from the player today and drop recordings into the listening bench for comparison.

The [comparison report](docs/Authenticity.md) separates the original tracker in emulation, recordings of a real DMG-01 and the output of this FM-1 package in simulation. The four-channel exercise uses the same 104 note and noise settings on both trackers. The volume and timing comparisons include the measured differences.

Nibble includes its own drum sounds and speech synthesizer. For a song using your own cartridge drums, [load your .kit before the song](docs/Playing.md#bring-your-own-lsdj-drum-sounds) and choose its bank number. The shared USER slot holds one complete 16 KiB bank. Other cartridge kits and speech will sound different. The timing and synthesis tests measure specific behavior. They cannot establish a bit-perfect replacement for every Game Boy or every song.
