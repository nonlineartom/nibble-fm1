// SPDX-License-Identifier: MPL-2.0
const pulseWidths = ['12.5%', '25%', '50%', '75%']
const waveModes = ['Manual', 'Once', 'Loop', 'Ping-pong']
function waveInstrumentHints(v, seq) {
    if (v[73] < 0) return null
    const manual = v[73] === 0
    const pitch = labelKey(v[75])
    const mode = waveModes[v[73]]
    const action = manual ? 'frame' : 'synth'
    if (!seq)
        return [
            'Wave instrument',
            'Play a note to set the audition pitch. Hold SEQ and tap the white keys to choose a ' +
                action +
                ' for this patch.',
            'K3|Play ' + mode,
            'SEQ + white key|Choose ' + action,
            'FX|Open synth ' + hex(v[74] >> 4),
            'FX twice|Draw frame ' + hex(v[74]),
        ]
    const scope = manual
        ? 'Each white key sets one frame in bank ' + hex(v[74] >> 4) + '.'
        : 'Each white key sets a synth and plays from its first frame.'
    return [
        manual ? 'Frame keys' : 'Synth keys',
        scope +
            (v[8] ? ' Changes apply on the next attack.' : ' Listen at ' + pitch + '.') +
            ' Release SEQ, then use SEL + OCT− to undo a selection.',
        'K3|Play ' + mode,
        'OCT − / +|Bank ' + hex(v[74] >> 4),
        'SELECT|Step one ' + action,
        'Start frame|' + hex(v[74]) + ' · ' + pitch,
    ]
}
function noisePair(v, level) {
    const code = v[57 + level]
    const label = String.fromCharCode(code & 255, (code >>> 8) & 255, (code >>> 16) & 255).replace(
        /\0| /g,
        '',
    )
    return { label, register: hex(code >>> 24), length: level & 1 ? '7-bit' : '15-bit' }
}
function noiseHints(v, seq) {
    if (v[53] < 0) return null
    if (!seq)
        return [
            'Noise instrument',
            'Hold SEQ to try long and short noise in pairs. The two sounds in each pair share the same pitch clock.',
            'K2|Pitch ' + (v[56] ? 'SAFE' : 'FREE'),
            'SEQ + white key|Choose noise',
            'PRESETS|Change patch',
            'EDIT|Return to phrase',
        ]
    const first = noisePair(v, 0)
    const last = noisePair(v, 14)
    const selected = ((v[54] - 1) % 60) - v[53]
    const level = 2 * selected + +(v[54] > 60)
    const info = level >= 0 && level < 16 ? noisePair(v, level) : null
    return [
        'Noise pairs',
        'Odd white keys use 15 bits, even keys use 7. ' +
            (v[8] ? 'Stop to audition. ' : '') +
            'Pick a sound, release SEQ and press EDIT. Hold SEQ again and tap an empty step to place it.',
        'OCT − / +|Bank ' + first.label + '–' + last.label,
        'SELECT|Shift by one pair',
        'K2|Pitch ' + (v[56] ? 'SAFE' : 'FREE'),
        info
            ? 'Key ' + (level + 1) + '|' + info.label + ' · NR43 ' + info.register
            : 'White keys|Pick a sound',
    ]
}
function widthHints(v, seq) {
    if (v[49] >= 0 && !seq)
        return [
            'Pulse width',
            pulseWidths[v[50]] +
                ' → ' +
                pulseWidths[v[49]] +
                '. W changes the shape on this row. The patch keeps its own width.',
            'K4|Width on this row',
            'FX|Open patch ' + hex(v[51]),
            'EDIT|Back from patch',
            'SEQ + white key|Stamp a note',
        ]
    if (v[52] < 0) return null
    if (seq)
        return [
            'Choose a width',
            'The 16 white keys come in four groups. Each group selects 12.5%, 25%, 50% or 75%. ' +
                (v[8]
                    ? 'The next patch trigger uses the new width.'
                    : 'Play the same shape at C2, C3, C4 or C5.'),
            'Patch ' + hex(v[6]) + '|' + pulseWidths[v[52]],
            'White keys|Set patch width',
            'K2|Adjust width',
            'Release SEQ|Back to patch',
        ]
    return [
        'Pulse instrument',
        'Hold SEQ and tap a white key to choose a pulse width by ear. The four choices repeat across four octaves.',
        'K2|Duty ' + pulseWidths[v[52]],
        'SEQ + white key|Play and choose',
        'PRESETS|Change patch',
        'EDIT|Return to phrase',
    ]
}
const pageHints = [
    [
        'Song',
        'Each column holds chains for one channel. Turn its knob to change a chain number, then open the chain with SEQ.',
        'K1–4|Chain by track',
        'SEL + EDIT|Clone chain',
        'SEL + HOME|Bookmark row',
        'SEL + SEQ|Live mode',
    ],
    [
        'Chain',
        'Link up to 16 phrases. Reuse a phrase on several rows and change its pitch with transpose.',
        'K1 / K2|Phrase / transpose',
        'K3 / K4|Chain / tempo',
        'EDIT|Open phrase',
        'SEL + PLAY|Loop chain',
    ],
    [
        'Phrase',
        'Press PLAY to hear the song. Press REC, then play a key to enter notes one step at a time.',
        'K1 / K2|Note / instrument',
        'K3 / K4|Command / value',
        'SEQ + KEY|Stamp a step',
        'SEL + PLAY|Loop phrase',
    ],
    [
        'Instrument',
        'Turn SELECT to choose a parameter row. The four knobs follow the labels on the display.',
        'PRESETS|Choose patch',
        'ENV|Apply to note',
        'ARP|Open table',
        'SEL + EDIT|Clone patch',
    ],
    [
        'Table',
        'The envelope uses its own tick clock. x1–xE hold a level, xF jumps to row x, x0 ends the envelope.',
        'K1 / K2|Envelope / pitch',
        'ARP|Switch command',
        'PRESETS|Choose table',
        'SEL + ARP|Link to patch',
    ],
    [
        'Groove',
        'Each value sets the length of a step in ticks. Zero ends the cycle. Turn K2 to swing a pair of steps.',
        'K1 / K2|Ticks / swing',
        'K3 / K4|Default / tempo',
        'PRESETS|Choose groove',
        'SEL + ARP|Apply to song',
    ],
    [
        'Synth',
        'Each bank holds 16 waves. Turn SELECT for synthesis settings. Changes regenerate the entire bank.',
        'PRESETS|Choose bank',
        'FX|Draw a wave',
        'SEL + EDIT|Clone bank',
        'SEL + FX|Draw W.F# source',
    ],
    [
        'Wave',
        'Play a key to listen. Hold SEQ and tap the white keys to write levels 0–F. SEL selects samples.',
        'SELECT|Choose sample',
        'SEQ + OCT−/+|Left / right half',
        'K1 / K2|Level / frame',
        'FX|Back to synth',
    ],
    [
        'Project',
        'Edit the song tempo and choose how the keys, MIDI and LCD behave. Tap GLO in time to set the tempo. Row 4 K4 chooses EXACT, DMG or CGB timing.',
        'SELECT|Parameter row',
        'K1–4|Edit settings',
        'SEL + GLO|Mixer',
        'SAVE|Keep changes',
    ],
    [
        'Mixer',
        'K1–4 control the four tracks. Turn SELECT to choose a row. Hold SEL and turn K4 for DMG, Pocket or Color output. This affects the stereo mix. The four stems stay separate. Press SEL + GLO again for Chip Check.',
        'ROW 1|Level',
        'ROW 2|Stereo output',
        'ROW 3|Mute',
        'ROW 4|Solo',
    ],
    [
        'Live',
        'White keys cue scenes. Cue twice to switch on the next phrase. A blank lane queues a stop.',
        'PRESETS|Scene bank',
        'REC|Queue one track',
        'K1–4|Queue / stop',
        'SEL + SEQ|Back to song',
    ],
    [
        'Files',
        'Stop playback before saving. Use the first four white keys to choose a slot. Confirm overwrites with SAVE again.',
        'K1 / K2|Slot / action',
        'K3 / K4|Name position / text',
        'SAVE|Confirm action',
        'EDIT|Return to phrase',
    ],
    [
        'Word',
        'WAV instrument 40 plays up to 16 sounds. A blank sound ends the word. Duration 00 holds that step. Release a live key to stop a held sound.',
        'K1 / K2|Sound / ticks',
        'K3 / K4|Rename word',
        'PRESETS|Choose word',
        'KEYS|Preview word',
    ],
    [
        'Help',
        'Turn SELECT to read the quick guide on the hardware screen. The browser guide also lists keyboard controls.',
        'SELECT|Turn page',
        'SEL|Go back',
        'HOME|Song',
        'EDIT|Phrase',
    ],
    [
        'Chip Check',
        'White keys 1–7 play one DMG signal each. Keys 9–15 play CGB. Keys 8 and 16 run all seven. Any black key stops. These checks leave the project alone.',
        'PLAY|Run all / stop',
        'K1 / K2|Signal / model',
        'K3 / K4|Output / play one',
        'GLO|Back to mixer',
    ],
]
const stemHints = [
    'USB recording',
    'Record a stereo mix on channels 1–2 and four mono voices on 3–6. PRE ignores mutes and mixer levels. On the hardware, changing USB mode reconnects the device.',
    'SEL + K1|Stereo / 6 channels',
    'K2|Post / pre mixer',
    'K3|Stem level',
    'K4|USB playback level',
]
const composeHints = [
    'Enter notes',
    'Recording is armed. Play keys to write notes. Press PLAY for live recording or REC to disarm.',
    'SEL + REC|Note off',
    'SEL + PRESETS|Step size',
    'SEL + OCT−|Undo',
    'SEL + OCT+|Redo',
]
const altHints = [
    'Select',
    'Tap a white key to select a row. Tap two while holding SEL to select a range.',
    'ENV / LFO|Copy / paste',
    'FX / EDIT|Clear / clone',
    'GLO / SAVE|Mixer / files',
    'BLACK KEYS|Track & mute',
]
const seqHints = [
    'Step keys',
    'Press any white key to stamp or erase the last note. The first four black keys select a track.',
    'WHITE 0–F|Toggle step',
    'BLACK 1–4|Select track',
    'BLACK 5–8|Mute track',
    'BLACK 9|Toggle solo',
]
const waveHints = [
    'Draw levels',
    'Each white key writes its hex value. The cursor moves by STEP. Release SEQ to end the edit.',
    'WHITE 0–F|Enter level',
    'OCT− / OCT+|Left / right half',
    'SELECT|Move cursor',
    'BLACK 10 / 11|Undo / redo',
]
const rampHints = [
    'Draw a ramp',
    'Tap a white key to set the last level. The line starts at the first sample you selected.',
    'WHITE 0–F|End level',
    'SELECT|Leave range',
    'OCT− / OCT+|Left / right half',
    'BLACK 10 / 11|Undo / redo',
]
const selectWaveHints = [
    'Select samples',
    'Tap a white key for the start. Tap a second key or turn SELECT to extend the range. Release SEL, then hold SEQ to draw a ramp.',
    'WHITE 0–F|Sample in half',
    'SELECT|Extend range',
    'ENV / LFO|Copy / paste',
    'FX|Clear to 8',
]
let prevPage = '',
    prevOct = undefined
function updatePanel() {
    const v = state,
        f = current
    const page = v[0],
        ch = v[2],
        sel = v[33] & 2,
        seq = v[33] & 512
    document.documentElement.style.setProperty('--track', colors[ch])
    const caps =
        page === 7 || v[52] >= 0 || v[53] >= 0 || v[73] >= 0
            ? [page, v[14], sel, seq, v[1] & 16, v[8], v[53], v[73], v[74] >> 4, v[75]].join('/')
            : v[14]
    if (prevOct !== caps) {
        prevOct = caps
        keyCaps()
    }
    for (let i = 0; i < 27; i++) {
        const bit = 1 << i
        pads[i].classList.toggle('mid', !!(v[34] & bit))
        pads[i].classList.toggle('soft', !!(f.dim & bit))
        pads[i].classList.toggle('lit', !!(f.keys & bit))
    }
    switches.forEach((b, i) => {
        const on = !!(f.buttons & (1 << i)) || (i === 10 && !!(f.buttons & (1 << 14)))
        b.classList.toggle('lit', on)
        if (i === 10 || i === 11) b.setAttribute('aria-pressed', i === 10 ? !!v[8] : !!v[7])
    })
    Array.from($('channels').children).forEach((b, i) => {
        b.setAttribute('aria-pressed', i === ch)
        b.classList.toggle('muted', !!(v[11] & (1 << i)))
        b.classList.toggle('solo', v[12] === i)
    })
    const target = page === 2 && v[44] >= 0 ? hex(v[44]) : ''
    const sweep = page === 2 ? v[45] : page === 3 ? v[48] : -1
    const regText = sweep < 0 ? '' : 'NR10 ' + hex(sweep)
    const effectText =
        sweep < 0
            ? ''
            : !(sweep & 0x77)
              ? 'No sweep.'
              : 'Pace ' + (sweep >> 4) + ', ' + (sweep & 8 ? 'down' : 'up') + ', shift ' + (sweep & 7) + '.'
    const width = !sel && (page === 2 || page === 3) ? widthHints(v, seq) : null
    const noise = !sel && page === 3 ? noiseHints(v, seq) : null
    const wave = !sel && page === 3 ? waveInstrumentHints(v, seq) : null
    const hints =
        wave ||
        noise ||
        width ||
        (sweep >= 0 && !sel && !seq
            ? page === 2
                ? [
                      'Pulse sweep',
                      'NR10 ' +
                          hex(v[46]) +
                          ' → ' +
                          hex(sweep) +
                          '. ' +
                          effectText +
                          ' Each S command changes the previous setting until a patch reloads.',
                      'K4|Fine digit',
                      'SEL + K4|Pace digit',
                      'FX|Open patch ' + hex(v[47]),
                      'EDIT|Back from patch',
                  ]
                : [
                      'Sweep setting',
                      'Patch ' +
                          hex(v[6]) +
                          ' stores ' +
                          hex(sweep ^ 127) +
                          '. The chip reads ' +
                          regText +
                          '. ' +
                          effectText,
                      'K4|Direction / shift',
                      'SEL + K4|Pace',
                      'PRESETS|Choose patch',
                      'EDIT|Return to phrase',
                  ]
            : target && !sel && !seq
              ? [
                    'Wave frame',
                    'The F command shifts the frame of a held note. Compare the two shapes on the display, then press FX to edit frame ' +
                        target +
                        '.',
                    'K4|Frame offset',
                    'FX|Open wave ' + target,
                    'SELECT|Move by row',
                    'EDIT|Back from Wave',
                ]
              : page === 7 && sel
                ? selectWaveHints
                : page === 7 && seq
                  ? v[26] >= 0
                      ? rampHints
                      : waveHints
                  : page === 14
                    ? pageHints[page]
                    : sel
                      ? altHints
                      : seq
                        ? seqHints
                        : page === 2 && v[7]
                          ? composeHints
                          : page === 8 && v[1] === 4
                            ? stemHints
                            : pageHints[page])
    const cursor = [
        'ROW ' + hex(v[3]),
        hex(v[40]),
        hex(v[5]),
        hex(v[6]),
        hex(v[20]),
        hex(v[21]),
        hex(v[22] >> 4),
        hex(v[22]),
        '',
        trackNames[ch],
        'ROW ' + hex(v[3]),
        'SLOT ' + 'ABCD'[v[25]],
        hex(v[23]),
        `${v[38] + 1}/8`,
        `${v[1] + 1}/7`,
    ][page]
    const signature = [
        hints[0],
        target,
        sweep,
        v[46],
        v[47],
        v[49],
        v[50],
        v[51],
        v[52],
        v[53],
        noise ? v[54] : -1,
        v[56],
        v[73],
        v[74],
        wave ? v[75] : -1,
        width || noise || wave ? v[8] : -1,
        cursor,
        f.song,
        v[10],
        v[16],
        v[37],
        ...f.labels.slice(0, 4),
    ].join('|')
    if (signature !== prevPage) {
        prevPage = signature
        $('page').textContent = hints[0]
        $('intro').textContent = hints[1]
        $('cursor').textContent = cursor
        $('song').textContent = f.song || 'UNTITLED'
        const example =
            noise && seq
                ? 'noise-pairs'
                : wave && seq
                  ? 'synth-keys'
                  : f.song === 'PU1SWEEP'
                    ? 'pulse-sweep'
                    : f.song === 'KEYWAVES'
                      ? 'key-waves'
                      : ''
        const listen = document.querySelector('.compare-link')
        listen.href = 'Compare.html' + (example ? '#' + example : '')
        listen.title =
            noise && seq
                ? 'Compare the HISS keys with LSDj'
                : wave && seq
                  ? 'Compare all 16 starting synth banks with LSDj'
                  : example
                    ? 'Compare the original example with LSDj'
                    : 'Compare Nibble with LSDj'
        $('tempo').textContent = `${v[10]} BPM`
        $('dirty').hidden = !v[16] && !v[37]
        $('hints').innerHTML = hints
            .slice(2)
            .map(line => {
                const [a, b] = line.split('|')
                return `<div class="line"><span>${a}</span><span>${b}</span></div>`
            })
            .join('')
        for (let k = 0; k < 4; k++) {
            const dial = dials[k + 3]
            dial.querySelector('small').textContent = f.labels[k]
            dial.setAttribute('aria-label', 'Knob ' + (k + 1) + ', ' + (f.labels[k] || 'unused'))
        }
    }
    updateReadout()
    lcd.style.filter = f.light === 16 ? '' : `brightness(${0.45 + (0.55 * f.light) / 16})`
    if (f.labels[5] !== currentMessage) {
        currentMessage = f.labels[5]
        if (currentMessage && !canSave && currentMessage.startsWith('SAVED'))
            info('Storage unavailable. Export a copy to keep changes.')
    }
}
function dismiss() {
    if (modal.open && !usbBusy) modal.close()
}
modal.addEventListener('cancel', e => {
    if (usbBusy) e.preventDefault()
})
function dialog(title, markup, style = '') {
    modal.className = style
    $('modal-title').textContent = title
    body.innerHTML = markup
    body.scrollTop = 0
    if (!modal.open) modal.showModal()
}
$('close-dialog').onclick = dismiss
modal.addEventListener('click', e => {
    if (e.target !== modal) return
    const r = modal.getBoundingClientRect()
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dismiss()
})
modal.addEventListener('close', () => {
    body.textContent = ''
})
function updateReadout() {
    const text = current?.description || ''
    for (const id of ['lcd-text', 'large-description']) {
        const node = $(id)
        if (!node) continue
        if (node.textContent !== text) node.textContent = text
        node.hidden = !readerEnabled
    }
    const toggle = $('readout')
    if (toggle) {
        toggle.setAttribute('aria-pressed', String(readerEnabled))
        toggle.textContent = readerEnabled ? 'Hide LCD text' : 'Show LCD text'
    }
}
function announcePanel(text) {
    const el = $('large-announcement') || $('lcd-announcement')
    if (!el || !text) return
    // Replacing the text node also announces an explicit repeat request.
    el.replaceChildren(document.createTextNode(text))
}
function setReadout(on) {
    readerEnabled = on
    if (channel) channel({ type: 'reader', on })
    updateReadout()
    announcePanel(on ? current?.description : 'LCD announcements off')
}
function bindReadout() {
    const button = $('readout')
    if (!button) return
    button.onclick = () => setReadout(!readerEnabled)
    updateReadout()
}
$('screen').onclick = () => {
    dialog(
        'FM-1 display',
        '<canvas id="large-lcd" width="240" height="240" aria-label="FM-1 display" aria-describedby="large-description"></canvas>' +
            '<div class="read-controls"><button id="readout" type="button"></button><span>Press / to repeat the row</span></div>' +
            '<p class="lcd-summary" id="large-description" hidden></p>' +
            '<span class="visually-hidden" id="large-announcement" role="status" aria-live="polite" aria-atomic="true"></span>',
        'zoom',
    )
    $('large-lcd').getContext('2d').putImageData(image, 0, 0)
    bindReadout()
}
const commands = [
    'Axx|Start table 00–1F. A20 stops the table.',
    'Bxy|Either digit can play a note. B08 gives 53.3%, B88 gives 78.2%. For kits, x and y control left and right separately. A table jumps to y with chance x/16.',
    'Cxy|Arpeggiate the base note, +x and +y semitones. Zero in the last field gives a two-note figure.',
    'Dxx|Delay the note by xx ticks. A long delay holds the lane, which then catches up one step per tick.',
    'Exy|Set amplitude x. Hold at y = 0 or 8, fall at 1–7 or rise at 9–F. Restarts a pulse or noise length gate. WAV accepts 00–03.',
    'Fxy|Set PU2 transpose and pulse detune. On WAV, shift the frame by a signed byte. F00 keeps the frame. With two shapes on the LCD, FX opens the destination. On KIT, seek by signed blocks. Beyond ±16, each extra step moves two blocks.',
    'Gxx|Select groove 00–1F for this lane or table.',
    'Hxy|H0y jumps to row y in the next phrase. Otherwise loop x times to y. HFF stops. In tables, H0y loops its own column forever. Pitch follows A.',
    'Kxx|Kill the note after xx ticks. K00 is immediate.',
    'Lxx|Slide to the note. Larger values are slower. Duration uses ticks in TICK mode, fast updates otherwise. Rounding can add an update.',
    'Mxy|Set left and right master levels. 0–7 are absolute and 8–F are relative.',
    'Oxx|00 off, 01 left, 02 right, 03 both.',
    'Pxx|Signed pitch bend. In STEP mode it changes pitch immediately. On noise, repeat a shape change.',
    'Rxy|Retrigger with signed volume change x. Zero y strikes once. Otherwise repeat every 1 + (y − 1) × (RATE + 1) ticks. R80–R8E restart the timer every 1–15 fast interrupts. K4 shows the rate in Hz. R8F restores free running.',
    'Sxy|On PU1, add each digit independently to the sweep setting. Pace wraps at 8 and the low digit at 16. On NOI, change the shape by a signed amount. On KIT, x moves the loop start and y adjusts the length. Both are signed digits.',
    'Txx|Set tempo. 28–FF gives 40–255 BPM. 00–27 gives 256–295 BPM.',
    'Vxy|Vibrato speed x and depth y. V00 is the shallowest setting. The instrument sets direction and shape.',
    'Wxy|Pulse duty 00–03, or synth speed x and last frame y. Zero leaves that wave setting unchanged.',
    'Zxy|Repeat the previous command with an offset up to x and y per digit. D02 then Z01 delays a note two or three ticks. Another Z01 uses D02 again.',
]
function table(lines) {
    return `<table>${lines.map(l => '<tr><td>' + l.replace('|', '</td><td>') + '</td></tr>').join('')}</table>`
}
const guideTabs = [
    [
        'Play',
        `<h3>Make a first phrase</h3>
        <p>Press PLAY to hear the sound check, then stop it. Choose New for an empty song. Press REC and play several keys. Each press writes a note and advances a step. Press REC again, then PLAY.</p>
        <h3>Build an arrangement</h3>
        <p>One phrase holds 16 steps. SEQ opens its chain. Turn SELECT to row 1, turn K1 once to reuse phrase 00, then turn K2 up seven steps. Return to row 0 and play the chain with SEL + PLAY. The second pass is now a fifth higher.</p>
        <p>HOME opens the song. Each lane loops independently through a contiguous block of chains. Reusing a number links the same material. Use SEL + EDIT before making an independent variation.</p>
        <h3>Shape a sound</h3><p>ENV edits a patch. ARP opens its table. The white mark follows its envelope, gold follows pitch and A, and cyan follows B. Tap ARP to switch the command knobs and key LEDs between A and B. H jumps in its own column. G clocks both. Hold a key to preview changes.</p>
        <h3>Use the keys as pads</h3>
        <p>Hold SEQ and tap white keys to stamp or erase the last note. Hold SEL and tap two white keys to select a range. A black key selects, mutes or solos a track. The last two are undo and redo. Click Hold a modifier to keep a button down with one hand.</p>
        <h3>Keep your work</h3><p>SAVE writes to a browser-local slot when playback is stopped. Export a .nib project for a portable copy. The user sample bank is shared across songs. Export it separately if you use it.</p>`,
    ],
    [
        'Keys',
        table([
            'Space / Enter|Play or stop / arm recording',
            'Shift / backtick|Hold SEL / hold SEQ. Tap for help or chain.',
            'Z X C V B N M|White keys F3–E4',
            'S D F H J|Sharps in the lower octave',
            'Q W E R T Y U I O|White keys F4–G5',
            '2 3 4 6 7 9|Sharps in the upper octave',
            '↑ ↓ / ← →|Move SELECT / change channel',
            '− + / [ ]|PRESETS / octave down or up',
            ', .|Previous or next main page',
            'Esc|All notes off, or close an open guide',
            '⌘ or Ctrl + Z|Undo. Add Shift to redo.',
            '⌘ or Ctrl + S|Save to a local slot',
            'Backspace|Clear the row or selection',
            '/|Read the current row through your screen reader',
            '\\|Toggle LCD text and screen reader announcements',
            '?|Open this guide',
        ]) +
            '<p>Scroll or drag a knob vertically. Click its left or right half for a single step. The arrow keys work on focused knobs. On a touch device, use the SEL or SEQ latch to free your hand.</p>',
    ],
    [
        'Panel',
        table([
            'HOME / SEQ / EDIT|Song / chain / phrase',
            'ENV / ARP / LFO|Instrument / table / groove',
            'FX|Follow a PU1 sweep to its patch or a WAV offset to its frame. Otherwise opens synth, waveform or word.',
            'GLO|Project. Tap again in time for tempo.',
            'SEL + GLO / SAVE|Mixer / files',
            'SEL + PLAY|Loop this phrase, or this chain on the chain page',
            'SEL + SEQ|Live scenes. Use white keys to cue, double-tap for a phrase boundary.',
            'SEL + REC|Insert K00 note off, or queue a lane stop in live mode',
            'SEL + ENV / LFO|Copy / paste the selected rows',
            'SEL + FX / EDIT|Clear / clone or allocate',
            'SEL + ARP|Link a table, apply a groove, or mute a lane',
            'SEL + OCT− / OCT+|Undo / redo',
            'SEL + HOME|Bookmark a song row or open help elsewhere',
            'SEL + SELECT|Move four rows or seek a song bookmark',
            'SEL + ALGORITHM|Tempo',
            'SEL + PRESETS|Step recording stride',
            'SEL + K1–4|Change a high digit or move a note by an octave',
        ]),
    ],
    [
        'Sound',
        `<h3>Play with the FM-1 keys</h3>
        <p>Open GLO and turn SELECT to row 3. K1 chooses FIXED, PLAY or WRITE velocity. PLAY follows the strike for monitoring. WRITE can also write an E command on pulse and noise. On the simulator click closer to the bottom of a key for a stronger attack.</p>
        <p>K2 enables pressure vibrato on the sounding key of each track. On the FM-1, lean into a sustained note in the lower 20 keys. In the player, use a pressure-sensitive pen or touch screen. For a steady test tone, select PU1 in Bit Test, open ENV, turn SELECT to row 2 and change ENV 1 from C2 to C0.</p>
        <p>Hold A4, turn ALGORITHM to PU2 and choose preset 00. Hold F4 too. You can lean on either note independently. Tap C4 and release it to return to F4. Overlapping keys work this way when auditioning pulse and wave sounds outside record mode.</p>
        <h3>Listen to the four voices</h3>
        <p>PU1 has a sweep circuit. PU2 can have a separate tuning. NOI shows 15-bit noise as two hex digits and the 7-bit cycle as a note. Choose ENV and turn K2 in row 1. K1 in Phrase reaches all 120 noise positions. FREE changes pitch without resetting the register on every change. SAFE restarts it. Row 3 K1 controls chain transposition.</p>
        <p>On WAV, press ENV and select the first group. With recording off, play the pitch you want to use. Hold SEQ and compare the 16 white keys. K3 in Manual gives you individual frames. Once, Loop and Ping-pong give you synth banks instead. OCT− and OCT+ change banks. Each tap sets the patch. Release SEQ and press FX twice to draw the selected wave.</p>
        <p>Choose New → Pulse Sweep. One C4 rises, falls, rises again and holds. Use SELECT to visit rows 00, 04, 08 and 0C. The PU1 display shows the sweep register before and after each S command. Change its low digit with K4 or hold SEL for the high digit. FX goes straight to the patch that supplies the starting sweep. EDIT brings you back.</p>
        <p>Choose New → Key Waves to play a triangle and a ramp on one note. Select row 08 on the WAV phrase to see both shapes. Turn K4 for a different offset. With both shapes visible, FX opens the target frame and EDIT returns to the row.</p>
        <p>On other WAV rows, FX opens the synth. Adjust the start and end of a 16-frame morph. FX again opens a single 32-point waveform. SELECT moves along it and K1 draws. To hold the shape, press ENV, choose MAN with K3 on row 1 and select the frame with K1 on row 2. Regenerating the bank overwrites hand edits. In a table, WAV volume uses the low two bits of the amplitude digit. Use 0, 1, 2 and 3 for silent, quarter, half and full.</p>
        <p>On Wave, hold SEQ and use white keys 0–F as levels. SEQ with OCT− or OCT+ goes to the first or second half. To draw a ramp, hold SEL, tap the start and turn SELECT to the end. Release SEL and hold SEQ while tapping the final level. You can also copy up to 32 samples with SEL + ENV and paste with SEL + LFO. Use SEL + OCT− to undo.</p>
        <h3>Restart the oscillator</h3>
        <p>Put R80 on a low sustained pulse. The timer starts again 358 times a second. Turn K4 to slow it down. The display shows the rate. At R8F it runs freely again. The effect can carry through a tie. Try changing the chip with GLO row 4 K4 and restarting playback. A low note can sound higher on Color.</p>
        <h3>Play two drum hits on one lane</h3>
        <p>On WAV, pick instrument 04 with PRESETS. Play the lower 15 keys for A, the upper 12 for B. K1 and SEL + K1 combine them into a single two-digit note. ENV row 1 K3 sets the clipping curve. Row 2 sets banks, half speed and tuning. Rows 3 and 4 set each slice in 32-sample blocks. ON repeats that slice. ATK plays from the start before looping it.</p>
        <p>Try instrument 0B after importing a user bank. Export the bank separately with any project that uses it.</p>`,
    ],
    [
        'Commands',
        `<p>Turn K3 to choose a command and K4 for its hexadecimal value. SEL + K4 changes the high digit. With B selected, read the percentage on the last line. Stop and play again for a different pass.</p>${table(commands)}`,
    ],
    [
        'Files',
        `<h3>Local projects</h3><p>Open and export .nib files directly. The four A–D slots live in this browser profile and can disappear when site data is cleared or this page moves. SAVE never writes to an attached instrument.</p>
       <h3>USB transfer</h3><p>With Nibble already installed, stop the FM-1, release the keys and connect it over USB. Open → FM-1 transfer lets you back up slots, open one here, or send the current project or shared user kit. Writing requires confirmation. The song playing in the editor stays separate from the saved file.</p>
       <h3>Cartridge projects</h3><p>Import a supported LSDj save or .lsdsng project and check the conversion notes. For LSDj 9.4.2, export a new .sav with the current song and any local slots you choose. Your .nib project and .nbk samples preserve the FM-1 settings and user kit.</p>
       <h3>Samples</h3><p>Use Open to build a bank of up to 15 short sounds, 32,576 mono samples total. Choose WAV and PRESETS 0B to play the user kit. The left 15 keys select kit A, the remaining 12 select kit B. K1 and SEL + K1 address either side.</p><p>Import LSDj accepts a standalone 16 KiB .kit. Load your bank first, then open the .sav or .lsdsng and choose its cartridge number. The USER slot is shared by all songs. Save a separate .nbk backup. Export → LSDj kit writes a .kit with each hit padded to 32 samples.</p>
       <h3>Timing</h3><p>GLO row 4 K4 chooses the default DMG timer, CGB or EXACT. DMG and CGB follow the tracker interrupt grid with two different starting phases for length and sweep. On DMG the first short gate can take an extra length clock, making length 01 unexpectedly long. Choose CGB or EXACT for a short first gate.</p>
       <h3>Render</h3><p>Export the stereo mix, a single track, or a six-channel WAV with the stereo mix and all four voices. GLO row 5 sets the stem level and PRE or POST behavior. A separate engine runs at 44.1 kHz with the song’s internal clock and full master gain.</p>`,
    ],
]
function guide(tab = 0) {
    dialog(
        'Player’s guide',
        `<nav>${guideTabs.map(([name], i) => `<button class="${i === tab ? 'primary' : ''}">${name}</button>`).join('')}</nav><div>${guideTabs[tab][1]}</div>`,
        'large',
    )
    body.querySelectorAll('nav button').forEach((el, i) => (el.onclick = () => guide(i)))
    if (tab === 1) {
        body.insertAdjacentHTML(
            'beforeend',
            '<button type="button" id="readout"></button><p>Show the current row under the keyboard and send edits to your screen reader. This runs locally.</p>',
        )
        bindReadout()
    }
}
$('guide').onclick = () => guide()
$('about').onclick = () =>
    dialog(
        'Nibble 1.0 RC1',
        `<p>Independent FM-1 firmware and offline simulator. The tracker, synthesizer, user interface and save format run from the same C sources.</p>
<p>Tested against LSDj 9.4.2 running on SameBoy and measured against DMG-01 test tones. FM-1 hardware testing is pending. No cartridge software or cartridge samples are included. <a target="_blank" rel="noopener" href="Compare.html">Listen to the A/B tests</a> in the full release.</p>
<p class="fine">Built on <a target="_blank" rel="noopener" href="https://github.com/tidelands/fm1-base">fm1-base</a> and <a target="_blank" rel="noopener" href="https://github.com/hugelton/felucca-bsp">felucca-bsp</a>. Barlow by Jeremy Tribby. See the accompanying source and notices for licensing.</p>
<p class="fine">${mode || 'Audio idle'} · 44.1 kHz · 240 × 240 LCD</p>`,
    )
