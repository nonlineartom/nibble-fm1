# How close is Nibble to the cartridge?

[Listen and switch A/B](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html) · [Play or edit the project](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/index.html) · [Repeat the tests](Building.md)

The guest links open the public GitHub files through raw.githack.com. Choose **Open the page**. Export songs before closing the preview. For persistent slots, MIDI and file imports use the [offline player](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble.html) and [full bench](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html).

The primary target is **Little Sound Dj 9.4.2 on the original Game Boy**. Five comparisons separate the sequencer, digital oscillators, output filtering and FM-1 implementation.

| Question | Reference | What was measured |
| --- | --- | --- |
| Does the tracker make the same decisions? | The unmodified [LSDj program](https://www.littlesounddj.com/lsd/latest/rom_images/stable/) running under [SameBoy](https://github.com/LIJI32/SameBoy/releases/tag/v1.0.5) | Audio register writes, note timing, wave data, project exchange and rendered audio |
| What happens when the tracker is removed? | [Chip Check](../gameboy/chip.asm) writes the same settings to DMG-B and CGB-E in SameBoy | Direct register values, level, waveform and timing on all four channels |
| Do the digital oscillators match the chip design? | A [DMG-CPU B gate simulation](https://github.com/msinger/dmg-sim/tree/786f8c8aaac7ae507eac2a59f2a7d3d5e91dfe66) independent of SameBoy | [All digital level changes](#inside-the-sound-chip) over complete pulse, wave and noise periods, before filtering |
| Does the synth sound like a Game Boy? | Published recordings of a physical DMG-01 from the [square](https://github.com/not-chciken/gb-square-test/tree/076f9200977b6c8dd96a432de758278fced79da1) and [noise](https://github.com/not-chciken/gb-noise-test/tree/a783953a049a78835e7fe7caf4d7c1558e3afe0a) test projects | Frequency, duty, envelope, sweep and noise waveform |
| Does the compiled package play what you heard in the editor? | The actual FM-1 application in [fm1-emu](https://github.com/joakimeriksson/fm1-emu/releases/tag/v0.6.1) versus its WebAssembly export | Whole-exercise stereo audio, callback deadlines, screen and project recovery |

There was **no physical FM-1, Game Boy or cartridge attached**. The default side A uses the actual tracker in emulation. The Chip buttons run the independent register test in emulation. The separate physical comparisons use previously recorded chip test tones. A physical DMG-01 playing this particular project remains unmeasured.

![Listening page with the Bit Test exercise](screens/compare.png)

## First listen

Open [Compare.html](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html) in a desktop browser. Start with BIT TEST, switch sources while it plays, then try the four-bit wave and the fastest noise. The scene is a short exercise written for this project. For an independent listen, open [Bit-Test.lsdsng](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test.lsdsng) in a fresh save with your own tracker. The paired [Bit-Test.nib](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test.nib) is directly editable in Nibble. The [stereo](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test.wav) and [six-channel](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test-6ch.wav) renders are from the offline player.

Choose **FM-1 sim** above the plot to put the compiled FM-1 output on B and the unchanged tracker on A. **Mix** switches B back to the engine at full gain. Choose **Match level** to attenuate the louder take during playback only. Both channels receive the same factor, calculated from the RMS of all samples. The plots, measurements and downloads retain their original levels. This helps remove the master volume cue in an eight-trial blind test. Equal RMS does not guarantee equal perceived loudness.

The scene runs 64 rows at 125 BPM, or 338,688 stereo frames at 44.1 kHz. A starts at the first WAV trigger. The first PU1 trigger follows 34 samples later on DMG-B and 17 on CGB-E. B starts at the transport command. Both play for 7.68 seconds at their original speed. The same window covers all metrics. Of 32 PU1, 8 PU2, 16 WAV and 48 NOI pitch or noise register events, **all 104 values matched in order on each model**. The two native projects differ only in their timer byte and checksum. Use GLO row 4 K4 to set CGB or open [Bit-Test-CGB.nib](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test-CGB.nib). Keep the Mixer output filter on DMG for these comparisons. [DMG-B](mix-dmg.json) · [CGB-E](mix-cgb.json) · [Measurement code](../tests/reference/listen.py)

### Whole exercise

Read the pairs as left / right. A positive dB value means the second source is louder. The “engine” is the digital output at full gain. The “package” is the speaker stream produced by running the compiled .fwsc in the FM-1 CPU emulator.

<!-- begin mix -->
| Model | Stereo pair | Row RMS | Spectral cosine | Raw samples | Level change, dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | LSDj to Nibble engine | 0.999723 / 0.999705 | 0.991348 / 0.990610 | 0.80914368 / 0.80882864 | −0.031 / −0.033 |
| DMG-B | LSDj to FM-1 package | 0.999723 / 0.999706 | 0.991348 / 0.990610 | 0.80914359 / 0.80882862 | −3.280 / −3.281 |
| DMG-B | Engine to FM-1 package | 1.000000 / 1.000000 | 1.000000 / 1.000000 | 0.99999997 / 0.99999997 | −3.248 / −3.248 |
| CGB-E | LSDj to Nibble engine | 0.999687 / 0.999630 | 0.992005 / 0.990958 | 0.82321438 / 0.81890162 | −0.006 / −0.015 |
| CGB-E | LSDj to FM-1 package | 0.999687 / 0.999630 | 0.992005 / 0.990958 | 0.82321436 / 0.81890172 | −3.255 / −3.263 |
| CGB-E | Engine to FM-1 package | 1.000000 / 1.000000 | 1.000000 / 1.000000 | 0.99999997 / 0.99999997 | −3.248 / −3.248 |

Both speaker captures use MASTER 850/1023 in the emulator. All levels above use the original recording gain. The residuals below are a separate check of the port after fitting one common gain to the engine render.

The [DMG-B speaker capture](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Emulator.wav) starts its 338,688-frame exercise at sample 54,912. The residual is 0.590 PCM16 units RMS.

The [CGB-E speaker capture](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Color.wav) starts its 338,688-frame exercise at sample 84,864. The residual is 0.588 PCM16 units RMS.

[CPU measurements](native.json) · [Analysis](../tests/native_compare.py)
<!-- end mix -->

- **Row RMS** compares the 64 row loudness envelopes. It reveals missed hits and misplaced accents, but discards pitch and phase within each row.
- **Spectral cosine** compares the magnitudes of a succession of Fourier transforms. Each window uses 1,024 samples with a Hann taper and a 256-sample hop. It measures frequency content over time.
- **Raw samples** use correlation over the complete waveform, with no further adjustment per note. A small change in a duty counter or noise sequence can lower this score even with the same pitch and level. In this exercise the levels and spectra agree more closely than the raw waveforms. None of these scores is a percentage of authenticity.

### Solo a voice

Click PU1, PU2, WAV or NOI while the exercise plays. Try the first pulse with headphones, then the noisy percussion. Press **Blind test** to identify X over eight randomized trials. In **Spectrum** view, pause the playback and move across the graph to read the frequency bins.

![Noise alone in the listening bench](screens/solo.png)

For each model, the reference uses six separate tracker passes with identical register writes and timestamps. One pass is the stereo mix and one has every channel muted in SameBoy. Each other pass isolates one voice. Subtracting the muted baseline removes a shared startup transient. The solos use the right channel because PU2 is panned right. The four FM-1 taps are at half gain for comparison with the stereo mixer.

<!-- begin solos -->
| Model | Solo | Events | Row RMS | Spectral cosine | Raw samples | Level change, dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | PU1 | 32 / 32 | 0.999627 | 0.987927 | 0.603555 | −0.014 |
| DMG-B | PU2 | 8 / 8 | 0.999974 | 0.996938 | 0.693085 | −0.082 |
| DMG-B | WAV | 16 / 16 | 0.999294 | 0.999563 | 0.992124 | −0.035 |
| DMG-B | NOI | 48 / 48 | 0.999953 | 0.998118 | 0.668528 | −0.078 |
| CGB-E | PU1 | 32 / 32 | 0.999663 | 0.989761 | 0.613598 | −0.005 |
| CGB-E | PU2 | 8 / 8 | 0.999908 | 0.994666 | 0.446735 | −0.021 |
| CGB-E | WAV | 16 / 16 | 0.999708 | 0.999660 | 0.994348 | −0.032 |
| CGB-E | NOI | 48 / 48 | 0.999987 | 0.998493 | 0.714204 | −0.043 |

Recombining the four solos with the muted baseline left this much RMS error in PCM16 units against the full tracker pass, DMG-B left / right 0.933 / 1.236, CGB-E left / right 0.963 / 1.497. The test checked all 1,354,752 unscaled Nibble stem samples per timer against the emulated USB audio port on each flash model. [DMG results](mix-dmg.json) · [Color results](mix-cgb.json)
<!-- end solos -->

Listen for differences on the second pulse, especially on Color. This instrument plays a fast arpeggio. Its pitch sequence and energy can agree even while the pulse edges land in different places. The [arpeggio test](#pulse-arpeggios) checks individual pitch changes as well as complete phrases.

### Inspect a row

Open **Inspect note timing** under Bit Test. Choose row **02** and select **PU2**. You can switch models or A/B while the same phrase repeats. Select PU2 again to hear how it sits in the mix. **Loop 16 rows** restricts playback to the selected block. Closing the table releases the loop.

![Second pulse with the note timing table open](screens/rows.png)

- The first column after the voice shows note, instrument and command. A blank note means no new attack. A previous sound may still be ringing.
- The register columns are hexadecimal. For pulse and wave they show the 11-bit pitch value. For noise they show NR43. A is the last value written by LSDj within six milliseconds of the row boundary. B is the value observed in the sequencer at the start of that row.
- A start and B start use 44,100 samples per second. A comes from the last Game Boy trigger for the note. Some commands trigger twice. B is when the Nibble engine schedules that trigger, including its delay. Both are relative to the row boundary. A positive **B − A** means Nibble is later. These are sequencer times. They do not measure speaker latency or the first nonzero sample.
- **Save CSV** exports all four blocks of the selected model. The file includes absolute sample numbers from the start of each pass, the phrase, trigger count and register values. [Read the measurement code](../tests/reference/notes.py).

<!-- begin triggers -->
| Model | Voice | Notes | Within 2 samples | Mean absolute error | Largest error | Largest, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | PU1 | 32 | 30 | 0.625 | 7 | 0.159 |
| DMG-B | PU2 | 8 | 8 | 0.750 | 2 | 0.045 |
| DMG-B | WAV | 16 | 13 | 3.062 | 14 | 0.317 |
| DMG-B | NOI | 48 | 40 | 1.667 | 20 | 0.454 |
| DMG-B | All four | 104 | 91 | 1.490 | 20 | 0.454 |
| CGB-E | PU1 | 32 | 32 | 0.188 | 1 | 0.023 |
| CGB-E | PU2 | 8 | 8 | 0.625 | 1 | 0.023 |
| CGB-E | WAV | 16 | 13 | 1.750 | 7 | 0.159 |
| CGB-E | NOI | 48 | 47 | 0.375 | 4 | 0.091 |
| CGB-E | All four | 104 | 100 | 0.548 | 7 | 0.159 |
<!-- end triggers -->

### Changing signals

The 21 tests after Bit Test include a pitch sweep, vibrato, wave morph, noise ramp, [16 noise keys](#noise-pairs-on-the-keys) and [16 synth banks](#synth-banks-on-the-keys). Try **Short DMG** and then **Short CGB**. On both, A plays the genuine tracker and B plays Nibble under the corresponding timing profile. Listen through the second half of the note, when the Game Boy models diverge. [Motion measurements](mix-dmg.json) · [Noise details](#moving-noise)

![Wave spectrum and frequency cursor](screens/spectrum.png)

### Single tones

For isolated tones, the measurement uses actual waveform samples. Each voice plays alone for a second. Samples 5,000 through 32,999 are centered, with gain left unchanged for the level comparison. **Unshifted** uses the raw trigger alignment. **Aligned** uses zero padding and just one delay, in sixteenths of a sample. All four channels can lead or lag by up to two samples. A negative value means the reference arrived first. Neither test uses EQ, time stretching or a change of polarity. This tests the sustained part, leaving attack behavior for other checks. Values below are for the original Game Boy model. [All 14 DMG signals](measurements-dmg.json) · [CGB results](measurements-cgb.json) · [Method](../tests/reference/validate.py)

<!-- begin tones -->
| Signal | Unshifted | Aligned | Lag, samples | Level change, dB |
| --- | ---: | ---: | ---: | ---: |
| PU1 A4 at 12.5% | 0.899722 | 0.999902 | 1.3125 | −0.024 |
| PU1 A4 at 50% | 0.976479 | 0.999960 | 0.8750 | −0.024 |
| PU2 A4 at 50% | 0.964488 | 0.999951 | 1.1250 | −0.024 |
| 32-point WAV triangle at A3 | 0.999992 | 0.999995 | 0.0625 | −0.023 |
| 15-bit noise, note 30 hex | 0.960677 | 0.999833 | -0.3125 | −0.018 |
| 15-bit noise, note 36 hex | 0.897005 | 0.997165 | 0.3125 | −0.080 |
| 15-bit noise, note 38 hex | 0.871963 | 0.996585 | -0.3125 | −0.092 |
| 15-bit noise, fastest clock | 0.980356 | 0.981630 | -0.0625 | +0.027 |
| 7-bit noise, fastest clock | 0.980791 | 0.982489 | -0.0625 | +0.157 |
<!-- end tones -->

A wider search can pick up a later repetition of the same waveform. The two-sided window keeps the comparison close to the actual trigger. The separate Chip Check comparison allows a larger offset for the direct pitch writes.

<!-- begin high-notes -->
The [upper register test](../tests/reference/treble_test.py) repeats this comparison at eight high notes with all four duty cycles on both pulses, plus four WAV shapes at three volume levels. Across 160 cases per chip the lowest aligned waveform correlations were [0.996948 on DMG](treble-dmg.json) and [0.996591 on CGB](treble-cgb.json). The largest level difference was 0.093 dB.
<!-- end high-notes -->

Timers beyond the keyboard range can reach frequencies too high to hear. At the fastest rates Nibble calculates only the harmonics that fit below half the sample rate.

### Direct register tests

Open **Square** through **Fast noise** in the [listening bench](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html). **LSDj DMG** and **LSDj CGB** play a single phrase event in the original tracker. **Chip DMG** and **Chip CGB** run [Chip-Check.gb](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Chip-Check.gb), our standalone Game Boy program. The model stays fixed when switching between tracker and direct. B plays the FM-1 synth with the corresponding timer profile and the DMG output filter. Try the four-bit wave first, then the fast noise. Inspect the first few milliseconds as well as the held sound.

![Direct CGB comparison](screens/direct.png)

The [register test](../tests/reference/chipcheck.py) boots the 32 KiB ROM with SameBoy's open boot programs. It operates the menu, tests each selection, verifies stop within a display frame of B and checks the trigger registers in a second complete run. Each DAC goes to both outputs at maximum mixer level. Each case starts with a power cycle of the sound unit. No tracker code or samples enter this program.

- The pulse timers are 0x6D6. A divisor of 298 puts the nominal A4 at 439.839 Hz. Tests 1 and 2 select 50% and 12.5% duty on PU1. Test 3 uses 25% on PU2.
- The triangle uses the same timer with 32 ascending and descending four-bit values, for 219.919 Hz. The direct writer goes straight to pitch. LSDj briefly sets another period at the start of the wave.
- The three NR43 settings are 05, 0D and 00 hex. These cover a long shift register, a short register with the same clock and the fastest long-register clock.

The first three comparisons below allow one fixed offset. The direct pulse and wave pairs allow up to twelve samples either way. Noise allows two. The fourth comparison uses the direct trigger with no offset. Lag and level are for **direct to Nibble**. Playback and the plots use the original samples. A high aligned correlation indicates a close sustained waveform. It says little about the first few milliseconds. Both Game Boy programs use the same emulator, so agreement between them cannot validate that emulator's analogue output. [All settings and measurements](chipcheck.json)

<!-- begin direct -->
| Signal | Chip | LSDj vs direct | LSDj vs Nibble | Direct vs Nibble | Direct vs Nibble, unshifted | Lag, samples | Δ dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Square | DMG-B | 0.999974 | 0.999911 | 0.999950 | 0.961402 | 1.1875 | -0.024 |
| Narrow pulse | DMG-B | 0.999935 | 0.999972 | 0.999957 | 0.878929 | 1.5 | -0.024 |
| Second pulse | DMG-B | 0.999958 | 0.999942 | 0.999975 | 0.939920 | 1.3125 | -0.024 |
| Four-bit wave | DMG-B | 0.999824 | 0.999985 | 0.999806 | 0.979563 | 6.0 | -0.022 |
| Long noise | DMG-B | 0.999722 | 0.997292 | 0.997511 | 0.726939 | 0.5 | -0.080 |
| Short noise | DMG-B | 0.999951 | 0.997438 | 0.997484 | 0.724417 | 0.5 | -0.081 |
| Fast noise | DMG-B | 0.998967 | 0.980817 | 0.980737 | 0.423899 | 0.6875 | +0.027 |
| Square | CGB-E | 0.999979 | 0.999968 | 0.999937 | 0.946694 | 1.5 | -0.024 |
| Narrow pulse | CGB-E | 0.999987 | 0.999956 | 0.999981 | 0.951294 | 0.8125 | -0.024 |
| Second pulse | CGB-E | 0.999955 | 0.999969 | 0.999972 | 0.981291 | 0.625 | -0.024 |
| Four-bit wave | CGB-E | 0.999830 | 0.999995 | 0.999823 | 0.982267 | 5.3125 | -0.022 |
| Long noise | CGB-E | 0.998952 | 0.997405 | 0.996745 | 0.909844 | 0.25 | -0.081 |
| Short noise | CGB-E | 0.999968 | 0.996407 | 0.996452 | 0.969027 | 0.125 | -0.081 |
| Fast noise | CGB-E | 0.998382 | 0.981334 | 0.981959 | 0.843304 | 0.3125 | +0.022 |
<!-- end direct -->

### Inside the sound chip

On the [four-bit wave](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#four-bit-wave) choose **LSDj DMG** or **Chip DMG**, then open **Inspect digital levels**. You can also inspect both shapes of [Key Waves](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#key-waves). Click a change in the plot or step through the transitions with the arrows. **Largest gap** magnifies a single transition. **Show pattern** returns to the wider view.

![Steady triangle wave at the two converter inputs](screens/pins.png)

The upper trace comes from [dmg-sim](https://github.com/msinger/dmg-sim/tree/786f8c8aaac7ae507eac2a59f2a7d3d5e91dfe66), built from [DMG-CPU B schematics](https://github.com/msinger/dmg-schematics) traced from the chip. Three [original test programs](../tests/gates/circuit.py) run in the simulated CPU. Each programs all four oscillators directly, then halts. An [external monitor](../tests/gates/probe.sv) samples the four-bit digital inputs of all four converters once per 4,194,304 Hz clock. No SameBoy code or tracker runs in this measurement.

The lower trace comes from [the Nibble oscillator](../fm1/tone.c) just before its band-limiting filter. It includes all changes within each 44.1 kHz output sample, which is important for noise running at 524,288 shifts per second. A [test driver](../tests/gates/dac.c) uses the Chip Check page for seven cases, then plays the actual two-frame project to check the triangle and ramp at the higher pitch. Both shapes use all 16 possible levels.

<!-- begin gates -->
All 35,016 transitions reached the same four-bit value. The largest relative time difference was 0.7005 µs. Negative values mean Nibble switched earlier.

| Signal | Steps × clocks | Periods | Levels matched | Earliest, µs | Latest, µs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Square | 8 × 1,192 | 24 | 48 / 48 | -0.1197 | +0.5501 |
| Narrow pulse | 8 × 1,192 | 16 | 32 / 32 | -0.0576 | +0.6159 |
| Second pulse | 8 × 1,192 | 24 | 48 / 48 | -0.0405 | +0.6294 |
| Four-bit wave | 32 × 596 | 12 | 360 / 360 | -0.6699 | +0.0351 |
| Long noise | 32,767 × 80 | 1 | 16,384 / 16,384 | -0.6719 | +0.0363 |
| Short noise | 127 × 80 | 16 | 1,024 / 1,024 | -0.1986 | +0.5093 |
| Fast noise | 32,767 × 8 | 1 | 16,384 / 16,384 | -0.0621 | +0.6463 |
| Triangle 00 | 32 × 298 | 16 | 480 / 480 | -0.6715 | +0.0351 |
| Ramp 01 | 32 × 298 | 16 | 256 / 256 | -0.7005 | +0.0041 |
<!-- end gates -->

**Timing.** Each signal starts on its first rise, after any initial DAC connection. Key Waves starts a new measurement for each shape. The test counts every subsequent change over whole periods, including the first rise and excluding the repeated end point. It checks the closing edge separately. A wave with adjacent equal levels has fewer changes than sample positions. The two long noise cases make the same 32,767 shifts with different clock dividers. The 127-step sequence repeats 16 times.

**Resolution.** Nibble places each transition at one of 32 positions per output sample, about 0.709 µs apart. The graph and CSV use exact integer clocks on each side. Only the difference column needs conversion to microseconds. In the magnified view each vertical grid line marks a DMG clock and the full height of each trace represents that single level change. The [verifier](../tests/gates/verify.py) allows one fixed starting phase per signal, with no speed adjustment or alignment of individual edges.

![Largest timing difference in the fastest noise case, magnified to eight Game Boy clocks](screens/pins-edge.png)

**Connection to the FM-1.** The instrumented host and the emulator running the firmware must give identical USB stems on both virtual flash parts. The release test compares the four channels over all seven active 53,161-sample Chip Check gates and both seconds of Key Waves. The timing tap itself is compiled out of the firmware. [Measurements](gates.json) · [Gate data](../tests/gates/dmg.json) · [Reproduction](Building.md#digital-oscillator-check)

**Pulse restarts.** A [separate test](../tests/gates/reload.py) moves the second and third trigger on each pulse channel around a period boundary. Fourteen small programs produced 84 triggers. Nibble matched the DMG-B circuit at all 1,004 timer rollovers, including their times in Game Boy clocks and the digital level even when it stayed the same. The test repeats with the new trigger scheduled in advance, then again with it arriving after the audio cursor has passed it. This measures the state of the new note. An output sample already played cannot be corrected. [Raw reload traces](../tests/gates/dmg-reload.json)

The steady-tone comparison covers digital output at those settings. It leaves out the delay before the first event, the interval between the two Key Waves frames, the analogue mixer, component variation and speaker response. The [tracker](#inspect-a-row) and [physical measurements](#physical-chip-measurements) address different parts of the sound.

### Chip Check recordings

Use **Add a recording → Chip Check** with the included [simulated FM-1 recording](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Check.wav) or a complete WAV of your own. The included recording uses DMG timing and the default output filter. Select **Nibble DMG** for its nearest reference, **LSDj DMG** to compare the tracker or **Chip DMG** for the bare sound registers. Choose a signal in the table. Use **Save readings** for CSV. A file remains local to the tab.

![Measurements for a deliberately detuned recording](screens/chipfile.png)

This screenshot shows a test file with a deliberate speed increase of 0.5%, a lower gain and one silent channel. The measured pitch moved by approximately +8.63 cents. [Browser tests](../tests/chipfile.cjs) include changes in speed in both directions, mono, stereo, a 48 kHz input, missing signals, channel levels, playback and export.

- The input should include some silence before **START** and after **DONE**. A full run lasts about 10.85 seconds. Each tone lasts 72 Game Boy frames, followed by 24 quiet frames before the next. The FM-1 schedules 53,161 samples on and 17,721 off. With a single start at zero the last gate ends at sample 478,452 inclusive.
- [The detector](../web/chipfile.js) searches the recording for six gaps using local AC power, then refines each transition. It can choose either of the first two channels. Check the first second of each note by ear. An edited start changes just that reading. Auto align restores all seven detected positions. An overload warning refers to the input file as a whole.
- The score compares the average shape of the spectrum between samples 5,000 and 32,999 of each excerpt. It uses a Hann window of 1,024 samples, a hop of 512 samples, the square root of the accumulated power in each bin and cosine similarity. The pitch estimate searches ±2.5% around the expected fundamental. A weak peak or a noise test has no pitch reading. The level and cents columns are input minus reference. The page does no pitch correction.
- Results include the recorder's timebase and gain. A headphone capture also includes that unit's output circuit, volume control and load. Do not use a dB offset from a different setup as an absolute level calibration.

[The simulated panel test](../tests/calibration.py) compares all four mono USB streams, including every gap, between the CPU package and the host. It separately checks the stereo signal with the volume control in circuit. It repeats for each chip profile and both simulated flash parts. The zero-volume case checks that the stereo mix stays silent from the first sample, even though the pre-master tap still carries audio. [CPU measurements](performance.json)

### Compare your own song

In [Compare.html](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html), choose **Compare a song**. The included examples are ready to play. A new render needs your own copy of the unmodified [LSDj 9.4.2 program](https://www.littlesounddj.com/lsd/latest/rom_images/stable/).

1. Select the unzipped `.gb` file. Leave **Bit Test** selected or choose a Nibble project, a format 22 `.lsdsng` or the working song in a `.sav`. You can also drop both files together. Start the arrangement at row 00.
2. Pick the DMG-B or CGB-E and a duration from 4 to 16 seconds. **Compare** verifies the program locally, creates a fresh working save and starts both engines. The files stay in the page. **Clear files** releases the temporary comparison and selections.
3. Play, switch sides, inspect either stereo channel or start a blind test. Under **Project and register details**, look for conversion warnings. **Save register log** writes up to 32,768 sound register operations to CSV. Sample zero is the first channel trigger. Negative times show setup before it. Trigger writes include wave refreshes as well as notes.

![Private comparison and cartridge register log](screens/own-song.png)

A uses the open [SameBoy 1.0.5 core](https://github.com/LIJI32/SameBoy/releases/tag/v1.0.5) in a temporary Web Worker. Its [short startup routine](../web/duet.c) uses the [documented register state](https://github.com/gbdev/pandocs/blob/master/src/Power_Up_Sequence.md#console-state-after-boot-rom-hand-off) and silently triggers pulse 1 before handing control to LSDj. Omitting the trigger changed the DMG tempo by about 2.4% in this test. B uses the C engine from the firmware with the selected timer, the DMG filter, full track gains and neutral mixer pan. Cartridge panning still applies. External banks and FM-1 performance gestures are unavailable here. Samples and speech can differ substantially.

Both sides start at the first trigger and play at their own speed. The score is the cosine similarity of the two stereo magnitude spectra over time. The calculation removes the mean from each 1,024-sample window, applies a Hann window, skips DC and advances by 512 samples. Waveform correlation includes phase. The level change compares total stereo power after removing each channel's mean. Playback gain matching leaves all three measurements untouched.

The [independent browser check](personal.json) uses Bit Test. It compares A with the same program after the full open-source SameBoy startup, then compares A with B. The full and silent starts matched all 104 note register checks on both models. Browser B matched the native C render at every 16-bit stereo sample. Timing at startup still affects phase, even between two runs of the same tracker.

<!-- begin personal -->
| Model | Comparison | Row RMS L / R | Spectrum | Waveform | Level change (dB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Full boot to silent startup | 0.999647 / 0.999633 | 0.98837 | 0.72651 | +0.023 |
| DMG-B | LSDj to Nibble | 0.999738 / 0.999715 | 0.99123 | 0.82836 | −0.032 |
| CGB-E | Full boot to silent startup | 0.999956 / 0.999922 | 0.99284 | 0.81732 | −0.016 |
| CGB-E | LSDj to Nibble | 0.999686 / 0.999555 | 0.99033 | 0.77291 | −0.002 |
<!-- end personal -->

### Compare a recording from your own unit

1. For a trial without a device, choose [FM1-Emulator.wav](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Emulator.wav) for DMG or [FM1-Color.wav](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Color.wav) for CGB. For your own capture, record all 64 rows from the beginning, with up to 52 seconds of headroom for silence and the tail. Keep the project unchanged. Use stereo USB capture if possible. Turn off normalization and effects.
2. Open [Compare.html](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html), expand **Add a recording**, choose LSDj or Nibble with the matching timer, and drop the WAV in the window. Everything is processed locally. A six-channel capture uses the first stereo pair.
3. Switch A and B at the same playhead. Check the start, adjust the sample number if a repeated passage confused the alignment and compare again. The player reports the score across the rows, level difference and unshifted sample correlations within that window. A mono capture uses a mono fold of the chosen reference. Recorded levels and hardware clock drift affect the numbers.

[The alignment code](../web/capture.js) searches for a single start with the strongest agreement in short-window RMS. It resamples once to 44.1 kHz as needed. Changing the reference runs alignment again. The WAV stays in memory until removed or the page is closed. Local tests used a stereo export with exactly 97,531 leading silent samples, a six-channel export and a 48 kHz mono signal.

![Local recording compared to the built-in exercise](screens/recording.png)

## Physical chip measurements

The seven FLAC files are single-voice test signals recorded by the authors of the two hardware tests. The [analysis script](../tests/reference/dmg_audio.py) checks each published file by SHA-256, decodes it as 44.1 kHz mono, and sets the same register parameters through a small [calibration adapter](../tests/reference/nibble.c). The oscillator, timer, sweep, E envelope, length and output code are the firmware functions. These checks isolate chip synthesis from the tracker. The recordings are external test inputs and are omitted from the distribution.

<!-- begin physical -->
| DMG-01 test | Result |
| --- | --- |
| Pulse 1, steady | **441.2973 Hz** on the recorded unit, **441.3202 Hz** in Nibble. Negative for 50.025% and 50.038% of the window. Waveform correlation 0.998508. |
| Pulse 2, narrow and rising | **441.2962 Hz** on the recorded unit, **441.3211 Hz** in Nibble. Waveform correlation 0.983675. Mean absolute normalized envelope error 0.0454. |
| Pulse 5, rising sweep | Median frequency difference 0.021%, worst 0.073%. |
| Pulse 6, falling sweep | Median frequency difference 0.150%, worst 0.627%. |
| Noise 5, fast rising | Whole-recording correlation 0.946692. |
| Noise 7, medium falling | Whole-recording correlation 0.989118. |
| Noise 8, slow falling | Whole-recording correlation 0.987326. |
<!-- end physical -->

For pulse 1, the register value is 0x6D7, so the Game Boy timer gives 131072 ÷ (2048 − 1751) Hz. This is deliberately different from imposing 440 Hz. Steady and rising pulse comparisons use 8,000 samples after the initial transient and permit one shift of up to 51 samples. The sweep estimates use 19 windows of 1,340 samples from 80 to 530 ms. The noise measurement keeps the attack, tail and recording background, removing mean and allowing one shift for leading silence in sixteenths of a sample. Restricting the shift to whole samples gave 0.925669, 0.980706 and 0.987165 in the same order. All three physical noise cases exercise 15-bit mode. The physical data does not cover the wave channel or short noise mode. [Register inputs, recording identifiers and measured series](dmg-01.json)

### Low pulse and the output stage

Choose **Low pulse** in [Compare](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html). A plays a sustained 50% pulse from LSDj 9.4.2 on the DMG-B model. B switches the firmware’s stereo amplifier between DMG, Pocket and Color. The same low C sounds quite different through those filters. The game clock setting stays fixed. In the tracker the envelope is A0, which writes A8 to NR12 for a constant level of ten. Period 2004 gives 65.4052 Hz. [LSDj comparison](mix-dmg.json)

![Switching output profiles on a single pulse](screens/amps.png)

A second experiment uses the [PSG Cabal Game Boy comparison](https://psgcabal.github.io/gbsoundcomparison/). Four plots there show the low C at half duty with volume A8 on LSDj 4.9.5. The DMG-CPU-06 has a backlight modification. Only the single-cycle PNG plots enter this test. It uses no recordings from that site.

The [measurement code](../tests/reference/analog.py) follows the center of the blue trace in each column of the 337 × 143 plots. Subtracting opposite half-cycles cancels the vertical offset. Excluding six pixels by each edge leaves 156 points. The test averages 36 cycles of the real firmware engine and adjusts a single gain for each comparison. The numbers are the RMS of the difference divided by the RMS of the measured shape. Lower is closer. They say nothing about absolute volume, stereo separation or distortion on other notes.

<!-- begin analog -->
| Measured unit | Use | DMG setting | Pocket setting | Color setting |
| --- | ---: | ---: | ---: | ---: |
| [DMG-CPU-06](https://psgcabal.github.io/gbsoundcomparison/aquellexws/img/wf_dmg.png) | calibration | 2.224% | 75.691% | 99.368% |
| [MGB-LCPU-02](https://psgcabal.github.io/gbsoundcomparison/aquellexws/img/wf_pocket.png) | calibration | 73.677% | 2.351% | 69.439% |
| [CGB-CPU-03](https://psgcabal.github.io/gbsoundcomparison/aquellexws/img/wf_gbc.png) | calibration | 99.154% | 69.780% | 3.786% |
| [CGB-CPU-02](https://psgcabal.github.io/gbsoundcomparison/aquellexws/img/wf_cgb%5B02%5D.png) | additional comparison | 99.307% | 61.288% | 43.913% |
<!-- end analog -->

DMG retains the original single high-pass stage at about 28 Hz. Pocket and Color approximate the bass response of the calibration units with two stages at 35 and 75 Hz, and 85 and 145 Hz respectively. The extra CGB-CPU-02 comparison shows why **Color is specific to one revision**. Its 43.9% residual is much larger than the calibration errors. These are useful timbre choices, with no claim to reproduce the complete analog circuitry. [Plot sources and hashes](analog.json) · [Game Boy amplifier circuits](https://www.righto.com/2020/06/reverse-engineering-and-comparing-two.html)

## Genuine tracker tests

The reference executable SHA-256 is `511467aef585d531a0cdb53bbc53f17f15c5ce8297d1ea39aa184f78ed0e5251`. [The harness](../tests/reference/bench.py) boots SameBoy 1.0.5 with its replacement boot programs in DMG-B and CGB-E modes, at 44.1 kHz with the accurate high-pass option. It uses button presses to create a project and enter the four lanes. A checkpoint then lets the tests change only the project data for each exercise. Register observations come from [the emulator's memory-write callback](../tests/reference/sameboy.c). The harness fixes the emulator’s startup random seed for repeatability. The firmware has no dependency on the reference executable or emulator.

The following are measurements per model unless stated otherwise. A match in a register test concerns the selected values, independent of analog output. The links give the raw observations and the test scripts name the cases and tolerances.

| Check | Observation | DMG | CGB |
| --- | --- | --- | --- |
| Phrase screen | All 411 note fields matched on the tracker’s own display. Includes both noise widths, negative octaves and the extended top note. | [Data](labels-dmg.json) | [Data](labels-cgb.json) |
| Pitch and noise scale | 97 PU1, 97 PU2, 97 WAV and 120 noise values. All 411 matched. | [Data](measurements-dmg.json) | [Data](measurements-cgb.json) |
| T command | Every tempo 40–295 BPM. All 30,089 DMG and 29,850 CGB single-tick intervals agreed on the interrupt grid. Raw differences reached 4 and 3 audio samples respectively. | [Data](clock-dmg.json) | [Data](clock-cgb.json) |
| Saved tempo | Startup from all 256 Project tempos, then 12 extended checks. 46,888 DMG and 46,651 CGB intervals matched on the grid. The largest timestamp differences were 5 and 3 samples. | [Data](startup-dmg.json) | [Data](startup-cgb.json) |
| Multiple attacks | [Simultaneous notes](#timing-the-first-chord) with and without commands. The same test also checks 192 repetitions at fast and normal grooves. | [Data](attacks-dmg.json) | [Data](attacks-cgb.json) |
| Trigger intervals | Measure CPU cycles and output samples separately on the first chord. Includes every P and V argument on all three pitched channels. | [Data](spacing-dmg.json) | [Data](spacing-cgb.json) |
| Pulse width | W00–WFF on PU1 and PU2 with all four patch widths, on new and held notes. [Hear the four settings from the keys](Playing.md#choose-a-pulse-width). | [Data](widths-dmg.json) | [Data](widths-cgb.json) |
| Transpose | 4,235 comparisons. All signed chain shifts at three pitches on PU1, PU2 and WAV, all defined noise destinations including a suppressed note, seven project shifts and the instrument switch. | [Data](transpose-dmg.json) | [Data](transpose-cgb.json) |
| Pulse | 1,682 cases, 47,320 observations. Every F argument on both voices, all 256 PU1 S settings, three-stage envelopes, retrigger speed, replacement, saturation and silence. | [Data](pulse-dmg.json) | [Data](pulse-cgb.json) |
| Pitch motion | P in four modes, V at six shapes in FAST and TICK, tuning and resync peak frequency. The comparison includes excursions beyond the normal keyboard range. | [Data](expressions-dmg.json) | [Data](expressions-cgb.json) |
| Extended bends | 1,728 cases. 112,752 timer values on PU1, PU2 and WAV, including the upper fractional step and the low plateau in DRUM. WAV priming is checked separately. | [Data](bends-dmg.json) | [Data](bends-cgb.json) |
| Hardware gate | 390 cases. Each available length on pulse and noise, once and repeated, at 128 BPM. All 564 on/off transitions after the first trigger were within one sample on both models. | [Data](gates-dmg.json) | [Data](gates-cgb.json) |
| Stable amplitude | 1,536 settings. All 256 first-stage envelopes and all 256 E commands on each pulse and on noise through three successive strikes. All 18,837 DMG and 18,666 CGB stable levels matched, within 6 and 4 samples respectively. | [Data](levels-dmg.json) | [Data](levels-cgb.json) |
| E with length | 975 settings. Simultaneous E and note, later E, repeated E and recovery after K. The worst differences in gate edges were 26 DMG and 13 CGB samples, both with K. | [Data](strobe-dmg.json) | [Data](strobe-cgb.json) |
| PU1 sweep | 1,024 cases. Each NR10 setting at four pitches and all S commands at two pitches. The sustained timer changes and shutdowns matched within one sample, with the short exceptions below. | [Data](sweeps-dmg.json) | [Data](sweeps-cgb.json) |
| L slides | 385 cases across FAST, TICK, STEP and DRUM. 19,232 timer values matched. | [Data](glides-dmg.json) | [Data](glides-cgb.json) |
| Sequencing | 84 cases, 3,036 ticks. Delays, cuts, hops, panning, master levels, groove changes and independently looping table columns and envelopes. | [Data](sequences-dmg.json) | [Data](sequences-cgb.json) |
| Noise | 648 cases, 10,880 ticks of relative shape, boundaries, bends, vibrato, chord changes and L. Includes short-mode trigger decisions. | [Data](noise-dmg.json) | [Data](noise-cgb.json) |
| WAV playback | 320 settings, 10,240 frame positions. MAN, ONCE, LOOP, PONG, F and W. | [Data](wave-steps-dmg.json) | [Data](wave-steps-cgb.json) |
| KIT | 1,220 standard settings. 16,836 transfers, matched in count and timer values within two samples. All 8,448 mixer sums matched. See the extra boundary cases below. | [Data](kit-dmg.json) | [Data](kit-cgb.json) |
| SYNTH | 133,152 matching four-bit sample values including oscillator and filter combinations, phase, distortion, user waves, 128 generated banks and 64 extreme banks. The filter subtotal is counted once. | [Data](synth-dmg.json) | [Data](synth-cgb.json) |
| Fresh SRAM | [One downloadable save](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test.sav) cold-booted with all 32,768 working bytes intact and 104 matching pitch and noise settings. On a second save the tracker’s own LOAD menu retrieved five songs. | [Data](save-boot-dmg.json) | [Data](save-boot-cgb.json) |
| Save and load | One real saved project and one Nibble export. The only difference across the 32 KiB comparison was the working-copy flag at 0x3FC1. | [Data](exchange-dmg.json) | [Data](exchange-cgb.json) |

### Gate timing and the pitch limits

The [gate harness](../tests/reference/gate_test.py) samples NR52 after each audio frame, separately from the playback capture. Starts are aligned once per run. When length is enabled for the first time in a particular phase of the divider, the Game Boy can decrement the length counter immediately. At length 01 that can reload 63. In a single-channel PU1 start the resulting sound lasted 10,824 samples in both the DMG reference and Nibble. Starting on CGB gave a short gate. GLO row 4 K4 changes this initial phase. The firmware staggers simultaneous triggers. With all four lanes starting on a plain row, the tracker triggered WAV, PU1, PU2 and NOI at offsets of 0, 27, 52 and 74 samples on DMG and 0, 13, 26 and 37 on CGB. The command-dependent offsets are estimates. A very short gate can still cross a different divider edge in a busy song. The standalone chip calibration uses the midpoint of a 256 Hz interval for a trigger with unknown phase.

#### PU1 sweep and length

On a PU1 note with S, the tracker triggers the patch and then triggers it again with the new sweep setting. For a first patch envelope ending in 0, the two NR14 writes are 356 CPU machine cycles apart. That is 1,424 Game Boy clocks on DMG-B or 712 on CGB-E, about 15 or 7½ output samples. For any other low digit, even 8, this interval increases to 406 machine cycles or 1,624 and 812 clocks. The [first-chord test](#timing-the-first-chord) runs all 256 patch values. The gate can close between them. Nibble schedules both triggers and allows a later S to change the previous setting even after a rising sweep overflowed.

- **Attack and shutdown.** The [8,200-sample test](../tests/reference/sweep_test.py) checks the first 24 samples of every attack, including the gap. Each reading is the PU1 period while the gate is open or zero when closed. The comparison of subsequent changes counts a special case separately. SameBoy sometimes shows the last pitch for one sample just before overflow mutes the channel. Nibble performs both overflow tests together. The first table includes those exceptions in the last column. A rising sweep with shift zero can mute the voice without writing a new pitch.
- **Changing an active patch.** The [command test](../tests/reference/sweep_change_test.py) covers 128 starting settings × 256 S commands on fresh notes, then a sequence of 16 changes from each starting setting on a single note. It checks both register values, the period or silence two samples after the initial trigger and the state 20 samples after the command. The worst Δ columns give the largest timing differences in samples. In a separate group of ten attacks, we timed every write to NR10 through NR14 and compared the first 24 period readings again. The [DMG-B circuit simulation](../tests/gates/dmg-sweep.json), SameBoy DMG-B and Nibble agree on all 240 readings. The CGB-E run has differences at samples 6–8 around the second trigger. Each affected sample appears in the results.
- **Tempo and divider phase.** The [tempo test](../tests/reference/tempo_gate_test.py) boots the same save 256 times per model, changing only the tempo byte. It measures the gap to a divider edge in 2,097,152 Hz clocks. In an independent pass, button presses set each tempo from 40 to 295 BPM on the tracker's Project page. After one initial alignment per run, the test follows a length of 40 on PU1, PU2 and NOI and a downward PU1 sweep. At 60–63 BPM on DMG-B a pitch change can land before the tracker restores the initial timer. Both writes count. The boot and directory columns use these clocks. All other timing errors below use 44.1 kHz samples.

The exported Pulse Sweep save uses ten blocks. As a control, the test splits the first block in two, fixes the links and leaves the 32 KiB working song unchanged. On each layout a button-driven LOAD restores a deliberately altered note from slot 00. The test then checks the extra block at one tempo in each of 20 divider groups. Directory shift is the largest change in the first divider edge between the two layouts. It can move even when the working song is identical.

<!-- begin sweep-clock -->
| Chip | Attacks | Matching samples | Later edges | Worst Δ | One-sample exceptions |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 1,024 | 24,576 | 6,892 | 1 | 32 |
| CGB-E | 1,024 | 24,576 | 6,861 | 1 | 29 |

| Chip | Note + S | Worst Δ | Held S | Worst Δ | Timed writes | Early sample differences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 32,768 | 1 | 2,048 | 7 | 100 | 0 |
| CGB-E | 32,768 | 1 | 2,048 | 3 | 100 | 11 |

| Chip | Boot error, clocks | Directory shift, clocks | Gate endings | Worst Δ | Timer changes | Worst Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 4 | 34 | 768 | 2 | 4,892 | 2 |
| CGB-E | 4 | 16 | 768 | 2 | 4,976 | 2 |
<!-- end sweep-clock -->

[DMG-B commands](sweep-change-dmg.json) · [CGB-E commands](sweep-change-cgb.json) · [DMG-B tempos](tempo-gates-dmg.json) · [CGB-E tempos](tempo-gates-cgb.json) · [Listen to an S sequence](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#pulse-sweep)

#### Pitch limits

The [transpose tests](../tests/reference/transpose_test.py) change the global setting with buttons on the real Project page. The tracker adds the phrase code, chain shift and project shift in a signed byte. For pulse and wave it moves the resulting note in octaves until it is in the extended range 1–108. This is independent of how a table transpose or a pitch bend goes out of bounds. Noise follows the chain shift alone. Nibble keeps extreme noise transpositions on a bounded scale. Values outside the 120 defined positions and rest are excluded from the noise transpose comparison.

[Long bends](../tests/reference/bend_test.py) are compared through the low plateau and upper register wrap, including the final fractional step. The command is allowed to carry on through these boundaries. This exercise includes 100 successive FAST and DRUM updates, 60 TICK values and one STEP per pitch and argument. Each WAV attack has a short priming write to timer value 0x7E0 which is checked before comparing the musical pitch.

### Repeated notes and envelopes

The [level test](../tests/reference/levels_test.py) observes channel volume after each sample, including on the second and third strikes. A hardware update can briefly expose an intermediate volume between two register writes. The comparisons retain steps longer than four samples and count discarded transitions in the reports. Each take is aligned once. The tracker updates software envelopes before the note tick on a shared interrupt. Doing that in the other order made the second attack about 103 samples too short in a repeated C2 pulse.

In the [length and E test](../tests/reference/strobe_test.py), a gated pulse or noise note with an E command retriggers. E can also start another gated note after the first gate expires. K sets volume to zero while the duty counter or shift register can keep moving. E can restore it. The model keeps the counters running. It does not reproduce every intermediate volume written during K. This accounts for the largest discrepancies in that test.

A pulse trigger reloads the timer within a duty step and keeps the duty counter. [Pan Docs](https://github.com/gbdev/pandocs/blob/master/src/Audio_details.md) describes that distinction. Nibble counts [timer clocks](https://github.com/gbdev/pandocs/blob/master/src/Audio_Registers.md) at 1,048,576 Hz for pulses and 2,097,152 Hz for waves. The new register value takes effect at the next timer overflow. At very high frequencies it averages inaudible pulse harmonics and approximates the wave using its lowest partials. It groups most writes into output samples. Timed pulse arpeggios can also latch a pitch between two writes inside a sample. A long series of cuts, retriggers and mid-period bends can still move the duty counter relative to the reference. The sustained single tones allow one fixed delay. The unshifted solo numbers show how phase accumulates across an entire song.

### The first sound from each channel

[Pan Docs](https://github.com/gbdev/pandocs/blob/master/src/Audio_details.md#pulse-channels-ch1-ch2) describes an easy-to-miss difference between a pulse's first note and a retrigger. The duty counter starts at step zero, but the digital output stays low until the first timer clock. The DMG model latches the duty bit at that clock. A change of amplitude can affect the current step immediately.

The first connection of a DAC to the mixer can also be audible. The [onset tests](../tests/reference/onset_test.py) start a new emulator eight times per model. A fresh startup avoids inheriting the previous test's output capacitor charge. Each test boots with the exported SRAM, sets a single sound in working memory and presses Start. The harness averages samples 8–19 and 45–57 from the trigger, inclusive. The eight inputs cover all four pulse widths, three constant wave levels and one slow noise setting.

A second test starts another voice first, then brings in a pulse or noise one, two or three rows later. We mute the first voice at the mixer and compare 3,071 samples starting one sample after the new trigger. The level comparison uses the absolute difference in dB. Spectrum and raw waveform correlations use no delay correction. Start error is the difference in interval between the two triggers. Positive values mean Nibble was later. [DMG-B data](onset-dmg.json) · [CGB-E data](onset-cgb.json)

<!-- begin onsets -->
| Chip | Later voice | Runs | Mean abs dB | Worst abs dB | Spectrum | Raw | Start error, samples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Pulse | 224 | 0.0239 | 0.0651 | 0.99991 | 0.6429 | -2 to +6 |
| DMG-B | Noise | 60 | 0.0420 | 0.1385 | 0.99820 | 0.6306 | -2 to +9 |
| CGB-E | Pulse | 224 | 0.0226 | 0.0449 | 0.99992 | 0.6890 | -2 to +3 |
| CGB-E | Noise | 60 | 0.0373 | 0.1567 | 0.99827 | 0.6761 | -2 to +4 |

In the cold start on PU1 at 50% duty, the later window measured **3 / 0** on DMG-B and **3,324 / 3,319** on CGB-E. Pairs are LSDj / Nibble, in signed 16-bit PCM units. The largest difference between window means across all 16 cold starts was **44.51**.
<!-- end onsets -->

In the internal clock modes the firmware models one DAC connection per lane at playback start or when it first joins. The DMG startup assumes the mixer retained the charge of a single voice. The Color model connects before the first digital transition. A warm restart, a different output circuit or manual changes to routing can produce a different transient. Direct key presses and the EXACT timer skip this extra power-up step. The stereo mixer shares its initial charge. The mono taps stay independent.

### Timing the first chord

The tracker writes WAV, PU1, PU2 and NOI in order. They can sound like a single chord even though each starts at a different time. The [test](../tests/reference/spacing_test.py) measures the first 208 output samples, about 4.7 ms, from the initial trigger. It counts later triggers relative to the first one. S and a gated E can generate a second write to the same voice. The first trigger lines up by construction and earns no points.

**Two clocks.** A Game Boy CPU machine cycle lasts 1 / 1,048,576 second on DMG-B. LSDj runs twice as fast on CGB-E. The [bus observer](../tests/reference/sameboy.c) combines an audio timestamp with the finer 2 MHz clock phase at each write. The [firmware probe](../tests/reference/nibble.c) sees only the input settings. It reports the scheduled time in machine cycles, then checks when the voice actually switches inside the renderer. Selecting the nearest 44.1 kHz sample can give a one-sample difference even with exact cycle counts. Mean and maximum are absolute errors in audio samples.

**Interrupts.** An interrupt between two writes can shift a note by hundreds of machine cycles. The [scheduler](../fm1/writes.h) accounts for command setup, moving envelopes, pitch changes and the time until the next interrupt. The boundary run varies the work on three channels to put the last write on either side of that interrupt. In the bend test a fractional pitch uses the two adjacent timer values. Crossing the low byte costs an extra two cycles in the measured DMG cases.

<!-- begin spacing -->
| Model | Test | Starts | Exact cycles | Within one sample | Mean error | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | S27 | 256 | 512 / 512 | 512 / 512 | 0.170 | 1 |
| DMG-B | E70–E7F | 192 | 288 / 288 | 288 / 288 | 0.337 | 1 |
| DMG-B | Command pairs | 90 | 92 / 92 | 92 / 92 | 0.272 | 1 |
| DMG-B | WAV pitch | 97 | 291 / 291 | 291 / 291 | 0.247 | 1 |
| DMG-B | Interrupt boundary | 1,176 | 3,528 / 3,528 | 3,528 / 3,528 | 0.281 | 1 |
| DMG-B | V00–VFF | 768 | 2,304 / 2,304 | 2,304 / 2,304 | 0.355 | 1 |
| DMG-B | P across 97 pitches | 2,910 | 8,730 / 8,730 | 8,730 / 8,730 | 0.349 | 1 |
| DMG-B | P00–PFF | 1,536 | 4,608 / 4,608 | 4,608 / 4,608 | 0.349 | 1 |
| CGB-E | S27 | 256 | 512 / 512 | 512 / 512 | 0.305 | 1 |
| CGB-E | E70–E7F | 192 | 288 / 288 | 288 / 288 | 0.257 | 1 |
| CGB-E | Command pairs | 90 | 92 / 92 | 92 / 92 | 0.293 | 1 |
| CGB-E | WAV pitch | 97 | 291 / 291 | 291 / 291 | 0.357 | 1 |
| CGB-E | Interrupt boundary | 1,176 | 3,251 / 3,528 | 3,528 / 3,528 | 0.260 | 1 |
| CGB-E | V00–VFF | 768 | 2,304 / 2,304 | 2,304 / 2,304 | 0.238 | 1 |
| CGB-E | P across 97 pitches | 2,910 | 8,730 / 8,730 | 8,730 / 8,730 | 0.285 | 1 |
| CGB-E | P00–PFF | 1,536 | 4,608 / 4,608 | 4,608 / 4,608 | 0.284 | 1 |

The next runs vary several notes, commands, patch envelopes and lengths together. The regression run includes cases that exposed earlier errors. The last seed on each model was reserved for evaluation.

| Model | Test | Starts | Exact cycles | Within one sample | Mean error | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Mixed | 320 | 1,029 / 1,029 | 1,029 / 1,029 | 0.257 | 1 |
| DMG-B | Development | 1,024 | 3,360 / 3,406 | 3,391 / 3,406 | 0.299 | 4 |
| DMG-B | Regression | 1,024 | 3,333 / 3,393 | 3,371 / 3,393 | 0.281 | 3 |
| DMG-B | Held back | 1,024 | 3,373 / 3,433 | 3,411 / 3,433 | 0.278 | 3 |
| CGB-E | Mixed | 320 | 948 / 1,029 | 1,029 / 1,029 | 0.242 | 1 |
| CGB-E | Development | 1,024 | 3,087 / 3,406 | 3,406 / 3,406 | 0.241 | 1 |
| CGB-E | Regression | 1,024 | 3,068 / 3,393 | 3,393 / 3,393 | 0.237 | 1 |
| CGB-E | Held back | 1,024 | 3,143 / 3,433 | 3,433 / 3,433 | 0.244 | 1 |

A separate check varies which of the four channels actually start. These numbers are the largest errors in samples for each group.

| Model | 15 plain combinations | 48 single commands | 44 combinations of commands |
| --- | ---: | ---: | ---: |
| DMG-B | 0 | 1 | 1 |
| CGB-E | 1 | 1 | 1 |
<!-- end spacing -->

[DMG-B timing](spacing-dmg.json) · [CGB-E timing](spacing-cgb.json) · [DMG-B attacks](attacks-dmg.json) · [CGB-E attacks](attacks-cgb.json)

These tests start playback at 128 BPM with fixed initial conditions. A complete phrase can have earlier notes still playing, different video timing and additional work in the interrupts. The longer test below measures those cases separately.

### Timing with several tracks playing

The [four-track test](../tests/reference/busy_test.py) runs 400 phrases on each model with all four channels active. They cover five tempos between 95 and 154 BPM, five groove lengths, arpeggios, bends, vibrato, duty changes, short gates and repeated noise attacks. The two random seeds were held back while developing the scheduler. The seeds, input digests and results are recorded for [DMG-B](activity-dmg.json) and [CGB-E](activity-cgb.json).

Nibble models the order of the tracker writes. The wave channel goes first. PU1, PU2 and noise can follow at different times depending on the other notes and commands on that row. A pulse can even start a few samples before the nominal tick when a later row skips the wave. Its duty counter can be corrected for that time, but a sample already sent to the output cannot be replaced. A detuned note starts at the unadjusted timer value before the tracker writes its fine adjustment.

A hardware length can end the sound while the software envelope is still running. Those later volume writes still take time. Nibble accounts for them before the next attack. It also holds the first envelope step when a new note starts after the current interrupt.

The first table counts rows with a pulse or noise trigger. An E command with a hardware length can generate two triggers, in which case the last one counts. Times are absolute errors in samples at 44.1 kHz relative to the first trigger of each phrase. WAV is included in the listening test. Its register priming sequence is excluded from the timing totals.

<!-- begin activity -->
| Model | Trigger rows | Mean error | Median | 95th percentile | Maximum | Within 2 samples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 10,328 | 0.698 | 1 | 2 | 29 | 97.08% |
| CGB-E | 10,328 | 0.386 | 0 | 1 | 7 | 99.73% |

The same phrases were recorded one solo at a time. Every row stays in place when measuring these unshifted correlations. The minimum is the lowest whole-phrase result for that solo.

| Model | Solo | Phrases | Mean waveform | Minimum | Spectrum | Mean absolute dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | PU1 | 94 | 0.763847 | -0.537077 | 0.995548 | 0.037362 |
| DMG-B | PU2 | 105 | 0.783715 | -0.166924 | 0.997566 | 0.04692 |
| DMG-B | WAV | 105 | 0.886724 | 0.495314 | 0.999307 | 0.029493 |
| DMG-B | NOI | 96 | 0.674011 | 0.231235 | 0.996284 | 0.079992 |
| CGB-E | PU1 | 94 | 0.784119 | 0.037906 | 0.996746 | 0.034554 |
| CGB-E | PU2 | 105 | 0.886592 | 0.140835 | 0.999036 | 0.030076 |
| CGB-E | WAV | 105 | 0.941792 | 0.755097 | 0.999668 | 0.02246 |
| CGB-E | NOI | 96 | 0.725311 | 0.238523 | 0.9968 | 0.051559 |

A separate test starts a single voice at seven pitches and five fine settings. It then repeats each combination with C37, V34 and P02. All 630 timer values checked per model matched. The last two columns measure absolute error in samples for the first update after the starting pitch.

| Model | Channel | Signals | Mean waveform | Spectrum | Mean time error | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | PU1 | 140 | 0.876185 | 0.999615 | 1.81429 | 4 |
| DMG-B | PU2 | 140 | 0.878497 | 0.999646 | 1.43571 | 3 |
| DMG-B | WAV | 140 | 0.985136 | 0.999426 | 1.50714 | 5 |
| CGB-E | PU1 | 140 | 0.85981 | 0.999884 | 0.98571 | 2 |
| CGB-E | PU2 | 140 | 0.86979 | 0.999888 | 0.86429 | 2 |
| CGB-E | WAV | 140 | 0.996045 | 0.999979 | 0.62857 | 3 |
<!-- end activity -->

The earlier scheduler, FM-1 build `D5936659`, averaged 6.49 samples of error on DMG and 2.64 on Color on these same phrases. The more accurate timing improved the unshifted pulse and noise comparisons. There was a small cost in noise level accuracy. The older mean absolute noise level errors were 0.108 dB on DMG and 0.066 dB on Color.

The audio score uses the left output of a selected solo from each phrase. We trim the last 459 frames of the nominal phrase to avoid counting the loop boundary. The spectrum uses 1,024-sample Hann windows, a hop of 512 samples and DC removal in each window. A low or negative waveform score is possible when a small time difference changes the duty position or noise sequence. The spectral and level measurements provide context for these cases. Both tests use the same C synthesis code as the FM-1. Only the test executable logs internal trigger offsets.

### Chance, repeats and tied notes

The [B and Z tests](../tests/reference/chance_test.py) play matched settings on genuine LSDj and the C engine. A phrase test rotates values through all four tracks and measures trigger writes, pitch and noise shape. A table test detects jumps from an octave change in the pitch timer register. A separate kit test identifies the two hits from the tracker's own wave writes in memory. It retains counts only. [DMG-B results](chance-dmg.json) · [CGB-E results](chance-cgb.json)

Each phrase digit gives a chance out of 15. On synth tracks, either success plays the note. At `B88` the chance of missing both is 7/15 × 7/15, so the note plays about 78.2% of the time. On KIT each success applies to one side. In a table, the first digit gives the chance out of 16 and the second chooses a row. The numbers compare observed rates to these rules. Nibble uses its own random sequence.

<!-- begin chance -->
| Event | Trials each | Rule | LSDj DMG-B | LSDj CGB-E | Nibble |
| --- | ---: | ---: | ---: | ---: | ---: |
| Note B00 | 2,240 | 0.00% | 0.00% | 0.00% | 0.00% |
| Note B80 | 2,240 | 53.33% | 53.12% | 53.30% | 53.79% |
| Note B08 | 2,240 | 53.33% | 53.21% | 53.39% | 53.79% |
| Note B88 | 2,240 | 78.22% | 78.17% | 77.90% | 78.93% |
| Note BF0 | 2,240 | 100.00% | 100.00% | 100.00% | 100.00% |
| Note B0F | 2,240 | 100.00% | 100.00% | 100.00% | 100.00% |
| Kit B88 · Silent | 1,792 | 21.78% | 22.32% | 22.15% | 22.38% |
| Kit B88 · Left only | 1,792 | 24.89% | 24.22% | 25.06% | 25.06% |
| Kit B88 · Right only | 1,792 | 24.89% | 24.39% | 23.72% | 24.39% |
| Kit B88 · Both hits | 1,792 | 28.44% | 29.07% | 29.07% | 28.18% |
| Table B02 | 1,792 | 0.00% | 0.00% | 0.00% | 0.00% |
| Table B82 | 1,792 | 50.00% | 49.44% | 49.05% | 48.83% |
| Table BF2 | 1,792 | 93.75% | 92.97% | 94.03% | 93.75% |

The last two columns below give the largest absolute difference from the predicted event rate over 80 phrase settings. The pattern and tick counts cover deterministic commands. All those tick comparisons passed.

| Chip | Patterns | Ticks | Note decisions | LSDj error | Nibble error |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 491 | 35,692 | 179,200 | 1.23% | 3.21% |
| CGB-E | 491 | 35,692 | 179,200 | 1.36% | 3.21% |
<!-- end chance -->

The repeat test changes one or both digits with `Z` and reads the left and right levels from NR50. For example, `M12` followed by `Z22` uses all nine combinations of 1–3 on the left and 2–4 on the right. `Z00` after a delay, chance or glide affects the note on the same row. The deterministic tests check these commands across ties, skipped notes and phrase boundaries. They also cover jumps landing on another jump, which play the destination row without jumping a second time.

The [USB playback test](usb.json) sends a two-pass project to an emulated FM-1, reboots and presses PLAY twice. It compares 84,480 samples per track per pass against the C engine. It requires different takes on the two presses and exact agreement between the board and C for each one. This checks the compiler, transport and USB stream in both timer modes. It does not compare individual random draws with the tracker.

### Pulse arpeggios

In `C35`, a pulse cycles through the root, three semitones above and five semitones above. A pitch change only takes effect when the current timer expires. The tracker writes its low and high bits separately. On both pulse channels the two writes in our 64-row exercise were 44 CPU clocks apart. At 44.1 kHz that is 0.463 samples on DMG and 0.231 on Color. If the counter expires in that gap, the next step can use the new low bits with the previous high bits.

The [engine](../fm1/engine.c) estimates the write time from other notes, commands, fine tuning and envelope changes on the same tick. The [pulse timer](../fm1/tone.c) keeps a fraction of a sample and accounts for the two writes when both divisors are at least 24. That range limits each normal timer to one overflow per sample. Higher pitches use a single transition. A phase difference can last across subsequent triggers.

The [test](../tests/reference/arp_test.py) uses 384 previously unseen 16-row patterns on each model at 103, 125 and 157 BPM. It varies duty, pitch, groove, fine tuning and the other tracks. A separate random sequence supplies the 96 patterns with an R command on the other pulse. All tracks run while the mixer solos the arpeggiated channel. [DMG-B results](arpeggios-dmg.json) · [CGB-E results](arpeggios-cgb.json)

The pitch count includes every active tick, checked after both writes settle. The timing figures cover the high-register writes between attacks. Errors are in samples at 44.1 kHz, relative to the first trigger. There is no further alignment.

<!-- begin arpeggios -->
| Model | Pitch values | Updates | Within 2 samples | Mean absolute error | 95th percentile | Worst |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 31,989 / 31,989 | 30,678 | 27,856 | 1.550 | 5 | 39 |
| CGB-E | 31,989 / 31,989 | 30,678 | 30,118 | 0.574 | 2 | 13 |

The audio covers the attacks as well as the intervening pitch changes. The two pulse rows pool the four groups by output channel. The worst waveform score is the lowest unshifted correlation of any phrase.

| Model | Accompaniment | Phrases | Mean waveform | Worst waveform | Spectrum | Mean absolute dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Pulse alone | 96 | 0.64938 | -0.05331 | 0.99414 | 0.0839 |
| DMG-B | Plain notes | 96 | 0.56285 | -0.56852 | 0.99207 | 0.2574 |
| DMG-B | Mixed commands | 96 | 0.46818 | -0.33107 | 0.99207 | 0.1997 |
| DMG-B | Other pulse repeats | 96 | 0.59539 | 0.00056 | 0.99021 | 0.3323 |
| DMG-B | All PU1 | 192 | 0.57249 | -0.23952 | 0.99173 | 0.2251 |
| DMG-B | All PU2 | 192 | 0.56541 | -0.56852 | 0.99252 | 0.2115 |
| CGB-E | Pulse alone | 96 | 0.72826 | -0.07441 | 0.99641 | 0.0291 |
| CGB-E | Plain notes | 96 | 0.68627 | -0.23669 | 0.99678 | 0.0340 |
| CGB-E | Mixed commands | 96 | 0.67835 | -0.07727 | 0.99683 | 0.0309 |
| CGB-E | Other pulse repeats | 96 | 0.76037 | 0.18585 | 0.99577 | 0.0536 |
| CGB-E | All PU1 | 192 | 0.70915 | -0.07441 | 0.99631 | 0.0378 |
| CGB-E | All PU2 | 192 | 0.71747 | -0.23669 | 0.99658 | 0.0360 |
<!-- end arpeggios -->

A negative score can occur when a sustained square wave is out of phase. Even the same pitch, level and spectrum leave that possibility open. The phase matters when pulse channels play in unison or another sound is mixed in.

### Pitch changes in time

The [timed pitch test](../tests/reference/pulse_audio.py) compares 576 recordings on each model, including a second set of notes and command values chosen with a fixed random seed. C changes chord steps, V adds vibrato, P bends and R8x restarts the divider. Mixed triggers repeat one constant pulse while other tracks write their registers. These tracks are muted at the output only. This lets us hear when activity on another lane changes the pulse timing.

For P and V, the test also looks halfway through each of the first 64 fast updates. All 18,944 timer readings per chip matched. This caught a failure in an earlier build that advanced the vibrato one update too soon. In the corrected DMG and CGB profiles, a FAST V command starts with an unmodulated note and writes LFO phase zero at the first update.

Read pairs as DMG / CGB. Each entry is an average across recordings. **At trigger** is raw waveform correlation from the initial register write. **Fixed lag** moves the tracker recording forward by exactly one sample for every case. **Spectrum** uses unshifted magnitudes. Individual test tones run for 16,384 samples and mixed triggers for 38,600. [DMG cases](pulse-audio-dmg.json) · [CGB cases](pulse-audio-cgb.json)

<!-- begin pitch -->
| Signal | Runs per chip | At trigger | Fixed lag | Spectrum |
| --- | ---: | ---: | ---: | ---: |
| Pulse C | 72 | 0.8425 / 0.8480 | 0.8851 / 0.9177 | 0.9993 / 0.9996 |
| Pulse V | 72 | 0.8863 / 0.9063 | 0.9647 / 0.9804 | 0.9997 / 0.9999 |
| Pulse P | 72 | 0.9008 / 0.8693 | 0.9844 / 0.9792 | 0.9999 / 1.0000 |
| Pulse R8x | 24 | 0.9884 / 0.9875 | 0.9357 / 0.9392 | 0.9998 / 1.0000 |
| WAV C | 36 | 0.9780 / 0.9940 | 0.9630 / 0.9829 | 0.9997 / 1.0000 |
| WAV V | 36 | 0.9898 / 0.9974 | 0.9836 / 0.9928 | 0.9997 / 1.0000 |
| WAV P | 36 | 0.9727 / 0.9864 | 0.9805 / 0.9937 | 0.9997 / 1.0000 |
| WAV R8x | 12 | 0.9878 / 0.9971 | 0.9741 / 0.9915 | 0.9998 / 0.9999 |
| Extra pulse C | 40 | 0.6712 / 0.6556 | 0.7636 / 0.8462 | 0.9995 / 0.9997 |
| Extra pulse V | 40 | 0.8070 / 0.7790 | 0.9003 / 0.8976 | 0.9978 / 0.9985 |
| Extra pulse P | 40 | 0.7487 / 0.7146 | 0.9102 / 0.9004 | 0.9994 / 0.9996 |
| Extra pulse R8x | 40 | 0.9834 / 0.9868 | 0.8660 / 0.8694 | 0.9997 / 1.0000 |
| Mixed triggers | 56 | 0.7676 / 0.8332 | 0.7901 / 0.8945 | 0.9986 / 0.9995 |
<!-- end pitch -->

### Retriggering a live oscillator

[Pulse restart](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#pulse-restart) plays A♯2 with R80. Listen to the same row on both chips. The low pulse peaks at about 90 Hz on DMG and 134 Hz on Color. [Wave restart](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#wave-restart) plays A2 with R84. Here the strongest component changes from 215 Hz to 143 Hz. [Start timing](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#start-timing) makes a difference audible even between two runs of LSDj alone. Compare A with B, then choose **Wait 6 frames**. Only the time before Play changes. Each pair starts at the first note.

![The two versions of the B3 triangle with immediate Play](screens/restart.png)

**What changes in the oscillator.** R80–R8E request another trigger every 1–15 fast interrupts (4,194,304 / 11,704 Hz). R8F lets the timer run freely. A retrigger reloads the pulse timer and usually preserves the duty position. CGB-E can add a duty step at low pitches. The noise register can restart on a different phase of its divider. On DMG a trigger one wave clock before a RAM read can replace part of wave RAM. The synth changes a private playback copy. A frame load replaces it. The saved 32 samples stay untouched. See the NR14 and NR34 handling in [SameBoy 1.0.5](https://github.com/LIJI32/SameBoy/blob/v1.0.5/Core/apu.c), [Game Boy audio details](https://github.com/gbdev/pandocs/blob/master/src/Audio_details.md) and [the focused boundary tests](../tests/engine_test.c). This models two chip revisions in emulation. Real units may differ.

**Calibration.** The [timing probe](../tests/reference/resync_timing.py) measures isolated register writes at 128 BPM on [DMG-B](resync-timing-dmg.json) and [CGB-E](resync-timing-cgb.json). The 107 and 16 timing profiles respectively include both pulse channels, eight noise groups and 97 or six wave groups. The firmware stores 156,087 signed offsets, each at four CPU clocks of resolution. For each rate the first 384 interrupts supply a repeating timing pattern. The sequencer generates the sounds independently. Nibble has no model for the exact work the cartridge CPU did before Play or the time spent drawing a particular screen. A stationary tempo does not guarantee identical timing.

**Tests.** The [audio harness](../tests/reference/resync_test.py) covers all 16 commands at the calibration tempo and seven of them at 96, 125, 152, 171, 196 and 240 BPM (**Other**). The 128 BPM group shares timing with the calibration, so the other tempos give a separate check. The [DMG](resync-dmg.json) and [Color](resync-cgb.json) reports list every input, including quiet results. Times count 44,100 Hz samples from the first hardware trigger. Positive and negative timing errors both count toward the mean absolute error. Boundary tests follow a note into ties, rests, cuts, delays, fresh instruments, probability misses and a new phrase. Each expected full note is checked separately from the short restarts.

**How to read the tables.** Samples 2,048 through 16,383 are scored without a shift. Tests where both centered signals exceed 32 PCM16 units RMS are audible for scoring. A quiet mismatch means only one crossed that threshold. Raw and Lowest give mean and minimum time-domain cosine. A negative value can indicate opposite phases. Spectrum is the mean cosine of the concatenated magnitude spectra of seven 2,048-sample Hann windows. Level differences are absolute RMS ratios in dB. Peaks come from a separate Hann window over all 14,336 samples on a 1 Hz grid, ignoring frequencies below 24 Hz. Same peak counts identical bins among the audible pairs. Peak agreement alone cannot establish identical timbre.

<!-- begin resync -->
| Chip | BPM | Restarts | Unpaired | Mean error, samples | Max, samples | Quiet mismatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 128 | 49,704 | 0 | 0.496 | 1 | 0 |
| DMG-B | Other | 78,048 | 0 | 0.496 | 3 | 0 |
| CGB-E | 128 | 49,704 | 0 | 0.522 | 2 | 0 |
| CGB-E | Other | 78,048 | 0 | 0.399 | 2 | 0 |

At all 256 starting tempos, the first six R80 writes on each DMG-B voice gave 6,144 timings with mean absolute error 0.691 and maximum error 3 samples. DMG-B matched 64 of 64 boundary counts (5,324 reference restarts, largest paired offset 2 samples). At all 256 starting tempos, the first six R80 writes on each CGB-E voice gave 6,144 timings with mean absolute error 0.401 and maximum error 2 samples. CGB-E matched 64 of 64 boundary counts (5,324 reference restarts, largest paired offset 2 samples).

| Chip and lane | BPM | Audible / total | Raw | Lowest | Spectrum | Mean dB | Max dB | Same peak | Max Δ Hz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B PU1 | 128 | 416 / 416 | 0.9734 | -0.9891 | 0.9999 | 0.019 | 0.032 | 416 | 0 |
| DMG-B PU2 | 128 | 416 / 416 | 0.9761 | -0.9240 | 0.9999 | 0.019 | 0.032 | 416 | 0 |
| DMG-B WAV | 128 | 416 / 416 | 0.9937 | 0.8150 | 1.0000 | 0.023 | 0.050 | 416 | 0 |
| DMG-B NOI | 128 | 431 / 576 | 0.7082 | -0.2572 | 0.9972 | 0.057 | 3.147 | 396 | 12990 |
| DMG-B PU1 | Other | 504 / 504 | 0.7344 | -0.9461 | 0.9912 | 0.016 | 0.024 | 416 | 4 |
| DMG-B PU2 | Other | 504 / 504 | 0.7431 | -0.8629 | 0.9904 | 0.016 | 0.024 | 394 | 4 |
| DMG-B WAV | Other | 504 / 504 | 0.9294 | 0.3510 | 0.9746 | 0.249 | 5.660 | 466 | 2997 |
| DMG-B NOI | Other | 426 / 504 | 0.7432 | -0.2687 | 0.9753 | 0.039 | 0.095 | 372 | 6188 |
| CGB-E PU1 | 128 | 416 / 416 | 0.9571 | -0.5013 | 1.0000 | 0.020 | 0.032 | 416 | 0 |
| CGB-E PU2 | 128 | 416 / 416 | 0.9699 | -0.9476 | 1.0000 | 0.020 | 0.032 | 416 | 0 |
| CGB-E WAV | 128 | 416 / 416 | 0.9888 | 0.5658 | 0.9994 | 0.023 | 0.052 | 411 | 1 |
| CGB-E NOI | 128 | 432 / 576 | 0.9058 | 0.6861 | 0.9982 | 0.049 | 0.159 | 419 | 4528 |
| CGB-E PU1 | Other | 504 / 504 | 0.7500 | -0.9185 | 0.9944 | 0.017 | 0.024 | 398 | 4 |
| CGB-E PU2 | Other | 504 / 504 | 0.7574 | -0.8515 | 0.9949 | 0.017 | 0.024 | 388 | 6 |
| CGB-E WAV | Other | 504 / 504 | 0.9821 | 0.7473 | 0.9987 | 0.022 | 0.034 | 502 | 1 |
| CGB-E NOI | Other | 438 / 504 | 0.7038 | -0.0229 | 0.9541 | 0.067 | 2.417 | 344 | 6188 |

These are the largest absolute level differences in each group. The key is the decimal tracker note code. The signed value is Nibble minus LSDj. A large change in the strongest noise bin may have little effect on the broad spectrum.

| Chip | Group | BPM | Lane | Key | Command | Δ dB | LSDj Hz | Nibble Hz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 128 | 128 | NOI | 86 | R86 | +3.147 | 239 | 802 |
| DMG-B | Other | 152 | WAV | 36 | R80 | +5.660 | 717 | 358 |
| CGB-E | 128 | 128 | NOI | 120 | R8F | +0.159 | 16513 | 16513 |
| CGB-E | Other | 152 | NOI | 36 | R81 | +2.417 | 179 | 179 |

With the same B3 triangle and R80 at 152 BPM, the DMG-B tracker peaked at 358 Hz on 15 of 24 starts and 717 Hz on 9. Nibble peaked at 358 Hz every time. These use delays of 0 through 23 display frames before Play. They sample one launch sequence, so the counts do not establish probabilities for an individual Game Boy.
<!-- end resync -->

An earlier Color run missed a restart at 240 BPM by 63 samples, even though all row timings passed. With the Project tempo at 180–223 BPM, the shortened interrupt interval comes first. At 224–295 BPM, the second interval is the short one. The engine preserves the first and advances the next by about 61.5 samples. Both corrections use groups of four wave clocks to retain the noise divider alignment. Before that adjustment, the loudest component of CGB noise code 36 with R80 at 196 BPM was 32 Hz against the tracker’s 971 Hz, with a 3.395 dB level error. The shifted-start data show how much this setting can vary.

A noise pattern can have a broad spectrum with a different highest bin. At a wave collision even the strongest harmonic can change. For playback with an external MIDI clock, CLOCK OUT or EXACT, the fast clock still drives R8x but bypasses the internal timer calibration.

[Virtual USB testing](usb.json) sends a separate four-lane test through the FM-1 file protocol. It changes the divider, returns to free running and reaches low and high timer settings. Both chip modes run twice on each flash simulation. Every one of the 84,480 samples per lane per pass is checked against the corresponding host sample. This checks the compiled port independently of the comparison with LSDj.

### Pulse Sweep

[Play the comparison](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#pulse-sweep) or [try the patch](Playing.md#hear-a-pulse-sweep). This is one C4 on PU1. The first command makes the pitch rise. Two S08 commands reverse the motion twice. The final S27 turns sweep off. Select a row to hear the change or drag through the two timer traces. Save CSV includes the dividers and their corresponding frequencies. A zero divider indicates that the channel went silent.

![Four S commands with two pitch traces](screens/pulse-sweep.png)

**How the signals were made.** We loaded PU1SWEEP with the [FM-1 controls](../tests/pulsesweep.cjs), exported a [new cartridge save](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Pulse-Sweep.sav) and [booted it in LSDj](../tests/reference/pulsesweep_test.py). A separate [firmware test](../tests/pulsesweep.py) played the same project through six-channel USB on both simulated flash parts. The player and CPU emulator must agree on all four stems. The timer plots show the tracker and C engine. The FM-1 sim button substitutes the compiled package's audio.

**Timing the first retrigger.** The first S command follows the note by 712 ticks of the 2,097,152 Hz sound clock on DMG-B and 356 on CGB-E. At 44.1 kHz those intervals are 14.972 and 7.486 samples. The CGB-E interval can cross seven or eight sample boundaries depending on the phase at startup. The test reads the clock at both register writes and checks the exact tick count. The supplied save crosses 15 boundaries on DMG-B and seven on CGB-E.

**How to read the scores.** The first table compares the left channel from the first trigger for 82,000 samples with no later shift. The audio scores include the short retriggers. For sustained timer steps only, the test excludes 24 samples on either side of a command. Δ is in samples. The [attack tests](#pu1-sweep-and-length) cover that short interval separately. The second table shows waveform correlation r across 18 pitches and six first commands, including the worst case. Small timing differences can leave two oscillators out of phase for many cycles even when their spectra are very similar.

<!-- begin pulse-sweep -->
| Chip | Steps matched | Worst Δ | C engine | FM-1 USB | USB Δ dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 89 | 1 | 0.9900944 | 0.9900944 | -0.0491 |
| CGB-E | 90 | 1 | 0.9908956 | 0.9908956 | -0.0491 |

| Chip | Variants | Mean r | Median r | Lowest r | Mean spectrum | Largest Δ dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 108 | 0.959789 | 0.979569 | 0.698749 | 0.999647 | 0.0353 |
| CGB-E | 108 | 0.949641 | 0.993484 | 0.617529 | 0.999509 | 0.0254 |
<!-- end pulse-sweep -->

[DMG-B traces](pulsesweep-dmg.json) · [CGB-E traces](pulsesweep-cgb.json) · [USB captures and LCD check](pulsesweep.json)

### Key Waves

[Listen to Key Waves](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#key-waves) or [change it yourself](Playing.md#hear-two-frames-in-one-note). The two shapes were entered with the same controls you can use on the FM-1. The [keyboard script](../tests/keywaves.cjs) draws 32 four-bit levels on frame 00, draws the next 32 on frame 01, plays A4 into row 00 and sets F01 on row 08. No other instrument plays.

![The 32 levels of the triangle](screens/triangle.png) ![The second frame](screens/ramp-second.png) ![F01 on the simulated FM-1 display](screens/wave-board.png)

**From keys to cartridge.** The [board test](../tests/keywaves.py) enters the project on both models of simulated flash. It checks the LCD, saves, reboots and reads the song back over virtual USB. All 32,536 bytes must agree with the offline player and the built-in example. A new [128 KiB save](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Key-Waves.sav) made from that song boots in [unmodified LSDj](../tests/reference/keywaves_test.py). We check each write to FF30–FF3F for the triangle, ramp and triangle again. All three use a divider of 32 for the restart and 149 for the held note (439.839 Hz).

**Listening window.** Align the first NR34 trigger with the start of Nibble playback. For the C engine, compare 82,000 samples of the left channel. For the FM-1, capture the compiled firmware’s six USB channels, find the start once with the WAV stem and check all four stems against the player for two seconds. The listening page plays left-channel samples 19,300 through 63,399, spanning the frame change. Both scores are waveform correlations with no extra delay adjustment. The dB column gives the difference in level before matching. This single held note is a particularly close match. Use the four-channel test above to hear how differences in oscillator phase accumulate over a whole pattern.

<!-- begin manual -->
| Chip | Levels | Ramp at sample | C, full window | USB, one second | USB Δ dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 64 / 64 | 41,342 | 0.9999134 | 0.9999290 | -0.0496 |
| CGB-E | 64 / 64 | 41,344 | 0.9996061 | 0.9996346 | -0.0495 |

The broader F command test covers 2,866 trials. All 51,004 transfers had the expected frame in order. 50,655 were within two samples. The largest timing difference was 24 samples (0.544 ms at 44.1 kHz).

| Chip | Test | Trials | Within 2 / writes | Worst, samples | Mean raw | Mean spectrum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Six phrase patterns | 582 | 6,111 / 6,111 | 2 | 0.95139 | 0.99876 |
| DMG-B | F00 through FFF | 19 | 283 / 283 | 1 | 0.97646 | 0.99951 |
| DMG-B | Vary pitch, step and tempo | 125 | 1,525 / 1,525 | 2 | 0.84713 | 0.99747 |
| DMG-B | Fifteen table patterns | 195 | 5,491 / 5,551 | 15 | 0.87273 | 0.99546 |
| DMG-B | One or two columns at all tempos | 512 | 11,761 / 12,032 | 24 | 0.95467 | 0.99810 |
| CGB-E | Six phrase patterns | 582 | 6,111 / 6,111 | 2 | 0.97436 | 0.99908 |
| CGB-E | F00 through FFF | 19 | 283 / 283 | 1 | 0.97894 | 0.99950 |
| CGB-E | Vary pitch, step and tempo | 125 | 1,525 / 1,525 | 2 | 0.88441 | 0.99843 |
| CGB-E | Fifteen table patterns | 195 | 5,533 / 5,551 | 4 | 0.88779 | 0.99716 |
| CGB-E | One or two columns at all tempos | 512 | 12,032 / 12,032 | 2 | 0.98667 | 0.99923 |
<!-- end manual -->

**Broader check.** The [F test](../tests/reference/manual_test.py) assigns every frame a distinct 16-byte signature, then compares the ordered transfers with Nibble’s playback. Six phrase patterns at 97 pitches include tied and newly struck notes, an instrument change, a single offset and F00. Other trials wrap across all 256 offsets, use either table column or both in one tick and vary tempo from 40 through 295. The first trigger is included in the timing counts. Audio means give equal weight to each trial and skip the shared first 2,000 samples for phrase-only tests. Raw compares PCM waveforms. Spectrum compares spectral magnitudes.

On a held manual wave, a nonzero F command can reach the chip ahead of the ordinary note path. An instrument on its own resets the offset for the next F command. F00 leaves the current playback alone. Nibble [estimates the transfer time](../fm1/manual.h) in six pitch ranges and handles two successive table writes separately. A display update can delay a transfer on DMG. Our model approximates that delay. High pitches can lose phase agreement after a one-sample difference even when the frame and spectrum agree. These measurements informed the timing model. Repeating them tests for regressions. Independent hardware validation remains open.

[DMG-B frame traces](manual-dmg.json) · [CGB-E frame traces](manual-cgb.json) · [DMG-B audio](keywaves-dmg.json) · [CGB-E audio](keywaves-cgb.json) · [FM-1 readback and USB](keywaves.json)

### Wave RAM timing

The tracker disconnects the wave channel from the mixer, writes 16 bytes of wave RAM, sets the pitch register to 0x7E0, triggers, reconnects and writes the actual note. In the isolated loop the first RAM write precedes the trigger by 312 CPU cycles. The interval from disconnect to trigger is 340 CPU cycles. These take half as long in Color double-speed mode.

On the DMG and CGB profiles the wave timer starts with 32 counts plus three startup clocks at 2,097,152 Hz. At first the old byte's upper nibble is held. The first expiry plays the **second** sample from the new frame. See SameSuite's [delay](https://github.com/LIJI32/SameSuite/blob/f15645fb049a47ea235f6d2c9a033e72d8087901/apu/channel_3/channel_3_delay.asm), [first sample](https://github.com/LIJI32/SameSuite/blob/f15645fb049a47ea235f6d2c9a033e72d8087901/apu/channel_3/channel_3_first_sample.asm) and [restart](https://github.com/LIJI32/SameSuite/blob/f15645fb049a47ea235f6d2c9a033e72d8087901/apu/channel_3/channel_3_restart_delay.asm) tests for the channel 3 hardware behavior. The upper octave uses the same first expiry to set the phase of a limited set of harmonics. It approximates the brief transition itself. R8x can retrigger without transferring another frame.

Waveform generation and the moment a new frame reaches the DAC are separate tests. [The transfer test](../tests/reference/refresh_test.py) starts a triangle-to-square loop at each of 97 pitches. It observes the first wave RAM byte in the tracker and the frame delivered to the firmware DAC for 1.3 seconds. Each frame has a unique first sample. The frame number is unwrapped through successive loops, so a skipped frame cannot masquerade as the next match. The final three columns show absolute timing differences in audio samples for paired transfers at 128 BPM.

<!-- begin frames -->
| Model × speed | Paired / reference | Extras | Median | 95th percentile | Worst |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG × 1 | 6,278 / 6,280 | 4 | 4 | 22 | 749 |
| DMG × 4 | 1,552 / 1,552 | 0 | 2 | 9 | 593 |
| CGB × 1 | 6,280 / 6,281 | 2 | 2 | 7 | 753 |
| CGB × 4 | 1,552 / 1,552 | 0 | 1 | 3 | 1348 |
<!-- end frames -->

DMG and CGB defer frame changes to a pitch-dependent refresh. If the next request arrives first, it can replace the pending frame. Differences of a whole cycle are possible even when the median delay is small. The test also checks the NR32 volume shift on 1,280 table ticks per model. [DMG data](refresh-dmg.json) · [CGB data](refresh-cgb.json)

#### Comparing sound at five tempos

[The waveform tests](../tests/reference/wave_output.py) use two kinds of input.

- **Held** covers all 97 WAV notes, each with a triangle, a saw, a square and a narrow pulse. The top 12 notes are also shown separately. Each recording covers 12,288 samples at 44.1 kHz.
- **Every tick** plays a moving wave at 96, 125, 128, 152 and 164 BPM. **Slower** changes it every 3, 4, 4, 2 and 6 ticks respectively. Each recording covers 57,330 samples. Each frame has the same marker used for transfer timing.

The audio windows start on the first NR34 trigger. We omit the first 1,200 samples for mixer settling. **Raw** is the mean of the unshifted waveform correlations. **Spectrum** averages the rolling magnitude comparisons over the same signals. We also report the mean absolute difference in level. No lag search is applied here.

The last two columns repeat the moving-wave tests using only the instrument's own frame IDs and the NR34 trigger times observed in the running tracker. [The observer](../tests/reference/sameboy.c) timestamps each write on SameBoy’s audio timeline, including any pending APU clocks. That time can differ from the CPU’s last output callback by part of a sample. There is no search for a better match. Nibble still calculates all the sound. This separates oscillator error from differences in when the next frame starts. **Raw** and **Spectrum** use the actual firmware clock, which is what you hear on the instrument.

<!-- begin wave-sound -->
| Model | Input | Signals | Raw | Lowest raw | Spectrum | Mean abs dB | Timed raw | Timed spectrum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Held | 388 | 0.98065 | 0.66660 | 0.999958 | 0.022 | – | – |
| DMG-B | Held, top 12 | 48 | 0.91622 | 0.66660 | 0.999751 | 0.017 | – | – |
| DMG-B | Every tick | 485 | 0.59197 | -0.57524 | 0.992721 | 0.022 | 0.99957 | 0.999792 |
| DMG-B | Slower | 485 | 0.70666 | -0.50033 | 0.998095 | 0.022 | 0.99986 | 0.999920 |
| CGB-E | Held | 388 | 0.99474 | 0.94781 | 0.999958 | 0.022 | – | – |
| CGB-E | Held, top 12 | 48 | 0.98004 | 0.94781 | 0.999751 | 0.017 | – | – |
| CGB-E | Every tick | 485 | 0.72196 | -0.70194 | 0.997366 | 0.012 | 0.99922 | 0.999648 |
| CGB-E | Slower | 485 | 0.81411 | -0.51234 | 0.999209 | 0.019 | 0.99974 | 0.999876 |

DMG-B paired 42,096 of 42,113 frame changes, with 34 extra and a worst timing error of 1,350 samples (30.61 ms). CGB-E paired 42,106 of 42,111 frame changes, with 21 extra and a worst timing error of 1,348 samples (30.57 ms).
<!-- end wave-sound -->

A small timing error can reverse the sign of a correlation at high pitch. A high spectrum score by itself does not imply phase agreement. Both model groups use SameBoy. The physical DMG recordings above cover pulse and noise.

#### Playing the lowest WAV octave

On C1–B1 a single oscillator cycle can outlast a full turn of the Game Boy's eight-bit divider. The tracker can receive a new frame request before the previous one reaches wave RAM. [Nibble](../fm1/tone.c) estimates which refresh the next interrupt can still catch, then allows time for a late copy when the divider crosses the threshold during setup. It keeps the fractional sample position of the interrupt. The Color profile counts twice as many CPU clocks per second.

The [second bank test](../tests/reference/bass_test.py) moves from a staircase to a 25% pulse. It starts each pitch at 24 other tempos from 42 to 294 BPM, varying the number of video frames before START. It stops before the phrase loops. The [DMG](bass-dmg.json) and [Color](bass-cgb.json) reports include results by tempo. Timing errors are in samples at 44.1 kHz, relative to the first FF30 write. Audio uses the same unshifted comparison as above.

<!-- begin bass -->
| Model | Paired / reference | Extras | Median | 95th percentile | Worst | Raw | Lowest raw | Spectrum | Mean abs dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 10,685 / 10,738 | 92 | 3 | 13 | 1,349 | 0.96707 | 0.77513 | 0.998308 | 0.028 |
| CGB-E | 10,743 / 10,776 | 53 | 1 | 6 | 1,201 | 0.98504 | 0.88382 | 0.999077 | 0.020 |
<!-- end bass -->

An error of one low oscillator period can exceed 30 ms. Skipped, extra and late frames matter most when successive shapes sound very different.

### Moving noise

Both engines crossed the −1,650 PCM16 threshold within one second at the same 110 of 120 noise settings. At the other ten neither crossed. On the matching crossings the tracker reached the threshold zero to two samples after the firmware. This includes the output filter delay. Keeping both long and short modes in sync during changes is harder. The [changing-noise test](../tests/reference/noise_audio.py) applies P, V and C commands at ten points across the two modes in the Grid set. The Extra set samples 48 more note positions with two commands each from a fixed random seed.

<!-- begin noise -->
| Model and set | Runs | Mean spectral cosine | Lowest | Mean absolute dB | Worst dB |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG Grid | 60 | 0.956407 | 0.771497 | 0.0662 | 0.7578 |
| DMG Extra | 96 | 0.932168 | 0.666369 | 0.1199 | 2.3003 |
| CGB Grid | 60 | 0.977674 | 0.762715 | 0.0502 | 0.7394 |
| CGB Extra | 96 | 0.970181 | 0.776771 | 0.0685 | 1.2513 |
<!-- end noise -->

On **Short DMG**, noise note 6A hex with C37, both sides stop producing transitions about 0.45 seconds into the note. This is a shift-register lock. **Short CGB** plays the same settings through to the end. Both results come from running the oscillator. Nibble has no programmed stop on this note. The bench uses a fresh capture for each chip. Changing the initial divider phase can change the result.

Switch **FREE** to **SAFE** in either test. This changes the noise instrument on both sides and uses a new performance by the reference. SAFE restarts the generator on a change of pitch. In the firmware, clocked bends and chords can update the divider just ahead of that restart. Both sides continue through the end of this SAFE test.

![Changing the noise pitch mode](screens/safe.png)

The [noise mode study](../tests/reference/noise_modes.py) uses all 156 changing settings for each model in each mode. It omits the first 2,048 samples of each recording to exclude the click when the analog output turns on. **Pooled** compares the complete set of FFT magnitudes as one vector. **Mean** gives each audible test equal weight. A signal below one PCM16 unit of RMS counts as quiet. When both are quiet there is no spectrum to compare. When just one is quiet the mean counts a zero.

A separate test delays playback by zero through 31 video frames after restoring the same initialized tracker state. Nibble resets the transport to the same phase each time. **C37 tails** counts how often the last quarter-second is silent out of those 32 trials. A is LSDj and B is Nibble. The count describes one input. The rate on a particular physical Game Boy may differ.

<!-- begin noise-modes -->
| Pitch | Tests | Pooled | Mean | Both quiet | One quiet | C37 tails, A / B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG FREE | 156 | 0.940733 | 0.939575 | 0 | 0 | 31 / 32 |
| DMG SAFE | 156 | 0.995936 | 0.995731 | 9 | 0 | 0 / 0 |
| CGB FREE | 156 | 0.974088 | 0.971563 | 0 | 0 | 0 / 0 |
| CGB SAFE | 156 | 0.984316 | 0.975143 | 6 | 1 | 0 / 0 |
<!-- end noise-modes -->

Cold starts at a fixed phase are reproducible. The same short noise can behave differently after a warm restart or an edit during playback. The zero divisor on CGB-E can also produce short impulses in SAFE when the trigger lands on one particular clock phase. [DMG pitch modes](noise-modes-dmg.json) · [CGB pitch modes](noise-modes-cgb.json)

#### Separating oscillator errors from timing errors

A pitch change on the noise channel selects a tap on a running counter. A small shift in when the write reaches that counter can change which bit enters the feedback register. After several clocks the waveforms can sound similar and have very different sample values. The [divider test](../tests/reference/divider_test.py) measures two things separately.

1. **Same writes.** The test runs the original tracker and observes NR43 and NR44 on the audio bus. It passes the initial two-bit clock alignment and timed pitch and trigger writes to the compiled Nibble oscillator. Just before each write it compares the 14-bit counter, reload countdown and 15-bit shift register. On DMG-B it also checks the feedback latch. The observer accounts for any clocks that the emulator has deferred. None of the expected register contents, samples or feedback bits feed the oscillator.
2. **Independent playback.** The firmware gets a starting note, instrument, command and tempo. Nibble must schedule its own writes. The comparison uses the same first-second window, onset exclusion and silence threshold as the noise mode study. An equal state at the measured write times does not guarantee an equal sound under the firmware’s own clock.

Each row includes the 156 settings above, four tests at every starting pitch from 1 to 120, then 48 cases at each of 116, 125, 150 and 173 BPM. Some settings repeat. **Spectrum** is pooled cosine on the 480 additional tests at 128 BPM. **Waveform** and **Mean abs dB** use the same group with both sides audible, without aligning phases. **Other tempos** gives the range of the four pooled scores. **Tails differ** counts trials with one quiet final quarter-second across all sets.

<!-- begin divider -->
| Test | State matches | Spectrum | Waveform | Mean abs dB | Other tempos | Tails differ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B FREE | 39,354 / 39,354 | 0.95207 | 0.69204 | 0.074 | 0.88856–0.89973 | 2 / 828 |
| DMG-B SAFE | 75,368 / 75,368 | 0.99635 | 0.78838 | 0.046 | 0.98835–0.99340 | 0 / 828 |
| CGB-E FREE | 39,354 / 39,354 | 0.97697 | 0.73406 | 0.052 | 0.94363–0.96270 | 0 / 828 |
| CGB-E SAFE | 75,368 / 75,368 | 0.98621 | 0.85765 | 0.146 | 0.97206–0.98310 | 13 / 828 |
<!-- end divider -->

The separate CGB-E register probe runs without a ROM. It sets up known states on a fresh emulator and writes NR43 using its memory interface. All 457,272 results agreed at the tested tap changes, register widths, history bits and 73 shift-register seeds. This checks compatibility with the [SameBoy APU model](https://github.com/LIJI32/SameBoy/blob/ea667ad79aa28409f034b1fd6da7304e1844750d/Core/apu.c). It cannot resolve differences between individual physical chips. [Hardware investigation](https://github.com/LIJI32/SameBoy/issues/397) · [DMG-B report](divider-dmg.json) · [CGB-E report](divider-cgb.json)

The firmware estimates the delay from a tracker tick to NR43 from [isolated tests](../tests/reference/noise_timing.py) at 128 BPM. The timing table contains delays in clock units only. It covers common changes of note, pitch direction, register width and vibrato. Real write times also depend on other running tracks, current screen, transport phase and tempo. Listen for differences on extreme bends and the highest short noise notes. [DMG-B calibration](noise-timing-dmg.json) · [CGB-E calibration](noise-timing-cgb.json) · [DMG-B audio](noise-audio-dmg.json) · [CGB-E audio](noise-audio-cgb.json)

For Cxy on noise, the [timing study](../tests/reference/noise_grid.py) groups all 30,600 combinations of starting note and nonzero chord by pitch bands and direction. A representative from each of the 186 groups supplies a schedule per model and mode. The firmware uses a repeating 64-tick table. FREE takes a longer path to the trigger when it crosses into short mode.

The following check uses **200 settings per model and mode outside that calibration set**. Starting on a fresh clock at 128 BPM, can the compiled firmware predict the delay from each tick to the NR43 write? The sound measurements again use complete, independently sequenced playback. High frequencies make even fractions of a sample audible in a waveform comparison.

<!-- begin chords -->
| Test | Notes | Write delays matched | Spectrum | Waveform | Mean abs dB | Tails differ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B FREE | 200 | 9,588 / 9,588 | 0.99906 | 0.87337 | 0.040 | 0 |
| DMG-B SAFE | 200 | 9,588 / 9,588 | 0.99877 | 0.68808 | 0.051 | 0 |
| CGB-E FREE | 200 | 9,588 / 9,588 | 0.99902 | 0.92250 | 0.040 | 0 |
| CGB-E SAFE | 200 | 9,588 / 9,588 | 0.99890 | 0.91930 | 0.041 | 0 |
<!-- end chords -->

#### Repeated noise hits

Writing a pitch to NR43 a second time can still clock the DMG-B shift register. NR44 restarts the noise generator, but the 14-bit counter can carry on after a length gate stops the sound. A pending divider reload can also straddle the pitch write. The [new-note path](../fm1/noise.h) advances this counter up to the write and keeps the fractional part of the trigger time at 44.1 kHz.

**Replay.** The [repeated-note test](../tests/reference/repeated_noise.py) uses the original tracker at 128 BPM. It tries fixed pitches and alternates all 120 settings with a selection of faster ones. These tests include part of the next loop. “Repeated pitch” counts identical consecutive NR43 values. The three checks share material.

- **Both writes** observes the running oscillator at NR43 and NR44. It includes the shift register and the DMG-B feedback latch.
- **New notes** tests the handoff between two notes at the sample boundary. The input consists of the starting divider alignment, pitch values and trigger times. The check reads the oscillator state before the next NR43 write.
- **After gate** repeats the phrases with a short two-tick hardware length. This checks the counter and its countdown. It assumes the gate has expired by the next note and leaves the silenced shift register out of the score.

<!-- begin noise-hits -->
| Chip | Check | Phrases | Repeated pitch | Matching states |
| --- | ---: | ---: | ---: | ---: |
| DMG-B | Both writes | 288 | 1,053 | 12,816 / 12,816 |
| DMG-B | New notes | 288 | 1,053 | 6,408 / 6,408 |
| DMG-B | After gate | 288 | 1,053 | 6,408 / 6,408 |
| CGB-E | Both writes | 288 | 1,036 | 12,544 / 12,544 |
| CGB-E | New notes | 288 | 1,036 | 6,272 / 6,272 |
| CGB-E | After gate | 288 | 1,036 | 6,272 / 6,272 |

**Independent scheduling.** Each engine plays 16-row patterns with four active tracks. Only noise goes to the recorder. The development tempos were 131, 168 and 99 BPM. A second seed at 107, 137 and 157 BPM was held back. Each group has 96 phrases per tempo. Timing compares the final NR44 trigger on each row to its scheduled sample in Nibble. The reference uses 2 MHz bus timestamps relative to the first trigger.

| Chip | Set | Trigger rows | Mean abs samples | Max samples | Within two |
| --- | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Development | 4,060 | 0.769 | 19.620 | 92.32% |
| DMG-B | Held back | 4,051 | 0.899 | 34.878 | 91.14% |
| CGB-E | Development | 4,060 | 0.360 | 6.055 | 99.68% |
| CGB-E | Held back | 4,051 | 0.439 | 9.179 | 98.82% |

Audio scores use the same first trigger and no further alignment. Each phrase has equal weight. The spectrum column compares successive overlapping windows. Noise can have nearly the same spectrum while yielding quite different sample values.

| Chip | Set | Phrases | Mean waveform | Minimum | Spectrum | Mean abs dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Development | 288 | 0.74773 | 0.26307 | 0.99658 | 0.0626 |
| DMG-B | Held back | 288 | 0.70185 | 0.16903 | 0.99662 | 0.0652 |
| CGB-E | Development | 288 | 0.74890 | 0.27390 | 0.99659 | 0.0426 |
| CGB-E | Held back | 288 | 0.72515 | 0.35547 | 0.99654 | 0.0427 |

The extreme hits below use the first 1,024 samples from the final write on each row in the held-back set. Both windows must have a standard deviation above 100 PCM16 units. The phrase index starts at zero within the listed tempo. A positive timing difference means Nibble was late.

| Chip | Hit | BPM | Phrase | Row | Waveform | Δ samples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Closest | 157 | 62 | 7 | 0.99991 | -0.835 |
| DMG-B | Least similar | 137 | 75 | 0 | -0.22407 | +0.511 |
| CGB-E | Closest | 137 | 56 | 0 | 0.99992 | -0.033 |
| CGB-E | Least similar | 157 | 24 | 7 | -0.17670 | -1.306 |
<!-- end noise-hits -->

[DMG-B noise hits](noise-hits-dmg.json) · [Color noise hits](noise-hits-cgb.json)

The replay uses the measured 15 CPU machine cycles from pitch to trigger in these phrases. An interrupt can stretch that interval in a busy song. A gate that expires very close to a new strike is another source of timing differences. The firmware estimates the initial divider alignment and output phase on attack. The perfect state counts under replay do not extend to the independently timed phrases.

### Words and speech

Choose **WAV → PRESETS 40 → ENV → FX**. In the Word editor any key auditions the current word. In a phrase the note selects a word. A blank sound ends it. A sound with duration 00 holds that step. A short consonant can finish while the step is still selected. The first tick of a sequenced word sets up the voice. For live play the key sounds immediately.

![The original BIT preset on Nibble's Word page](screens/word.png) ![Word 02 recovered from simulated flash with sound ZZ and duration 08](screens/word-board.png)

The [cartridge test](../tests/reference/speech_test.py) asks LSDj to display all 60 codes and nonuniform durations. It compares those glyphs with an alphabet entered as word names. This exposed two errors in an early version. The cartridge interleaves each sound and its duration, and code 00 ends the word even if its duration is nonzero. Nibble keeps the two columns separate in memory. The [exchange test](../tests/words.cjs) checks the actual addresses of all 224 rows in a single song, working RAM and a saved slot.

[The voice generator](../tools/voice.py) excites three moving resonances with a pulse train and breath noise. The resulting waveforms are original. No speech recording from the cartridge is included. The firmware streams 32 four-bit samples at a time through the same WAV channel used by instruments. The 50 finite sounds have individual lengths. Nine can sustain.

For each run the test starts at LSDj’s first NR32 write. It checks the paired divisors 32 and 183 for each transfer and times the NR34 trigger. Where the tracker returns to idle, the test identifies the final idle copy by the following divisor of 2004. The table counts speech blocks only. The level columns measure absolute differences in RMS after subtracting the mean over each isolated sound. They say nothing about whether two voices sound alike.

<!-- begin speech -->
| 128 BPM | Sounds | Words | Blocks | Mean abs. Δ (samples) | Worst Δ (samples) | Median level error (dB) | Worst level error (dB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 59 | 11 | 15,096 | 1.373 | 13 | 0.51 | 1.98 |
| CGB-E | 59 | 11 | 15,096 | 0.817 | 3 | 0.94 | 4.29 |

The next two tests use 12 tempos and 107 deliberately difficult changes. Each change coincides with the end of a finite sound during the screen update interval. The final four columns describe those 107 cases.

| Chip | Paired blocks | Missing | Worst Δ (samples) | Matching counts | LSDj blocks | Missing | Extra |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 5,514 | 1 | 42 | 104/107 | 9,271 | 7 | 6 |
| CGB-E | 5,521 | 0 | 4 | 107/107 | 9,388 | 0 | 0 |
<!-- end speech -->

The 128 BPM pass matched all transfer counts, including the 16-step word, BIT, GO, and a hold lasting more than 512 ticks. On Color, three short consonants were more than 3 dB quieter than the reference. BB1 measured 3.11 dB lower, DD2 4.29 dB lower and GG2 3.26 dB lower.

At 295 BPM the DMG run of the short-stop pattern had one missing block. In the separate screen timing test, sound TT1 at 163 BPM had six extra blocks. OR at 239 BPM missed four and ER1 at 256 BPM missed three. These differences are concentrated at the instant one sound ends and another starts. [DMG measurements](speech-dmg.json) · [Color measurements](speech-cgb.json)

For the [FM-1 test](word-keys.json), the offline panel and both simulated flash models played BIT, GO, a held IH and ZZ. Each model wrote word 02, restarted, and played the saved ZZ with zero USB underruns. The comparison uses 14 frequency bands and the duration of the audible portion of each strike. Its onset measurements include simulated key scanning and USB buffering. A physical keyboard may respond differently.

### Kit playback

The [kit test](../tests/reference/kit_test.py) uses a constant four-bit test bank in Nibble. The original tracker runs its own kits. The test compares 32-sample transfer counts, times and pitch divisors. The checks include both speeds, all 256 tuning values, F seeks, S repeat edits, bending, vibrato and long samples. A separate arithmetic check observes individual and combined outputs inside the test process. Each of HARD, SOFT, FOLD and WRAP was checked at all 31 possible sums. It saves aggregate counts only.

The boundary checks cover 518 F and S settings and 5,240 more S edits near page and hit boundaries. In a first pass, 15 of the 518 cases differed on both models. The pattern repeated every 16 blocks. The model now checks for low-byte wrap at a virtual bank position. If the reference runs beyond the selected hit, Nibble preserves the transfer timing by padding with silence. It never reads into an adjacent hit. The repeat run matched transfer counts on all 5,758 boundary cases per chip, with at most two samples of timing error across 45,057 transfers per chip. This test does not establish identical kit timbre. [DMG cases](kit-dmg.json) · [CGB cases](kit-cgb.json)

### User drum banks

The same synthetic ramp patterns fill 15 hits and 1,018 wave frames in [Nibble’s file test](../tests/kits.cjs) and an [independent Java test](../tests/reference/BankCheck.java) that calls the official [LSDj Patcher encoder](https://github.com/jkotlinski/lsdpatch/blob/f6a2d01b0a1af1edfa897b36f0bdd6dcb57ecf81/src/main/java/kitEditor/sbc.java). The SHA-256 of the entire 16,288-byte sample area matched at `09b6bae733f757a9711d5619dc125843953d116c5f9f11dca5e68f494c0a0b58`. This covers the modern bank’s 4-bit DMG polarity and the one-sample rotation within each frame. The comparison excludes the 96-byte header. It doesn't compare the audio resamplers.

A separate check imported that bank into the browser, exported the native file, sent it into both CPU simulations over virtual USB, restarted and read back every byte. The first and last sounds on the emulated instrument’s isolated WAV track matched the direct C engine over 6,144 and 120,320 samples respectively. This tests portable playback and storage. It does not compare the sounds of different kits.

### FM-1 controls and pitch

[Performance tests](performance.json) strike every key of the simulated FM-1 through the board sensor interface from F3 to G5. The measured fundamentals are within 0.16 Hz of the pitches calculated from the corresponding tracker timer writes. This check uses 131,072-point zero-padded FFTs of short windows, with bins about 0.336 Hz apart. It verifies the key mapping and pitch scale. It cannot resolve physical oscillator tolerances.

Another run sets up this low C using the panel, reboots the six-channel recorder and changes the amplifier while holding the key. It checks both stereo channels, the unaltered PU1 stem, the project bytes in simulated flash and a second cold boot with Color selected. The C engine tests compare all four stems sample by sample. [Performance data](performance.json)

The two-track check measures both raw pulse taps. The simulated keyboard holds A4 and F4 across a track change, adds pressure to each in turn, then replaces F4 with C4 and releases C4. We measure the variation in time between positive-going zero crossings on each tap. With pressure the standard deviation must exceed three samples, while the other channel must stay below one. F4 must return within one hertz of its starting frequency. Both flash models must pass.

#### Pulse width on the keys

[Choose a width](Playing.md#choose-a-pulse-width) to change a shared instrument, or put a W command on a row to change just the active pulse. The [tracker comparison](../tests/reference/width_test.py) exercises W00 through WFF with each starting width on both pulse channels. In one pass every row strikes a new note. In another, the first row strikes and the other 15 change a held sound. The test checks the final duty bits in NR11 or NR21 and the number of high-bit triggers in NR14 or NR24. The command on a held row should leave the oscillator running.

<!-- begin widths -->
| Model | Phrase | Width and trigger count matched | Total triggers |
| --- | ---: | ---: | ---: |
| DMG-B | New notes | 2,048 / 2,048 | 2,048 |
| DMG-B | Held notes | 2,048 / 2,048 | 128 |
| CGB-E | New notes | 2,048 / 2,048 | 2,048 |
| CGB-E | Held notes | 2,048 / 2,048 | 128 |

The second table gives the largest differences across the 32 key presses. The last two columns use percentage points of duty cycle.

| Emulated flash | Keys | Pitch vs player | Width vs player | Width vs setting |
| --- | ---: | ---: | ---: | ---: |
| p25q80 | 32 | 0.000 Hz | 0.240 | 1.028 |
| uc25hq80 | 32 | 0.000 Hz | 0.240 | 1.028 |
<!-- end widths -->

[DMG-B commands](widths-dmg.json) · [CGB-E commands](widths-cgb.json) · [Simulated key measurements](performance.json)

The [panel test](../tests/width.cjs) tries four widths at four octaves on two channels. The [firmware test](../tests/performance.py) replays the sequence through the simulated key sensors. It estimates duty over whole periods by counting negative samples, since a high digital level produces negative voltage in this model. Filtering and rounding can move the zero crossings. Each recording must go quiet after release.

#### Noise pairs on the keys

[Listen to Noise pairs](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#noise-pairs) or [play the same notes on the keyboard](Playing.md#choose-a-noise-pair). The [key test](../tests/noise_keys.cjs) covers 128 physical-key gestures per chip model, including the overlap in the final bank. All 120 distinct short and long noise labels agree with the [tracker’s display](../tests/reference/labels_test.py). The corresponding NR43 values match its register writes.

![White-key noise comparisons and spectrum scores](screens/noise-bench.png)

The first bank uses white keys 1–16 on the HISS instrument. Each pair changes the feedback tap while keeping the clock. For A, [the reference harness](../tests/reference/noise_keys_test.py) plays each setting individually on LSDj using envelope 81, SAFE and hardware length 12. B uses the actual key presses through the packaged firmware under emulation. Each of the two simulated flash parts produces the same USB samples.

These are separate strikes. The [capture code](../tests/reference/noise_contact.py) starts A at the tracker’s trigger and B at the first crossing of 0.5% of peak near each key press. It retains 160 ms per sound, with one start every 320 ms. The score compares Hann-windowed spectra of the first 808 samples of each attack, before the envelope falls silent. The per-key dB values use this attack window. The overall level in the player uses the whole clip. Key-scanner latency and sustained pitch changes are outside this test.

<!-- begin noise-keys -->
| Chip | Output vs LSDj | 15-bit | 7-bit | All | Minimum | Mean abs dB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Offline player | 0.97490 | 0.99228 | 0.98359 | 0.94156 | 0.485 |
| DMG-B | FM-1 USB | 0.97706 | 0.99197 | 0.98451 | 0.94781 | 0.576 |
| CGB-E | Offline player | 0.90717 | 0.98053 | 0.94385 | 0.89449 | 0.595 |
| CGB-E | FM-1 USB | 0.90457 | 0.98162 | 0.94310 | 0.89123 | 0.382 |
<!-- end noise-keys -->

[DMG-B](noise-keys-dmg.json) · [Color](noise-keys-cgb.json) · [Key and USB measurements](performance.json) · [Compiled package against LSDj](native.json)

#### Synth banks on the keys

[Play Synth keys](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#synth-keys) or [try the controls](Playing.md#play-the-synth-banks). On Bit Test, holding SEQ in REED’s first instrument group assigns one complete synth to each of the 16 white keys. [The key test](../tests/wave_keys.cjs) also plays every frame separately in Manual. In playback the selection changes the next instrument trigger. During stopped, isolated audition the first tick starts with the key strike. A note held on another voice keeps its clock.

![Per-bank timbre and transfer timing](screens/synth-bench.png)

[The reference test](../tests/reference/wave_keys_test.py) makes LSDj generate each bank on its SYNTH screen. All 8,192 four-bit levels match the FM-1 project. The blank project's alternative first bank contributes another 512 exact values. This is a separate check from the parameter sweeps above. A second pass plays each exported bank at A4. All 16 bytes must agree on each of 32 wave RAM loads, in both directions through the bank. This verifies the contents independently of transfer timing.

Each key lasts 64 ticks at 125 BPM, with a new frame every two ticks. The [probe](../tests/wave_probe.c) starts an isolated key press at sample zero and measures silence before the first nonzero output. The [analysis](../tests/reference/wave_contact.py) uses this delay to locate each player and USB trigger. LSDj starts at the first NR34 trigger. We apply no correlation search, gain correction or stretching. Both simulated flash configurations must give identical USB audio.

Spectrum compares 32 Hann windows of 1,024 samples centered on the nominal frames. Waveform measures time-domain correlation over the whole 1.28-second hold. Even a small error in the timing of a RAM transfer restarts a complex wave at a different phase. Try bank 0A on DMG-B and Color. Listen for the change while switching A and B. The CSV identifies every frame, its levels, both update times and the signed timing difference.

<!-- begin wave-keys -->
| Chip | Output | Spectrum | Weakest window | Mean abs dB | Waveform | Lowest (bank) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | Player | 0.999966 | 0.999456 | 0.022 | 0.6551 | -0.0533 (0A) |
| DMG-B | FM-1 USB | 0.999966 | 0.999456 | 0.047 | 0.6548 | -0.0535 (0A) |
| CGB-E | Player | 0.999989 | 0.999884 | 0.023 | 0.9535 | 0.8324 (0A) |
| CGB-E | FM-1 USB | 0.999989 | 0.999884 | 0.049 | 0.9532 | 0.8319 (0A) |

The timing table compares each NR34 restart with the corresponding frame in the C renderer, relative to the initial attack. Each frame index also has to appear in order in the player. USB supplies audio only. The last two columns use 16 additional Manual strikes at C9. The timer selects 8,192 Hz. The measured peak uses a 0.336 Hz bin and the level column shows the largest absolute difference from LSDj.

| Chip | Transfers | Within 1 sample | Mean abs Δ | Worst Δ | USB peak | C9 level |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DMG-B | 512 | 77 | 4.72 | 12 | 8192.038 Hz | 0.038 dB |
| CGB-E | 512 | 497 | 0.51 | 2 | 8192.038 Hz | 0.039 dB |
<!-- end wave-keys -->

[DMG-B](wave-keys-dmg.json) · [Color](wave-keys-cgb.json) · [USB recordings and starts](performance.json) · [Firmware measurements](native.json)

#### Drawing a wave and performing live

To check the wave editor from the keys through to flash, the test uses every white key to draw a triangle, starts A4 on the WAV lane, then redraws all 32 samples as a ramp while holding A4. Both saved shapes must match the expected four-bit data. The [performance results](performance.json) include the two measured frequencies and the second harmonic relative to the fundamental. A symmetric triangle should have almost no second harmonic. The ramp should have about half as much second harmonic as fundamental.

Other runs check relative strike levels, pressure vibrato, a complete white-key pattern committed to virtual flash, track selection from the black keys, phrase-boundary scene changes, mute and solo in six-channel POST. The [USB report](usb.json) measures both clock inputs, project and kit readback and stem capture. All of this uses emulated peripherals.

## Limits and next checks

- The published [LSDj manual](https://www.littlesounddj.com/lsd/latest/documentation/LSDj_9_2_6.pdf), [Pan Docs register descriptions](https://github.com/gbdev/pandocs/blob/master/src/Audio_Registers.md) and [audio details](https://github.com/gbdev/pandocs/blob/master/src/Audio_details.md) informed the design. The automated comparisons target the specified tracker revision. No claim extends to every combination of commands, every song or every Game Boy revision.
- The engine models integer timers, duty, sweep, 4-bit steps, noise and band-limited DAC transitions. It uses a fixed sample rate, a simplified output path and quantized envelope updates. Very fast noise, envelope edges, mid-note timer writes and wave changes can sound different. The selectable output filters cover bass response only. Speaker distortion, component tolerances and electrical noise remain outside this model.
- Built-in percussion and speech are original Nibble sounds. Kit numbers, user sample banks, long random sequences, earlier save revisions and hardware-dependent playback need individual listening checks. See [the conversion notes](Playing.md#saving-and-exchange) and [user kit instructions](Playing.md#bring-your-own-lsdj-drum-sounds).
- [FM-1 CPU results](fm1.json) compare execution of the development package with the offline instrument. The run reports some unmodeled peripheral accesses. [Project](power.json) and [kit](kit-power.json) recovery checks cover simulated file writes. [Stem results](stems.json) use simulated USB capture. None of these verifies a physical update, USB enumeration, thermal limits or real output levels. See [the hardware checklist](Hardware.md) before trying a unit.

