# Playing Nibble

[Open the player](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/index.html) · [Hear the reference](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html) · [Firmware notes](Hardware.md)

The guest links open the public GitHub files through raw.githack.com. Choose **Open the page**. Export songs before closing the preview. For persistent slots, MIDI and file imports use the [offline player](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble.html) and [full bench](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html).

## Record a loop

On a fresh FM-1 start with PLAY to hear **BIT TEST**. Press PLAY again to stop. Hold SEL, tap SAVE, then release SEL. Turn K2 to NEW and press SAVE. Confirm if prompted. In the browser you can also use **New** above the keyboard.

1. Start on PU1. Tap REC and play a few notes. Each key writes the current patch and moves one row. On a blank track Nibble creates the chain and phrase for you. Use SEL + REC to write a cut. A blank row lets a note continue.
2. Tap REC to disarm. Tap PLAY for the song, or SEL + PLAY for a phrase loop.
3. With the song running, turn ALGORITHM to PU2. Tap REC and play a response. New notes go to the nearest row on that lane. The other channels stay in time. Stop recording with REC and playback with PLAY.
4. Tap HOME. Turn SELECT to the first row, then ALGORITHM to PU1. Tap SEQ. The first link points to the phrase you wrote. Turn SELECT to link 1. Turn K1 to the same phrase number, then K2 to +07. Return to link 0 and press SEL + PLAY. The second link plays the same material a fifth higher.
5. Stop. Use SAVE to keep the song, and keep a portable copy with **Export → Project file** in the player.

![Song](screens/song.png) ![Chain](screens/chain.png) ![Phrase](screens/phrase.png)

Song, chain, phrase and command values are hexadecimal. Rows 0 through F are the 16 white keys from left to right. In a song the reference is a chain number. In a chain it is a phrase number. **Editing the same number edits every occurrence.** Use SEL + EDIT to make a new independent copy.

## FM-1 controls

K1 through K4 are the four knobs above the button bank. Use the labels at the bottom of the LCD. A plus sign between controls means hold the first while using the second.

| Control | Action | While holding SEL |
| --- | --- | --- |
| MASTER | Output volume | Same |
| SELECT | Row, sample or parameter group | Move four rows. Seek a bookmark on Song |
| PRESETS | Instrument on Phrase and Instrument, otherwise a bank, object or action | Record stride from 0 through 16 |
| ALGORITHM | PU1, PU2, WAV, NOI | Song tempo |
| K1–4 | The four fields shown | Larger changes, often one high digit or octave |
| OCT− / OCT+ | Octave | Undo / redo |
| HOME | Song | Toggle a row bookmark on Song. Open help elsewhere |
| SEQ | Open chain on release | Enter or leave Live |
| EDIT | Phrase. Tap again to allocate an empty phrase | Clone or allocate |
| ENV | Open instrument. Press again to apply it to the current note | Copy rows |
| ARP | Table. Press again to alternate A and B | Link or unlink this table, apply a groove on Groove, otherwise mute |
| LFO | Groove | Paste rows |
| FX | Follow a pulse width, PU1 sweep or WAV frame. Otherwise open Synth, Wave or the word editor for instrument 40 | Clear selection. On a W.F# synth, draw the source wave |
| GLO | Project. Tap again in time to set BPM | Mixer |
| PLAY | Start at the selected song row, or stop | Loop current phrase or chain. On Live launch just this lane |
| REC | Step entry when stopped, overdub when playing | Write K00, or cue a stop on Live |
| SAVE | Quick save, or execute the chosen file action | Files |

Tap SEL alone for the on-device guide. Turn SELECT to change guide pages. Tap SEL again to return.

### A step grid under your hands

- **Hold SEQ** and tap white keys to stamp the last note or remove an occupied step. The Wave screen uses them to draw levels. With recording off, the first group of a pulse or noise patch lets you [choose a width](#choose-a-pulse-width) or [compare noise pairs](#choose-a-noise-pair). Select a different track with black keys 1–4 while still holding SEQ.
- **Hold SEL** and tap one white key to move directly to a row. Tap two to select a range, then press ENV to copy. Move the cursor and use SEL + LFO to paste. SEL + FX clears the selection.
- With either modifier the black keys, from the left, select PU1, PU2, WAV, NOI, toggle mute 1–4, toggle solo on the current track, undo and redo.
- In the browser, the SEL and SEQ latches leave a hand free. Click the LCD for a larger view.

### Try velocity and pressure

1. Start with BIT TEST stopped. Select PU1, open ENV, turn SELECT to the second parameter group and turn K1 from C2 to C0. This holds a steady pulse.
2. Open GLO. Turn SELECT to row 3. Set K1 to PLAY and K2 to ON. Play A4 softly, then hard. Each note should keep its starting level.
3. Hold A4. Press farther into the key to add vibrato, then ease up. Pressure follows the last sounding key **on each track**. The lower 20 keys use the FM-1 pressure sensors. The seven highest keys support velocity. The [board library](https://github.com/tidelands/fm1-base/blob/7bc43d485ee4bc3e2735f05beab88d5e897e4940/lib/touch.c) handles the two groups.
4. Tap EDIT. Keep A4 down, turn ALGORITHM to PU2 and choose instrument 00 with PRESETS. Hold F4 and try changing pressure on A4, then F4. Each pulse responds independently. Tap C4 while holding both to hear F4 return on release.
5. When auditioning pulse or wave sounds, lifting the newest key replays the most recent key still held on that track. Its original pitch, preset and velocity are retained through track and octave changes. This is disabled during recording, wave drawing, kit, speech and noise playback. Releasing a key never writes another step.
6. In the browser, click near the upper end of a key for a softer note or near the bottom for a stronger one. A pressure-sensitive touch surface or pen can send pressure when the browser exposes it. External MIDI channel pressure also works.

![Step grid after recording and stamping alternate rows](screens/grid.png) ![Live after switching scenes and soloing PU1](screens/scene.png)

## Pages and sound

Each lane is monophonic. PU1 includes hardware-style sweep. PU2 can use its own transposition inside a pulse patch. WAV plays a 32-sample, 4-bit waveform, a pair of drum hits or a word. NOI uses the Game Boy noise divider and 7-bit or 15-bit shift register. A patch picked for a different type of channel can sound different. Watch the channel and type labels.

| Page | K1 | K2 | K3 | K4 |
| --- | --- | --- | --- | --- |
| Song | PU1 chain | PU2 chain | WAV chain | NOI chain |
| Chain | Phrase | Transpose | Chain | BPM |
| Phrase | Note | Instrument | Command | Argument |
| Table | Envelope | Transpose | Command A or B | Argument |
| Groove | Ticks | Swing pair | Default groove | BPM |
| Wave | Sample level | Frame | DC bias | Rotate |
| Word | Phoneme | Duration | Name position | Character |
| Files | Slot | Action | Name position | Character |

**Instrument.** Turn PRESETS to choose a patch and SELECT to choose a group of parameters. Hold a note while turning the four knobs. Use the pulse or noise envelope stages, duty, sweep, output, pitch mode, vibrato, fine tuning and linked tables to shape a sound. For WAV, choose MAN, ONCE, LOOP or PONG with row 1 K3. Row 2 sets the starting frame, speed, last frame and loop point. To keep a hand-drawn wave steady, use MAN and set row 2 K1 to its frame. PRESETS sets the patch for new notes. ENV from the instrument page assigns it to an existing note.

**Noise.** On NOI, ENV row 1 K2 switches PITCH between FREE and SAFE. In FREE the shift register can keep running across pitch changes. Real hardware can fall silent when its feedback stops changing. SAFE restarts it on each pitch change. It also changes the texture. [Compare both on the Short DMG and Short CGB tests](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html).

Long noise has 60 positions displayed as 00–3B. The next 60 use short repeating sequences. They are displayed as note names with octaves from −9 through 8. A minus in a short noise label means a negative octave. The note at the top of this range is C 8. Use K1 in Phrase to reach all 120 positions, including the ends beyond the keyboard. SEL + K1 moves four positions at once. The bottom of the instrument screen shows the most recent note, the NR43 register and the shift-register bits while a note plays. To reach the F 2 example from the normal keyboard, raise OCT+ four times and press key A4 in its original position. The display should show 3B for NR43 and 7-BIT LFSR.

![Noise phrase](screens/noise-phrase.png) ![15-bit register](screens/noise.png) ![7-bit register](screens/pitched.png)

**Transpose.** On Chain, K2 moves all notes of a phrase by semitones. Hold SEL for octaves. GLO row 1 K2 shifts the whole project. For pulse and wave, TRANS on instrument row 4 K3 enables both. Out-of-range notes fold by octaves. On noise, row 3 K1 controls TRANS and only the chain shift applies. The resulting position 00 leaves the row silent if there was no earlier sound. Keep noise destinations in 01–78 hex for portable projects. Turn TRANS off to keep percussion fixed. New songs start with noise TRANS enabled. The built-in exercise disables it on percussion. GLO allows ±48 semitones. Stay within ±24 for the tracker’s Project page.

**Table.** The white marker is the envelope, gold is transpose and command A, cyan is command B. ARP switches the command being edited and the position shown on the keys. Each command can loop on its own. In the center example below, B has just jumped to row 0 while pitch and A are on row 2 and the envelope is on row 1. For the envelope, x1–xE hold amplitude x for 1–14 ticks, xF jumps to row x, and x0 ends the sequence. STEP advances the command pair on successive notes. TICK runs it on the clock. A table G command selects a groove for the pair. For WAV the amplitude digit uses only the lowest two bits. Write 0, 1, 2 or 3 for silence, quarter, half or full volume. The DMG and CGB timers latch a new animated frame at a wave RAM update. EXACT displays the new frame in the audio immediately.

![Instrument](screens/inst.png) ![Three independent table positions](screens/columns.png) ![Groove](screens/groove.png)

**Groove.** Each positive entry is a row duration in ticks. Zero ends the cycle. Groove 00 starts at 06,06. Try 07,05 for swing. K2 moves time between the two entries. Use SEL + ARP to apply this groove to the song, or Gxx in a phrase for one lane.

**Synth.** K1–4 on the first row set oscillator, filter, distortion and phase behavior. The next two rows set start and end volume, cutoff, resonance and bias. The final row sets limit and phase at each end. Parameter edits redraw all 16 waves in the bank. Clone first to preserve hand edits. Press FX for a single wave, then SELECT to choose one of its 32 points. To use your own oscillator, choose W.F# on Synth and press SEL + FX. Draw the source in the F bank and return with FX to rebuild the destination.

**Kit.** Try WAV with instrument 04 or use 0B for the shared bank. The first 15 physical keys trigger hit A and the remaining 12 trigger hit B. K1 and SEL + K1 edit the two digits of a kit note. Each digit selects a hit from 1–F, with 0 silent. To build a bank, use **Open → Build a user kit** with 1–15 short sounds. The limit is 32,576 samples total at 11,468 Hz, about 2.84 seconds of 4-bit mono. Export the separate .nbk file with any project that depends on it.

In ENV choose the clipping curve on row 1 with K3. Row 2 selects banks A and B, half speed and tuning. On rows 3 and 4 set each hit’s start, length and repeat mode. The units are 32 four-bit samples per block. At normal speed each lasts about 2.79 ms. HALF doubles that time. LEN 00 means all remaining blocks. OFF plays once, ON repeats the slice, ATK starts at the beginning of the sound and then repeats the slice. The firmware pads a partial final block with silence.

Try a combined hit such as 12. HARD clamps the sum, SOFT softens peaks, FOLD reflects them and WRAP rolls past the four-bit endpoints. F moves the next read. S edits the repeat region. Tuning, P and V change the playback timer inside a block, so a lower pitch can leave part of a block unheard.

![Synth](screens/synth.png) ![Wave editor](screens/wave.png) ![Mixer](screens/mixer.png)

### Play and edit a word

1. With REC off, select **WAV**. Turn PRESETS all the way up to **40**, then press **ENV** and **FX**. Play a key to hear BIT. Turn PRESETS one click for GO. There are 14 word slots.
2. Select word **02**. Turn K1 to **IH**. A new step starts with six ticks. Turn K2 to **00**, hold a key and then release it.
3. Change IH to **ZZ** and set its duration to **08**. Move to the next row with SELECT. Set K1 to a vowel and K2 to **0C**. Play a key to hear the combination. Use **SEL + FX** to clear a row. K3 selects a name position and K4 changes the character.
4. Press **ENV** to return to the instrument. In a phrase, notes played with 40 choose words. On the Word page each key previews the selected word.

![BIT, a three-sound word](screens/word.png) ![ZZ saved at row 00 in word 02, after a simulated restart](screens/word-board.png)

A blank sound ends the word. Duration 00 holds the step until a cut or a new note. Release a live key to stop a held sound. Short sounds can finish before the next step. The first step of a sequenced word spends one tick starting playback. Use at least 02 to hear it. A key press previews the sound immediately. Nibble uses an original synthesized voice. See [speech comparisons](Authenticity.md#words-and-speech).

### Play the synth banks

1. Stop playback and turn off **REC**. Choose **WAV** with ALGORITHM, select instrument 02, REED, in **Bit Test** and press **ENV**. Choose the first group with SELECT. Play an ordinary note. The keys will compare sounds at this pitch. The starting pitch is A4.
2. Turn K3 to **Ping-pong** and hold **SEQ**. The 16 white keys select banks 00 to 0F. Try the first, fifth and ninth keys. Each plays 16 waves forward and then back. **Once** and **Loop** also map the keys to banks. The display follows the frame currently in wave RAM.
3. Turn K3 to **Manual**. Now the keys select 16 individual frames in the current bank. With SEQ held, use **OCT−/+** to move between banks without changing pitch. **SELECT** moves by one frame in Manual or one bank in the other modes. The selected key lights up.
4. Release SEQ. Press **FX** for the synth and again to draw the selected frame. Editing synth settings regenerates that bank, replacing hand-drawn frames there. The blank project starts with a saw wave. Its first bank differs from the REED bank in Bit Test.

![WAV instrument](screens/wave-inst.png) ![16 animated banks](screens/synth-keys.png) ![16 individual frames](screens/frame-keys.png)

A selection edits the patch, including other phrases that use it. During playback, changes apply at the next patch trigger. Press **SEL + OCT−** to undo the choices made while holding SEQ, or **SEL + OCT+** to redo. With REC armed the keys keep their step-entry function. For an imported synth that starts partway through a bank, selecting a whole bank sets the start to its first frame.

[Compare the starting banks with LSDj](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#synth-keys). Choose **Loop bank** and press any wave tile. **A** and **B** switch between LSDj and simulated FM-1 USB. Drag across the bars to inspect the difference in timing. The bench uses the original Bit Test settings, so changes made in the editor won't change the comparison.

![Playing banks at the same pitch](screens/synth-select.png)
![Selecting a frame at C4](screens/frame-select.png)

### Choose a noise pair

1. Stop playback and turn off **REC**. Choose **NOI** with **ALGORITHM**, open **ENV** and select the first group on instrument 03, HISS. Hold **SEQ**. In the player you can use the SEQ latch.
2. Read the two columns across the display. The numbers 1–16 count white keys from the left. Play **1** and **2**. They use the same timer. Odd keys pick long 15-bit noise and even keys pick the 7-bit version with its shorter repeat. The bright key is the current selection and a second light shows its partner.
3. With SEQ held, turn **SELECT** to scroll one pair at a time. **OCT−** and **OCT+** move by bank without changing the keyboard octave. The last bank overlaps the previous one so all 16 keys work. There are 60 pairs. At the slowest settings the patch can end before a noise transition. Increase LENGTH and slow down the envelope if you want to hear those.
4. With the initial bank shown, try white key **2**. The screen shows D3 and NR43 value 1F. Release SEQ, press **EDIT**, then hold SEQ again and tap an **empty** step. The chosen sound goes into the phrase. A tap on a populated step clears it. **SEL + OCT−** undoes the edit.

![Eight noise pairs](screens/noise-pairs.png) ![Short D3 on key 2](screens/noise-short.png) ![D3 written on row 1](screens/noise-stamp.png)

Picking a sound leaves the project unchanged. During playback the keys pick a sound for the next stamp and let the sequence continue. With recording armed they keep their usual step-grid role. **K2** edits the patch’s FREE or SAFE setting.

[Compare the first bank to LSDj](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#noise-pairs). Pick a key, choose **Loop pair** and press A or B to switch sources. **Loop key** repeats just that hit. Switch between DMG-B and CGB-E while it plays. [How the test works](Authenticity.md#noise-pairs-on-the-keys)

![Noise selection in the offline player](screens/noise-keys.png)

### Choose a pulse width

1. Stop playback and make sure **REC** is off. Select **PU1** or **PU2** with **ALGORITHM**. Press **ENV** to open a pulse instrument. Use **SELECT** to reach the first group, with DUTY above the second knob.
2. Hold **SEQ**. The display shows the four eight-step patterns the Game Boy uses. Each repeats twice so you can see both edges. One key in every group lights up for the current width.
3. Tap a white key to choose the width and hear the patch. In the player you can latch **SEQ** with a click and use the computer keys below. If a note is missing, check the patch length, volume, tables and channel mute.
4. Release **SEQ**. K2 changes the same setting, even while you're holding a note. **SEL + OCT−** undoes the last edit. Press **EDIT** to return to the phrase.

| White keys from left | Note | 12.5% | 25% | 50% | 75% |
| --- | --- | --- | --- | --- | --- |
| 1–4 | C2 | Z | X | C | V |
| 5–8 | C3 | B | N | M | Q |
| 9–12 | C4 | W | E | R | T |
| 13–16 | C5 | Y | U | I | O |

![Choosing 50 percent on C4 in the offline player](screens/width-view.png)

**What changes.** You are editing a shared instrument. Every note that loads that patch will use its new width. During playback the keys change the patch without playing over your track. You hear the change on the next patch trigger unless a command or table overrides it. When REC is armed, SEQ and the white keys go back to stamping notes.

**Change a single passage.** On a pulse phrase, put W00, W01, W02 or W03 on a note or on a blank row under a held note. The command changes the current width and leaves the patch alone. A fresh instrument reloads its own width. In Bit Test, go to PU1 row 00, turn K3 from K to W and set K4 to 02. Try W03 on row 01. The display shows both shapes. Press **FX** on either command to edit the source patch. The shortcut appears only when the phrase identifies a single source. A table or jump can make it ambiguous.

![W02 follows a 25 percent patch](screens/width.png) ![W03 changes the held pulse](screens/width-held.png) ![The duty control on the source instrument](screens/width-patch.png)

### Hear a pulse sweep

1. Stop and press **SEL + SAVE**. Turn **K2** to **PU1SWEEP** and press **SAVE**. In the offline player choose **New → Pulse Sweep**. Save any work you want to keep first.
2. Press **PLAY**. One C4 rises, falls, rises again and settles. Stop and turn **SELECT** to row 04. You’ll see the sweep register change from 27 to 2F. This flips the direction. You can jump straight there by holding SEL and tapping the fifth white key.
3. Turn **K4** eight clicks left to change S08 to S00. The pitch now keeps climbing through row 04. Hold **SEL** and turn **K4** to edit the high digit independently. Use undo to restore the original setting before comparing.
4. With recording off, press **FX** on the command to open the patch at **SWEEP**. **K4** changes the direction and shift digit. **SEL + K4** changes the pace digit. The patch value is shared, so listen again from the start. **EDIT** returns to the same row.

| Row | Command | PU1 register | Result |
| --- | --- | --- | --- |
| 00 | S15 | 3C → 27 | Rise |
| 04 | S08 | 27 → 2F | Fall |
| 08 | S08 | 2F → 27 | Rise |
| 0C | S27 | 27 → 00 | Hold |

![A direction change on row 04](screens/held-sweep.png)

The patch stores 43 in hexadecimal. LSDj inverts its seven bits to send 3C to the Game Boy’s sweep register, NR10. S adds to the stored digits independently. The high digit wraps at 8 and the low digit at 16. On the chip this subtracts the same digits from the previous register value. In NR10 the high digit controls pace, bit 3 selects down and bits 0–2 set the shift. A smaller nonzero shift gives a bigger pitch step. Overflow can silence the channel.

The two values on the Phrase page show the setting before and after S. If a table, jump or unknown earlier phrase makes the starting value uncertain, the editor leaves out the shortcut. [Compare the four changes with LSDj](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#pulse-sweep). Pick **FM-1 sim** to hear audio from the compiled firmware.

### Draw a wave

Use the 16 white keys as the 16 possible levels of a Game Boy wave. Leftmost is 0 and rightmost is F (15). Every press writes the same value regardless of how hard you play. Here’s how to draw a rising ramp across all 32 samples.

1. Stop playback and turn off REC. Choose WAV with ALGORITHM and press FX twice to reach Wave. K2 chooses the frame. Pick a frame you can overwrite.
2. Hold **SEQ**, tap **OCT−** and release SEQ. You’re in the first half, samples 00–0F. **SEQ + OCT+** goes to 10–1F. The playing octave stays put.
3. Set **SEL + PRESETS** to STEP 1. Hold **SEL**, tap the leftmost white key and release SEL. Hold **SEQ** and tap that same key to set sample 00 to level 0. Release SEQ. The cursor advances by STEP. Use **SEL + PRESETS** to choose a stride from 0 to 16.
4. With the cursor in the first half, hold **SEL**, tap the first white key and turn **SELECT** clockwise until the other end reads 1F. Release SEL. For a shorter line you can tap two white keys in the same half. Start at the right to draw backwards.
5. Hold **SEQ** and tap the last white key. The line begins at the first selected level and ends at F. The lamps show your last level. Release SEQ and try a note. To hear changes as you make them, hold the note before pressing SEQ.

![Entering levels](screens/levels.png) ![Selecting all samples](screens/range.png) ![Finished ramp](screens/ramp.png)

Turn SELECT alone to leave the selection. K1 changes one point. K3 shifts the whole shape up or down. K4 rotates it. To reuse a shape, select up to 32 points, press **SEL + ENV**, move to the target frame and starting sample, then use **SEL + LFO**. Pasting stops at the end of the frame. **SEL + OCT−** undoes one stroke, including all the white keys played while holding SEQ. **SEL + OCT+** redoes it.

### Hear two frames in one note

1. With playback stopped, press **SEL + SAVE**, turn K2 to **KEYWAVES**, then press **SAVE**. In the player you can also select **New → Key Waves**. Save any unsaved edits first. This example opens in memory and leaves slots A–D alone.
2. Press **PLAY**. Listen for A4 changing from a hollow triangle to a brighter ramp. Row 00 plays the note. Row 08 contains just `F01`, which advances one wave frame while the note is held.
3. Stop. Turn **SELECT** to 08. Press **FX** once to jump straight to the 32 levels of frame 01. Edit with SEQ and the white keys, then press **EDIT** to return to the same phrase row. The frame is shared wherever the song uses it.
4. Turn **K4** left to `F00` and play again. The triangle now lasts for the whole phrase. Another turn left goes to `FFF`, meaning one frame backwards. **SEL + K4** moves in sixteens. Set it back to `F01` to restore the change.

![Loading Key Waves](screens/key-menu.png) ![One note and one command](screens/wave-pair.png) ![Wave frame 01](screens/wave-target.png)

The shortcut follows a manual wave from an explicit instrument and note within this phrase. It works with REC off and no selection. When a table, jump or previous phrase determines the frame, use the ordinary Synth and Wave screens instead.

[Switch between the cartridge and the FM-1 simulation](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#key-waves). Click Triangle or Ramp to jump to either side of the switch. To try the same example in your own setup, use the [native project](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Key-Waves.nib), [LSDj song](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Key-Waves.lsdsng) or [fresh save](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Key-Waves.sav). Give the save its own emulator folder to protect your existing songs.

### Live and mixer

Press SEL + SEQ for Live. The white keys cue a whole row. PRESETS moves between 16-row banks. A second tap on a pending cue changes it to the next phrase boundary. A single cue waits for the end of the current chain. An empty lane in the chosen scene requests a stop. Use REC for a single lane, SEL + REC to stop that lane, or turn its knob up to queue and down to stop. The black keys work directly in Live.

In SEL + GLO the four knobs correspond to the four tracks. Use SELECT for level, routing, mute and solo. Level and routing are saved in .nib. Mutes and solo are for performing.

**Output color.** On the Mixer, hold SEL and turn K4. **DMG** is the default, **Pocket** rolls off more bass and **Color** has the lightest bass. The choice changes the stereo mix and is saved with the native project. It leaves the four USB stems, the timer and the imported cartridge data alone. Hold a low pulse while switching or try [Low pulse on the listening bench](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html).

![Mixer with Color selected](screens/amp.png)

### Chip Check

Play the same reference signals on the FM-1 synth and on a Game Boy. All seven are fixed-level tests, so start with the master low. This also works in the [offline player](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Nibble.html).

1. Stop the song. From Phrase press **SEL + GLO** for Mixer, then **SEL + GLO** again for Check. In the browser, hold Shift and click GLO twice.
2. **PLAY** runs all seven on the selected model. Press it again or tap any black key to stop. The LED follows each white-key number. **SEL + PLAY** plays the selected row once.
3. The white keys are two banks of eight. **1–7** play an individual DMG test and **8** plays all. **9–15** select the Color version and **16** plays all. Strike force and pressure have no effect here.
4. **K1** or SELECT picks a row. **K2** chooses DMG or CGB timing. **K3** picks a separate DMG, Pocket or Color output filter. **K4** right plays one test, left stops. A change stops the current signal. Keep K3 at DMG to match the listening bench.
5. **GLO** goes back to Mixer. **EDIT** returns to Phrase. The test has its own playback state and leaves the project, mixer, recording arm and undo history intact. Incoming performance MIDI is ignored on this page. Stop and leave Check before using external sync.

![Seven signals and the lower white keys](screens/check.png) ![Single Color waveform](screens/check-one.png) ![Third signal of a full run](screens/check-all.png)

On a Game Boy or in an emulator, open [Chip-Check.gb](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Chip-Check.gb). It is a standalone test ROM with no save memory. Select a line with the directional pad. Press **A** for a single signal or **START** for the sequence. **B** stops. The order is square, narrow pulse, second pulse, triangle, long noise, short noise and fast noise. The two outputs carry the same signal.

For a recording, leave a little silence at both ends and capture all seven, including the gaps. In [Compare.html](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Compare.html) choose **Add a recording → Chip Check**. Try [FM1-Check.wav](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/FM1-Check.wav) before connecting any equipment. Click a row below the graph to hear that tone. [How to read the results](Authenticity.md#chip-check-recordings)

### Project, MIDI and sync

| GLO row | K1 | K2 | K3 | K4 |
| --- | --- | --- | --- | --- |
| 1 | Tempo 40–295 BPM | Song transpose | Groove | Record stride |
| 2 | Sync | MIDI input | Note send | Panic |
| 3 | Velocity | Pressure | Monitor entry | Clone depth |
| 4 | Theme | Screen light | Follow | Timer |
| 5 | USB record mode | Stem source | Stem trim | USB return level |

- **INT** uses the internal clock. DMG is the default timer. DMG and CGB both use the tracker interrupt grid. They start the length and sweep divider at different phases. The first sequenced note on a track can have a short click as its DAC powers up. This is most noticeable with CGB. Direct key presses skip that extra transient. EXACT keeps a uniform tempo without the extra length clock. **SEND** transmits MIDI transport and clock at 24 pulses per quarter note. **USB** and **TRS** wait for clock on the selected port and stop after two seconds of lost clock. The FM-1 uses receive timestamps and an 8 ms scheduling window to reduce clock jitter. The browser uses the arrival order of messages from its MIDI button. For an external master, select the source on GLO, then send Start and clock pulses.
- **OMNI** sends input to the selected track. **CH 1–4** maps each channel to its matching voice. Note on/off, channel pressure, pitch bend, program change 0–64, CC 7 level, CC 10 routing, CC 20–23 track levels, and CC 120/123 panic are supported. Panic stops transport. The physical transports still require hardware testing.
- **FIXED** ignores velocity. **PLAY** responds while monitoring. **WRITE** also inserts an E command on pulse or noise if its command slot is empty or already contains E. **DEEP** copies referenced phrases when cloning a chain. **SLIM** keeps references shared.

### Record four separate tracks over USB

Stereo is the default. To record all four voices separately, stop playback and release all keys, select the fifth row of GLO, hold SEL and turn K1 up. The device will reconnect its USB audio and MIDI interfaces. Choose the six-channel input in your DAW at 44.1 kHz. Use channels 1–2 for the stereo monitor, then 3 PU1, 4 PU2, 5 WAV and 6 NOI as mono tracks. To go back to stereo, turn SEL + K1 down. Use SAVE to persist the setting.

K2 selects PRE for the four individual DACs before mixer levels and mutes, or POST for their signal after levels, channel silence, mutes and solo. Both capture before stereo panning and master gain. K3 sets stem gain to −6, 0 or +6 dB. K4 changes how loud the computer's return plays on the FM-1. The return is excluded from the recording. Start at 0 dB. A hot transient may clip at +6 dB.

Try it without a device by choosing **Export → Render audio → USB layout**. The WAV has six discrete channels in the same order. GLO row 5 supplies the PRE/POST and trim settings. In a DAW, listen to the stereo mix or the individual tracks to avoid doubling the level. [Download the six-channel sound check](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test-6ch.wav).

**Short gates.** Set the timer with GLO row 4 K4 and restart playback. On the DMG profile enabling a gated note can clock length immediately. At the first note, 01 then reloads as 63 and can sound surprisingly long. Try 02 for a short click. With a length set, E can restart the gate even after it has closed. The CGB profile starts in the other half of the divider cycle. The profiles reproduce timing differences. They share the same audio output model.

![Timer choices](screens/timer.png) ![USB recording controls](screens/usb.png)

![Project](screens/project.png) ![Live cues](screens/live.png) ![Files](screens/files.png)

## Phrase commands

Use K3 for the letter and K4 for the hexadecimal argument. An x or y is a single digit. xx denotes a full byte.

| Command | Action |
| --- | --- |
| Axx | Start table 00–1F. A20 ends table playback. |
| Bxy | Either digit can play a note. In KIT they control left and right hits separately. In a table, jump to y with chance x/16. |
| Cxy | Cycle the base pitch and offsets x and y. Zero y makes a two-note figure. A new C on a held note changes the intervals in place. |
| Dxx | Delay the note by xx ticks. A long delay holds the lane, which catches up afterward. |
| Exy | Amplitude x. Hold at y = 0 or 8, fall at 1–7, rise at 9–F. A pulse or noise length gate restarts. For WAV use 00–03. |
| Fxy | PU2 transpose x and pulse detune y. On a manual WAV, add xy to the frame number, wrapping at 256. F00 leaves the frame playing. On KIT seek by a signed byte of blocks. Beyond ±16 each additional step moves two blocks. |
| Gxx | Select a groove for the lane or the table command pair. |
| Hxy | H0y jumps to row y in the next phrase. Otherwise jump x times to y using the track’s shared counter. HFF stops. A table counts jumps per cell and H0y loops its own column. |
| Kxx | Cut after xx ticks. K00 acts immediately. E can restore pulse or noise volume. |
| Lxx | Slide to this pitch. Larger values are slower. Duration uses ticks in TICK mode and fast updates otherwise. |
| Mxy | Left and right master levels. 0–7 are absolute. 8–F are relative. |
| Oxx | 00 silent, 01 left, 02 right, 03 both. |
| Pxx | Signed bend. STEP changes immediately. On NOI repeat a shape change. |
| Rxy | Retrigger now with signed volume change x. Zero y strikes once. For y above zero the interval is 1 + (y − 1) × (RATE + 1) ticks. A flat envelope that reaches zero stays silent. R8y enables fast resync and R8F clears it. |
| Sxy | [PU1 sweep](#hear-a-pulse-sweep) adds the two digits independently. On NOI shift the shape by a signed byte. For KIT the two signed digits move the loop start by x blocks and change its length by y. |
| Txx | Set tempo. 28–FF represents 40–255 BPM. 00–27 represents 256–295 BPM. |
| Vxy | Vibrato speed and depth. V00 is the shallowest setting. |
| Wxy | [Pulse width](#choose-a-pulse-width) uses the low two bits. 00–03 select 12.5%, 25%, 50% or 75%. On WAV, x sets speed and y sets the last frame. A zero digit keeps that wave setting. |
| Zxy | Repeat the previous command with a random offset bounded by each digit. |

### Change the sound with fast restarts

Give a low pulse note a steady envelope such as F0. On its phrase row, choose R with **K3**. Starting at R00, hold **SEL** and turn **K4** eight clicks right to reach R80. Press PLAY and turn K4 without SEL. The display and reader give the divider and rate. At R83 the oscillator starts again about 89.6 times a second. R8E divides by 15. R8F restores free running. A note without an instrument can keep the effect going. A new instrument ends it. The FM-1 sends no extra MIDI notes for these restarts.

![R80 at the fastest rate](screens/resync.png) ![R82 as a table command](screens/resync-table.png) ![R8F turns off resync](screens/resync-off.png)

Try [Pulse restart](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#pulse-restart) and [Wave restart](https://raw.githack.com/nonlineartom/nibble-fm1/fef456d7d8383c8e38080449a8aa31ebdb8067e8/Compare.html#wave-restart). Switch between DMG-B and CGB-E with playback running. The same note can have a different pitch on each chip. On DMG a wave restart can also alter the playing waveform until its next load. Your drawing is safe.

### Set a chance by ear

On a note row, turn **K3** to B. Use **K4** for single steps and **SEL + K4** to change the first digit. The footer and the screen reader show the result as a percentage. Starting at `B00`, move K4 eight clicks right to get `B08`. Then hold SEL and move another eight clicks for `B88`.

![Note probability](screens/chance.png) ![Left and right kit probability](screens/chance-kit.png) ![Jump probability](screens/chance-table.png)

- **Notes** use two chances out of 15. Either success plays the full note. `B08` plays about 53% of the time and `B88` about 78%. `BF0` and `B0F` always play. `B00` skips the trigger and lets any previous note continue.
- **Kits** use the first digit for the left hit and the second for the right. On a two-hit row, `B88` can produce either hit, both hits or silence. Try `BF8` for a steady left hit with a changing right hit.
- **Tables** use the first digit as a chance out of 16. The second digit names the destination within that command column. `BF2` jumps to row 02 about 94% of the time. Use `H02` for a guaranteed table jump.

A second press of PLAY after stopping continues the random sequence. Loading the same project again starts the sequence over. For `Z`, the offset is added to the last command value in that column, ignoring H and further Z commands. For example, `D02` followed by `Z01` delays the next note by two or three ticks. More `Z01` rows use the same starting value of two.

## Saving and exchange

**On FM-1**, stop and tap SAVE to write the current slot, or the first empty slot for a new song. This quick save updates the current file immediately. SEL + SAVE opens the explicit file menu. K1 or the first four white keys select A–D, K2 selects LOAD, SAVE AS, NEW, BIT TEST, CLEAN, KEYWAVES or PU1SWEEP. Confirm overwriting or discarding changes with SAVE again within three seconds. CLEAN merges duplicates and recovers unused space. Save a separate copy before using it. Normal edits have up to 32 undo entries. A large operation can replace earlier history with one whole-project undo.

**On the computer**, keep .nib as the master and .nbk alongside it for user samples. Browser and hardware slots are independent. To transfer, use Open or Export, then FM-1 transfer. See [the hardware checklist](Hardware.md). The player requests MIDI permission only after you opt in.

**From LSDj**, import a 128 KiB .sav, its 32 KiB working area or a single .lsdsng project. Choose a saved song or the working copy if both are present. The tested target is format 22 from LSDj 9.4.2. Earlier formats 16–21 are experimental. Read the import notes. The converter leaves the original file alone.

Word data keeps the 16 sound and duration pairs for each of the 14 words. The cartridge stores the first three characters of each four-character name. It plays these codes with its own speech sounds.

### Bring your own LSDj drum sounds

1. Export the existing user bank if you want to keep it. Stop playback and release the keys. Open **Import LSDj** and select a standalone 16 KiB **.kit**. Check the name, count and any warnings before installing. The shared USER slot holds one bank with up to 15 sounds.
2. To use it in a cartridge song, open the .lsdsng or .sav next. Choose the matching cartridge number in **Use the shared user kit for**. That number will use USER for either hit on every matching instrument. Other kit numbers still use Nibble sounds. To try it without a song, select WAV and instrument 0B.
3. Save both the .nib and .nbk. Send both files to the FM-1 if needed. The kit number survives .lsdsng export until you change the assignment on ENV. An .lsdsng file contains references only. Store your bank separately.
4. **Export → LSDj kit** writes the modern .kit format for use with [LSDj Patcher](https://github.com/jkotlinski/lsdpatch). Hit titles have three characters in that format. Each sound must end on a 32-sample boundary. The player adds silence and refuses export if the padding would exceed the bank. A native .nbk retains exact lengths.

The .kit reader expects version 1 for modern files. Earlier files are treated as unrotated, positive-polarity samples. Custom polarity and forced loops may differ. Recreate any needed loop settings on ENV. The instrument screen shows the six-character name of the active user bank.

![Selecting original cartridge bank 3F for playback with the shared user kit](screens/kit-link.png)

**To LSDj**, export a new .lsdsng. It stores cartridge fields and wave data. It omits the FM-1 mixer, clock preferences and user samples. Native OFF cells become K00 and bookmarks are limited to 16 below FF. A nonzero default groove trades places with groove 00 and direct G references are remapped. Cartridge kits and voices come from the receiving tracker. Keep the .nib master.

**To a new Game Boy save**, use Export → LSDj cartridge save. This writes an independent 128 KiB .sav for version 9.4.2 with the active song in working memory and slot 00. Tick additional browser slots A through D to add them in that order. Only selected songs are included. The meter shows how many of the 191 storage blocks are used. This has the same conversion limits as a .lsdsng. Keep the original .nib and any .nbk files.

Try [Bit-Test.sav](https://github.com/nonlineartom/nibble-fm1/releases/download/v1.0-rc1/Bit-Test.sav) in a separate emulator session with your own copy of LSDj. Keep any existing battery save backed up and give the test its own save location. Booting the tracker should open BIT TEST at 125 BPM. Press Start on Song to play it. To bring a change back to Nibble, save the emulator’s battery memory and open that file in the player. Choose working memory for a change that has not yet been saved to a song slot.

![Making a new save from the current song and a second slot](screens/save-image.png)

**To audio**, use Export → Render audio. Choose the whole mix or a track. An independent instance renders 44.1 kHz stereo 16-bit PCM from the start at full gain. Specify seconds for uneven grooves and tempo changes. The limit is five minutes.

## Shortcuts in the player

Open **Guide → Keys** to turn on LCD text. The same descriptions are available in the enlarged display. With a screen reader, press `/` to read the current page and selection. The player uses a live text region, so it does not need a voice service. [See the text view](screens/readout.png)

| Keys | Action |
| --- | --- |
| Space, Enter | Play/stop, record |
| Shift, backtick | Hold SEL, hold SEQ |
| Z X C V B N M and Q W E R T Y U I O | White keys |
| S D F H J and 2 3 4 6 7 9 | Black keys |
| Arrows up/down, left/right | Select row, change track |
| − and +, [ and ] | PRESETS, octave |
| Comma and period | Main pages |
| Backspace | Clear |
| Cmd/Ctrl + Z, Shift + Cmd/Ctrl + Z | Undo, redo |
| Cmd/Ctrl + S | Save to browser slot |
| Backslash, / | Toggle LCD descriptions, announce the position now |
| Escape, ? | All notes off or close a dialog, guide |

Scroll a knob, drag vertically, or click its left or right half to move one step. Start playback with a direct click or key press so the browser can start the audio engine.
