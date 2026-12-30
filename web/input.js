// SPDX-License-Identifier: MPL-2.0
function chord(name) {
    const source = Symbol(),
        second = Symbol()
    down(source, 'b', 1)
    down(second, 'b', nameMap.indexOf(name))
    up(second)
    up(source)
}
function pageMove(d) {
    if (!state) return
    const buttons = [6, 9, 4, 2, 8, 3, 0, 0, 5]
    const next = (Math.min(state[0], 8) + d + 9) % 9
    if (next === 7 && state[0] !== 6) {
        clickPad('b', 0)
        setTimeout(() => clickPad('b', 0), 90)
    } else clickPad('b', buttons[next])
}
const buttonKeys = {
    Space: 10,
    Enter: 11,
    Backquote: 9,
    ShiftLeft: 1,
    ShiftRight: 1,
    BracketLeft: 12,
    BracketRight: 13,
    Home: 6,
    End: 4,
}
const turnKeys = {
    ArrowUp: [0, -1],
    ArrowDown: [0, 1],
    ArrowLeft: [1, -1],
    ArrowRight: [1, 1],
    Equal: [2, 1],
    Minus: [2, -1],
}
let tabFocus = false
window.addEventListener(
    'pointerdown',
    () => {
        tabFocus = false
    },
    true,
)
window.addEventListener('keydown', e => {
    if (e.code === 'Tab') {
        tabFocus = true
        return
    }
    if (e.isComposing || e.defaultPrevented) return
    if (modal.open && (!modal.classList.contains('zoom') || e.code === 'Escape')) return
    if (e.metaKey || e.ctrlKey) {
        if (e.code === 'KeyS') {
            e.preventDefault()
            if (!e.repeat) clickPad('b', 7)
        }
        if (e.code === 'KeyZ') {
            e.preventDefault()
            if (!e.repeat) chord(e.shiftKey ? 'OCT+' : 'OCT-')
        }
        if (e.code === 'KeyO') {
            e.preventDefault()
            if (!e.repeat) openMenu()
        }
        return
    }
    if (e.altKey) return
    if (e.key === 'Escape') {
        e.preventDefault()
        panic()
        return
    }
    if (e.key === '/' || e.key === '\\') {
        e.preventDefault()
        if (e.repeat) return
        if (e.key === '/') announcePanel(current?.description)
        else setReadout(!readerEnabled)
        return
    }
    if (e.key === '?') {
        e.preventDefault()
        guide()
        return
    }
    if (e.code === 'Backspace') {
        e.preventDefault()
        if (!e.repeat) chord('FX')
        return
    }
    if (e.code === 'Comma' || e.code === 'Period') {
        e.preventDefault()
        if (!e.repeat) pageMove(e.code === 'Comma' ? -1 : 1)
        return
    }
    if (turnKeys[e.code]) {
        e.preventDefault()
        dialTurn(...turnKeys[e.code])
        return
    }
    if (
        tabFocus &&
        (e.key === 'Enter' || e.code === 'Space') &&
        e.target?.tagName === 'BUTTON' &&
        e.target.matches(':focus-visible')
    )
        return
    const id = buttonKeys[e.code],
        key = mapKeys.get(e.code)
    if (id === undefined && key === undefined) return
    e.preventDefault()
    if (e.repeat) return
    if (id !== undefined) down(e.code, 'b', id)
    else down(e.code, 'k', key, 112)
})
window.addEventListener('keyup', e => up(e.code))
window.addEventListener('blur', allUp)
window.addEventListener('pagehide', allUp)
window.addEventListener('beforeunload', e => {
    if (usbBusy || (state?.[16] && !exportedGeneration.has(state[17]))) {
        e.preventDefault()
        e.returnValue = ''
    }
})
function showMidi() {
    const list = Array.from(midiPorts.inputs.values())
    dialog(
        'MIDI input',
        '<p>Choose a keyboard or clock source. Incoming messages use the FM-1 USB input. Playback sends no MIDI. File transfer uses a separate USB connection.</p><label>Input<select id="source"></select></label><p class="fine">In GLO, choose OMNI for the current track or CH 1–4 for separate tracks. Choose USB sync for incoming clock.</p><div class="end"><button class="primary" id="use-midi">Apply</button></div>',
    )
    const sel = $('source')
    sel.add(new Option('Off', ''))
    for (const input of list)
        sel.add(new Option(input.name || 'MIDI input', input.id, false, input.id === selectedMidi?.id))
    if (!list.length)
        body.querySelector('p').textContent =
            'No MIDI inputs are connected. You can still use the screen or computer keyboard.'
    $('use-midi').onclick = async () => {
        if (selectedMidi) selectedMidi.onmidimessage = null
        selectedMidi = midiPorts.inputs.get(sel.value) || null
        if (selectedMidi) {
            await enable()
            selectedMidi.onmidimessage = ({ data }) => {
                const [s, a = 0, b = 0] = data
                if (s < 0x80 || (s >= 0xf0 && s < 0xf8)) return
                const valid = s >= 0xf8 ? 15 : s >> 4
                send({ type: 'midi', packet: (valid | (s << 8) | (a << 16) | (b << 24)) >>> 0 })
            }
        }
        $('midi').classList.toggle('on', !!selectedMidi)
        $('midi').querySelector('span').textContent = selectedMidi ? 'MIDI active' : 'MIDI in'
        dismiss()
    }
}
$('midi').onclick = async () => {
    if (!navigator.requestMIDIAccess) {
        dialog(
            'MIDI input',
            '<p>Web MIDI is unavailable in this browser. Chrome and Edge can use it where supported. All 27 keys also work with the computer keyboard.</p>',
        )
        return
    }
    try {
        midiPorts = await navigator.requestMIDIAccess({ sysex: false })
        showMidi()
    } catch {
        dialog(
            'MIDI input',
            '<p>This page couldn’t access MIDI. Check browser permissions or use the computer keyboard.</p>',
        )
    }
}
