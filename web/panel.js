// SPDX-License-Identifier: MPL-2.0
const pads = [],
    switches = [],
    dials = [],
    activeInputs = new Map(),
    downCounts = new Map()
const shortLabels = ['PU1', 'PU2', 'WAV', 'NOI', 'M1', 'M2', 'M3', 'M4', 'SOLO', 'UNDO', 'REDO']
const shortActions = [
    'Select pulse 1',
    'Select pulse 2',
    'Select wave',
    'Select noise',
    'Mute pulse 1',
    'Mute pulse 2',
    'Mute wave',
    'Mute noise',
    'Solo track',
    'Undo',
    'Redo',
]
const switchActions = [
    'Synth / wave editor',
    'Help or hold for shortcuts',
    'Instrument',
    'Groove',
    'Phrase',
    'Project / tap tempo',
    'Song',
    'Save to a slot',
    'Table',
    'Chain or hold to stamp steps',
    'Start / stop',
    'Arm recording',
    'Octave down',
    'Octave up',
]
const mapKeys = new Map(Array.from(keyLetters, (c, i) => [/\d/.test(c) ? 'Digit' + c : 'Key' + c, i]))
let showLetters = true,
    locked = -1
const dialAngles = [0, 0, 0, -36, 22, -12, 42]
function dialTurn(id, n) {
    if (!n) return
    const el = dials[id]
    if (id < 0) {
        master = Math.max(0, Math.min(4096, master + 80 * n))
        send({ type: 'master', value: master })
        setDialAngle(id)
    } else {
        dialAngles[id] += n * 12
        send({ type: 'dial', id, n })
        setDialAngle(id)
    }
    el.classList.add('on')
    clearTimeout(el.timer)
    el.timer = setTimeout(() => el.classList.remove('on'), 160)
}
function setDialAngle(id) {
    const angle = id < 0 ? (master / 4096) * 270 - 135 : dialAngles[id]
    dials[id].style.setProperty('--angle', `${angle}deg`)
}
function makeDial(parent, label, id) {
    const b = document.createElement('button')
    b.type = 'button'
    b.className = 'dial'
    b.dataset.enc = id
    b.setAttribute('aria-label', label + ' encoder')
    b.innerHTML =
        `<span>${label}</span><span class="dial-face"><i class="marker"></i></span>` +
        (id >= 3 ? '<small>–</small>' : '')
    b.title = label + ' · Drag up or down, scroll, or click the left or right half'
    let drag = null,
        distance = 0
    b.onpointerdown = e => {
        if (e.button !== 0) return
        e.preventDefault()
        enable()
        b.setPointerCapture(e.pointerId)
        drag = { x: e.clientX, y: e.clientY, id: e.pointerId, turns: 0, didMove: false }
    }
    b.onpointermove = e => {
        if (!drag || drag.id !== e.pointerId) return
        const n = Math.trunc((drag.y - e.clientY + (e.clientX - drag.x) * 0.5) / 5)
        if (n !== drag.turns) {
            dialTurn(id, n - drag.turns)
            drag.turns = n
            drag.didMove = true
        }
    }
    b.onpointerup = e => {
        if (!drag || drag.id !== e.pointerId) return
        if (!drag.didMove) {
            const r = b.getBoundingClientRect()
            dialTurn(id, e.clientX < r.left + r.width / 2 ? -1 : 1)
        }
        drag = null
    }
    b.onpointercancel = () => {
        drag = null
    }
    b.onwheel = e => {
        e.preventDefault()
        const dy = e.deltaY || e.deltaX
        if (dy * distance < 0) distance = 0
        distance -= dy
        if (Math.abs(distance) >= 5 || e.deltaMode !== 0) {
            dialTurn(id, Math.sign(distance))
            distance = 0
        }
    }
    b.onkeydown = e => {
        if (['ArrowRight', 'ArrowUp', 'ArrowLeft', 'ArrowDown'].includes(e.key)) {
            e.preventDefault()
            e.stopPropagation()
            dialTurn(id, ['ArrowLeft', 'ArrowDown'].includes(e.key) ? -1 : 1)
        }
    }
    b.onclick = e => {
        if (e.detail === 0) dialTurn(id, e.shiftKey ? -1 : 1)
    }
    dials[id] = b
    setDialAngle(id)
    $(parent).append(b)
}
function down(source, kind, id, v = 111, p = 0) {
    if (activeInputs.has(source)) return
    const token = kind + id
    const count = downCounts.get(token) || 0
    activeInputs.set(source, { kind, id, token })
    downCounts.set(token, count + 1)
    if (count) return
    const el = kind === 'b' ? switches[id] : pads[id]
    el?.classList.add('down')
    send(kind === 'b' ? { type: 'b', id, on: true } : { type: 'k', id, v, p })
}
function up(source) {
    const event = activeInputs.get(source)
    if (!event) return
    activeInputs.delete(source)
    const { kind, id, token } = event
    const count = (downCounts.get(token) || 1) - 1
    if (count) {
        downCounts.set(token, count)
        return
    }
    downCounts.delete(token)
    ;(kind === 'b' ? switches[id] : pads[id])?.classList.remove('down')
    send(kind === 'b' ? { type: 'b', id, on: false } : { type: 'k', id, v: 0 })
}
function clickPad(kind, id, delay = 45) {
    const source = Symbol()
    down(source, kind, id)
    setTimeout(() => up(source), delay)
}
function setLock(id) {
    const previous = locked
    if (locked >= 0) up('latch')
    locked = id === previous ? -1 : id
    if (locked >= 0) down('latch', 'b', locked)
    $('hold-sel').setAttribute('aria-pressed', locked === 1)
    $('hold-seq').setAttribute('aria-pressed', locked === 9)
    switches[1].classList.toggle('held', locked === 1)
    switches[9].classList.toggle('held', locked === 9)
}
function allUp() {
    if (locked >= 0) setLock(-1)
    for (const id of [...activeInputs.keys()]) up(id)
}
function panic() {
    allUp()
    send({ type: 'panic' })
}
function bindPad(el, kind, id) {
    const key = kind === 'k'
    el.onpointerdown = e => {
        if (e.button !== 0) return
        e.preventDefault()
        el.setPointerCapture(e.pointerId)
        const bounds = el.getBoundingClientRect()
        const vel = key
            ? Math.max(15, Math.min(127, Math.round(52 + ((e.clientY - bounds.top) / bounds.height) * 82)))
            : 127
        down('p' + e.pointerId, kind, id, vel)
    }
    el.onpointermove = e => {
        const src = 'p' + e.pointerId
        const previous = activeInputs.get(src)
        if (!previous || !key) return
        let over = document.elementFromPoint(e.clientX, e.clientY)?.closest('.key')
        if (over && Number(over.dataset.key) !== previous.id) {
            up(src)
            down(src, 'k', Number(over.dataset.key), 111)
        } else if (
            previous.id < 20 &&
            e.pressure > 0 &&
            (e.pointerType === 'pen' || e.pointerType === 'touch')
        ) {
            send({
                type: 'k',
                id: previous.id,
                v: 110,
                p: Math.min(1000, Math.round(e.pressure * 1000)),
                pressure: true,
            })
        }
    }
    el.onpointerup = el.onpointercancel = el.onlostpointercapture = e => up('p' + e.pointerId)
    el.onclick = e => {
        if (e.detail === 0) clickPad(kind, id)
    }
    el.oncontextmenu = e => {
        e.preventDefault()
        if (!key && (id === 1 || id === 9)) setLock(id)
    }
}
function makeButton(id) {
    const name = nameMap[id]
    const b = document.createElement('button')
    b.className = 'switch'
    b.dataset.button = name
    b.innerHTML = id === 10 ? 'PLAY<br>STOP' : name
    b.title = name + ' · ' + switchActions[id]
    b.setAttribute('aria-label', name)
    bindPad(b, 'b', id)
    switches[id] = b
    $(id > 11 ? 'octave' : 'switches').append(b)
}
function makeKey(id, i, short) {
    const key = document.createElement('button')
    key.className = 'key'
    key.dataset.key = id
    const x = short ? [1, 2, 3, 5, 6, 8, 9, 10, 12, 13, 15][i] : i + 0.5
    key.style.left = x * 6.25 - 2.44 + '%'
    key.innerHTML = `<i class="led"></i><small>${keyLetters[id]}</small><span>${short ? shortLabels[i] : i.toString(16).toUpperCase()}</span>`
    key.meta = short ? shortActions[i] : 'Row ' + i.toString(16).toUpperCase()
    key.level = short ? -1 : i
    key.index = id
    bindPad(key, 'k', id)
    pads[id] = key
    $(short ? 'shortkeys' : 'longkeys').append(key)
}
function keyCaps() {
    if (!state) return
    for (const key of pads) {
        const n = key.index,
            k = keyLetters[n],
            note = labelKey(Math.min(127, 53 + n + state[14] * 12))
        key.querySelector('small').textContent = showLetters ? k : note
        if (key.level >= 0) key.querySelector('span').textContent = key.level.toString(16).toUpperCase()
        key.title = `${note} · ${k} on keyboard · SEL + key for ${key.meta.toLowerCase()}`
        if (state[0] === 3 && state[52] >= 0 && (state[33] & 514) === 512 && key.level >= 0) {
            const width = pulseWidths[key.level & 3],
                pitch = 'C' + (2 + (key.level >> 2))
            key.querySelector('small').textContent = showLetters ? k : pitch
            key.title =
                (state[8] ? 'Set patch width ' : 'Play ' + pitch + ' and set patch width ') +
                width +
                ' · ' +
                k
        }
        if (state[0] === 3 && state[53] >= 0 && (state[33] & 514) === 512 && key.level >= 0) {
            key.querySelector('span').textContent = String(key.level + 1)
            const data = noisePair(state, key.level)
            key.querySelector('small').textContent = showLetters ? k : data.label
            key.title =
                (state[8] ? 'Select ' : 'Play and select ') +
                data.length +
                ' noise ' +
                data.label +
                ' · NR43 ' +
                data.register +
                ' · ' +
                k
        }
        if (state[0] === 3 && state[73] >= 0 && (state[33] & 514) === 512 && key.level >= 0) {
            const manual = state[73] === 0
            const number = hex((manual ? state[74] & 240 : 0) + key.level)
            const pitch = labelKey(state[75])
            key.querySelector('small').textContent = showLetters ? k : pitch
            key.querySelector('span').textContent = number
            key.title =
                (state[8] ? 'Set ' : 'Play and set ') +
                (manual ? 'wave frame ' : 'synth bank ') +
                number +
                ' · ' +
                waveModes[state[73]] +
                ' · ' +
                pitch +
                ' · ' +
                k
        }
        if (state[0] === 7 && key.level >= 0) {
            const digit = key.level.toString(16).toUpperCase()
            const sample = ((state[1] & 16) + key.level).toString(16).toUpperCase().padStart(2, '0')
            key.title =
                state[33] & 2
                    ? `Select sample ${sample} · ${k}`
                    : state[33] & 512
                      ? `Write level ${key.level} (hex ${digit}) · ${k}`
                      : `${note} · ${k} · SEL for sample ${sample} · SEQ for level ${key.level}`
        }
        key.setAttribute('aria-label', key.title)
    }
    $('mapping').setAttribute('aria-pressed', showLetters)
    $('mapping').querySelector('span').textContent = showLetters ? 'Key labels' : 'Note names'
}
function makeChannel(name, i) {
    const icon = [
        'M0 14h4V3h8v11h12V3h6',
        'M0 14h4V3h4v11h12V3h4v11h6',
        'M0 8q4-12 8 0t8 0t8 0t8 0',
        'M0 9h2V4h2v9h3V1h2v6h4v6h2V4h3v7h3V2h3v8h2v4h2V6h2',
    ][i]
    const b = document.createElement('button')
    b.innerHTML = `<svg viewBox="0 0 30 16" fill="none" stroke="currentColor" stroke-width="2.15"><path d="${icon}"/></svg>${name}`
    b.title = ['Pulse 1 with sweep', 'Pulse 2', 'Wave, kit or speech', 'Noise'][i]
    b.onclick = () => {
        if (state && state[2] !== i) dialTurn(1, i - state[2])
    }
    $('channels').append(b)
}
;[
    ['MASTER', -1],
    ['SELECT', 0],
    ['PRESETS', 2],
    ['ALGORITHM', 1],
].forEach(([n, i]) => makeDial('controls-left', n, i))
for (let k = 0; k < 4; k++) makeDial('controls-right', 'KNOB ' + (k + 1), k + 3)
nameMap.forEach((_, i) => makeButton(i))
whites.forEach((v, i) => makeKey(v, i, false))
blacks.forEach((v, i) => makeKey(v, i, true))
trackNames.forEach(makeChannel)
$('hold-sel').onclick = () => setLock(1)
$('hold-seq').onclick = () => setLock(9)
$('panic').onclick = panic
$('mapping').onclick = () => {
    showLetters = !showLetters
    keyCaps()
}
