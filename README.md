<p align="center">
  <a href="https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/index.html">
    <picture>
      <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/nibble.png">
      <img src="docs/media/nibble.gif" width="100%" alt="Play Nibble in your browser. The FM-1 display advances through a phrase as the keys light up and the four channel traces move.">
    </picture>
  </a>
</p>
<p align="center">
  <strong><a href="https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/index.html">Play now</a></strong> ·
  <a href="https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html">Listen A/B</a> ·
  <a href="https://github.com/nonlineartom/nibble-fm1/releases/tag/v1.0-rc1">Get RC1</a> ·
  <a href="docs/Playing.md">Manual</a>
</p>

**Nibble is custom firmware for the M-VAVE FM-1.** It puts Little Sound Dj’s song, chain and phrase workflow under your fingers. The two pulse channels, four-bit wave channel and noise generator share the same C engine in the browser and on the synth.

[Play the guest version](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/index.html) · Choose **Open the page** on raw.githack.com, then press <kbd>Space</kbd> or tap **PLAY**. This preview runs the [GitHub files](https://github.com/nonlineartom/nibble-fm1/tree/preview) without installing anything. **Export** before closing or refreshing to keep your song.

**Want the full version?** Download [Nibble.html](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble.html) (1 MiB) and [Compare.html](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html) to the same folder and open them in Chrome. Use these for persistent slots, importing files, MIDI and hardware transfers.

> [!IMPORTANT]
> **1.0 RC1** has passed tests on two emulated FM-1 flash chips. Installation on a physical unit is still unverified. Read the [backup and hardware notes](docs/Hardware.md) before trying the firmware.

## Make a loop

1. Stop playback. Choose **New → Blank song**. Press <kbd>Enter</kbd> to arm recording.
2. Play a few white keys, or type <kbd>Z</kbd> <kbd>X</kbd> <kbd>C</kbd> <kbd>V</kbd> <kbd>B</kbd> <kbd>N</kbd> <kbd>M</kbd>. Each note advances one row.
3. Press <kbd>Enter</kbd> again, then <kbd>Space</kbd>. Use <kbd>→</kbd> to move to the next voice. Arm recording again to overdub.
4. Choose **Export → Project file** for a portable `.nib`. **SAVE** keeps a slot until you reload the guest version.

## Keys and knobs

<a href="docs/Playing.md#fm-1-controls">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/controls.png">
    <img src="docs/media/controls.gif" width="100%" alt="Three running LCDs. The white keys toggle phrase steps, draw a 32-sample wave, and the four knobs change channel levels.">
  </picture>
</a>

| On the panel | Try this |
| :-- | :-- |
| **[Stamp steps](docs/Playing.md#a-step-grid-under-your-hands)** | Hold **SEQ** and tap the 16 white keys to add or remove notes. In the simulator you can latch SEQ with one click. |
| **[Draw a wave](docs/Playing.md#draw-a-wave)** | Select **WAV** and press **FX** twice. Hold **SEQ** and play from left to right to write levels 0 through F. |
| **[Mix live](docs/Playing.md#live-and-mixer)** | Hold **SEL** and tap **GLO**. Each knob controls one voice. In **Live**, the white keys launch scenes and the black keys select, mute and solo tracks. |

The FM-1 also supplies [velocity and pressure](docs/Playing.md#try-velocity-and-pressure), [MIDI clock](docs/Playing.md#project-midi-and-sync) and [six-channel USB audio](docs/Playing.md#record-four-separate-tracks-over-usb) for the stereo mix plus four separate tracks. Exchange songs with LSDj using [`.lsdsng` and `.sav`](docs/Playing.md#saving-and-exchange), or load [your own drum kit](docs/Playing.md#bring-your-own-lsdj-drum-sounds).

## Hear it against LSDj

<a href="https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/media/compare.png">
    <img src="docs/media/compare.gif" width="100%" alt="Open the listening bench. A shared playhead runs across the LSDj 9.4.2 and compiled FM-1 waveforms for Bit Test.">
  </picture>
</a>

Open the **[listening bench](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html)**, choose **FM-1 sim**, tick **Match level** and play. Press <kbd>A</kbd> and <kbd>B</kbd> to switch without restarting. Try **Pulse Sweep**, **Key Waves** or the eight-round blind test.

**A** is the unmodified [LSDj 9.4.2](https://www.littlesounddj.com/lsd/latest/rom_images/stable/) running in [SameBoy](https://github.com/LIJI32/SameBoy/releases/tag/v1.0.5). **B** in FM-1 sim mode is the compiled firmware running in [fm1-emu](https://github.com/joakimeriksson/fm1-emu). Both played the same 64 rows of *Bit Test*. All 104 pitch and noise settings matched on both Game Boy models.

You can still hear differences in phase, fast noise and some attacks. The built-in drums and speech are original Nibble sounds. The [measurement report](docs/Authenticity.md) includes a [DMG-B circuit simulation](docs/Authenticity.md#inside-the-sound-chip), [seven physical Game Boy recordings](docs/Authenticity.md#physical-chip-measurements) and the [known limits](docs/Authenticity.md#limits-and-next-checks).

<details>
<summary><strong>RC1 measurements and test results</strong></summary>

<!-- begin rc -->
Build **18EE65F0** occupies 465,108 bytes in the application slot and leaves 61,200 bytes of SRAM free. Both emulated flash models booted it. The 50 [audio stress runs](docs/stress.json) reported 0 underruns. The recovery tests interrupted [project saves](docs/power.json) at 406 points and [kit saves](docs/kit-power.json) at 206 points across those models.

For **Bit Test**, the unmodified LSDj program ran in SameBoy. The other side is the speaker stream from the compiled FM-1 package in emulation. Each pair below is left / right. A score of 1 means a perfect match on that measure.

| Game Boy model | Pitch and noise settings | Spectral cosine | Waveform correlation |
| --- | ---: | ---: | ---: |
| DMG-B | 104/104 | 0.9913 / 0.9906 | 0.8091 / 0.8088 |
| CGB-E | 104/104 | 0.9920 / 0.9910 | 0.8232 / 0.8189 |

The same notes can start with different oscillator phases. The spectrum and the individual samples measure different aspects of that sound. A separate [DMG-B circuit test](docs/gates.json) matched the four-bit level at all 35,016 tested transitions. After lining up the first edge of each signal, the largest timing difference was 0.7005 µs. [See the methods, exceptions and physical Game Boy measurements](docs/Authenticity.md).
<!-- end rc -->

</details>

## Downloads and development

| Get started | What you get |
| :-- | :-- |
| [Offline ZIP](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble-FM1-1.0-rc1.zip) | Unzip the 41 MiB bundle. Open `Nibble.html` from the `release` folder in desktop Chrome. Includes the A/B bench, source, examples, firmware and tests. |
| [Firmware](https://github.com/nonlineartom/nibble-fm1/releases/tag/v1.0-rc1) | The `.fwsc` update, individual downloads and [SHA-256 checksums](release/SHA256SUMS). [Read this first](docs/Hardware.md#before-any-hardware-trial). |
| [Guided tour](docs/Tour.md) | Try the presets, export a tracker save and inspect the timing of individual notes. |
| [Build and test](docs/Building.md) | Compile the firmware, run the browser tests and repeat the chip comparisons. [How the animations and Pages site work](showcase/README.md). |

```sh
git clone https://github.com/nonlineartom/nibble-fm1.git
cd nibble-fm1
tools/setup --browser
tools/test --quick
```

See the [prerequisites](docs/Building.md#build) first. The [22 built-in comparisons](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html) need no cartridge software. Comparing a song of your own requires [your own copy of LSDj](docs/Authenticity.md#compare-your-own-song). Open the downloaded Compare.html for that test. It runs locally in your tab.

[MPL 2.0](LICENSE) · [Credits and third-party notices](NOTICE.md) · Independent of M-VAVE, Nintendo and Little Sound Dj.
