// SPDX-License-Identifier: MPL-2.0
const $ = id => document.getElementById(id)
const iconPaths = {
    plus: 'M12 5v14M5 12h14',
    folder: 'M3 6a2 2 0 012-2h5l3 3h6a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2z M3 10h18',
    export: 'M4 14v5a1 1 0 001 1h14a1 1 0 001-1v-5M12 15V3M7 8l5-5 5 5',
    book: 'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5Q16 3 12 6v14',
    volume: 'M3 9h4l5-5v16l-5-5H3zM16 9a5 5 0 010 6M19 5a10 10 0 010 14',
    quiet: 'M3 9h4l5-5v16l-5-5H3zM17 9l5 6M22 9l-5 6',
    keys: 'M2 5h20v14H2zM5 9h1m3 0h1m3 0h1m3 0h1M5 12h1m3 0h1m3 0h1m3 0h1M8 15h8',
    close: 'M6 6l12 12M18 6L6 18',
    stop: 'M5 5h14v14H5z',
    lock: 'M6 10h12v11H6zM8 10V7a4 4 0 118 0v3M12 14v3',
    midi: 'M22 12a10 10 0 11-20 0 10 10 0 0120 0M6 12h.1M18 12h.1M8 8h.1M16 8h.1M12 6h.1M10 22v-4h4v4',
}
function icon(name) {
    return `<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${iconPaths[name]}"></path></svg>`
}
document.querySelectorAll('i[data-icon]').forEach(el => (el.innerHTML = icon(el.dataset.icon)))
const nameMap = [
    'FX',
    'SEL',
    'ENV',
    'LFO',
    'EDIT',
    'GLO',
    'HOME',
    'SAVE',
    'ARP',
    'SEQ',
    'PLAY',
    'REC',
    'OCT-',
    'OCT+',
]
const whites = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26]
const blacks = [1, 3, 5, 8, 10, 13, 15, 17, 20, 22, 25]
const keyLetters = 'ZSXDCFVBHNJMQ2W3E4RT6Y7UI9O'
const trackNames = ['PU1', 'PU2', 'WAV', 'NOI']
const colors = ['#d1fa70', '#85e3dc', '#c5acf8', '#ffbb70']
const hex = n => (n === 255 ? '--' : n.toString(16).toUpperCase().padStart(2, '0'))
const noteNames = 'C C♯ D D♯ E F F♯ G G♯ A A♯ B'.split(' ')
const labelKey = n => noteNames[n % 12] + (Math.floor(n / 12) - 1)
const lcd = $('lcd'),
    ctx = lcd.getContext('2d', { alpha: false }),
    image = ctx.createImageData(240, 240)
const modal = $('modal'),
    body = $('dialog-body')
let wasm,
    preview,
    flash = null,
    current = null,
    state = null,
    context = null,
    gain = null,
    output = null
let master = 3090,
    muted = false,
    channel = null,
    starting = null,
    mode = '',
    canSave = false,
    toastTimeout
let currentMessage = '',
    pending = [],
    requestId = 0,
    callbacks = new Map()
let readerEnabled = false
let selectedMidi = null,
    midiPorts = null
function toast(text) {
    $('toast').textContent = text
    $('toast').classList.add('show')
    clearTimeout(toastTimeout)
    toastTimeout = setTimeout(() => $('toast').classList.remove('show'), 2300)
}
function info(text) {
    $('status').textContent = text
}
function showSound() {
    const button = $('audio')
    const enabled = context?.state === 'running' && output
    const label = !enabled ? 'Enable sound' : muted ? 'Muted' : 'Sound on'
    button.classList.toggle('on', !!enabled && !muted)
    button.innerHTML = `<i>${icon(muted ? 'quiet' : 'volume')}</i><span>${label}</span>`
    button.title = enabled ? (muted ? 'Unmute' : 'Mute audio') : label
    button.setAttribute('aria-label', button.title)
}
function asBase64(bytes) {
    if (!bytes) return null
    let s = ''
    for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode(...bytes.subarray(i, i + 8192))
    return btoa(s)
}
const fromBase64 = s => (s ? Uint8Array.from(atob(s), a => a.charCodeAt(0)) : null)
const STORE = 'nibble.fm1.v1'
function loadFlash() {
    try {
        localStorage.setItem(STORE + '.probe', '1')
        localStorage.removeItem(STORE + '.probe')
        canSave = true
        const data = localStorage.getItem(STORE)
        if (!data) return null
        const j = JSON.parse(data)
        return { area: fromBase64(j.area), objects: j.objects.map(fromBase64) }
    } catch {
        canSave = false
        info('Local storage unavailable. Export a project file to keep changes.')
        return null
    }
}
function keepFlash(value) {
    flash = value
    try {
        const data = { area: asBase64(flash.area), objects: flash.objects.map(asBase64) }
        localStorage.setItem(STORE, JSON.stringify(data))
        canSave = true
        info('Saved in this browser. Export a project file for a portable copy.')
    } catch {
        canSave = false
        info('Browser storage is unavailable. Export your work to keep it.')
        toast('Memory only. Export before closing.')
    }
}
function paint(pixels) {
    const dst = image.data
    for (let i = 0, j = 0; i < pixels.length; i += 2, j += 4) {
        const c = (pixels[i] << 8) | pixels[i + 1]
        dst[j] = ((c >> 8) & 248) | (c >> 13)
        dst[j + 1] = ((c >> 3) & 252) | ((c >> 9) & 3)
        dst[j + 2] = ((c << 3) & 248) | ((c >> 2) & 7)
        dst[j + 3] = 255
    }
    ctx.putImageData(image, 0, 0)
    $('large-lcd')?.getContext('2d').putImageData(image, 0, 0)
}
function receive(data) {
    if (data.type === 'announcement') {
        if (readerEnabled) announcePanel(data.text)
        return
    }
    if (data.type === 'error') {
        console.error(data.reason, data.stack)
        info('Audio halted. ' + data.reason)
        toast('Audio stopped')
    }
    if (data.type === 'screen') {
        if (data.flash) keepFlash(data.flash)
        if (data.pixels) paint(data.pixels)
        current = data
        state = data.state
        updatePanel()
    } else if (callbacks.has(data.request)) {
        const done = callbacks.get(data.request)
        callbacks.delete(data.request)
        done(data)
    }
}
async function startSound() {
    const Audio = window.AudioContext || window.webkitAudioContext
    if (!Audio) throw Error('Web Audio is unavailable in this browser.')
    if (!context) {
        try {
            context = new Audio({ sampleRate: 44100, latencyHint: 'interactive' })
        } catch {
            context = new Audio()
        }
        context.onstatechange = showSound
    }
    const released = context.resume().catch(() => {})
    await ready
    gain = context.createGain()
    gain.gain.value = muted ? 0 : 1
    gain.connect(context.destination)
    if (context.audioWorklet && window.AudioWorkletNode) {
        const js = $('machine').textContent + '\n' + $('sound-processor').textContent
        const uri = 'data:text/javascript;base64,' + asBase64(new TextEncoder().encode(js))
        try {
            await context.audioWorklet.addModule(uri)
            output = new AudioWorkletNode(context, 'nibble-fm1', {
                numberOfInputs: 0,
                numberOfOutputs: 1,
                outputChannelCount: [2],
                processorOptions: { wasm: rawWasm, flash, master },
            })
            output.port.onmessage = e => receive(e.data)
            output.onprocessorerror = () => {
                info('The audio processor stopped. Reopen the simulator to restart it.')
                toast('Audio processor stopped')
            }
            channel = m => output.port.postMessage(m)
            mode = 'AudioWorklet'
        } catch (err) {
            console.warn('Using audio fallback', err)
        }
    }
    if (!channel) {
        const machine = preview
        output = context.createScriptProcessor(512, 0, 2)
        output.onaudioprocess = e =>
            machine.process(
                e.outputBuffer.getChannelData(0),
                e.outputBuffer.getChannelData(1),
                context.sampleRate,
                receive,
            )
        channel = m => machine.put(m)
        mode = 'Web Audio compatibility mode'
    }
    output.connect(gain)
    if (readerEnabled) channel({ type: 'reader', on: true })
    for (const m of pending) channel(m)
    pending.length = 0
    await released
    showSound()
    if (canSave) info('Drag a knob vertically or use the mouse wheel. Click either half for one step.')
}
function enable() {
    if (context && context.state === 'suspended') context.resume().catch(() => {})
    if (!starting)
        starting = startSound().catch(error => {
            info(error.message)
            toast(error.message)
            starting = null
        })
    return starting
}
function send(m) {
    enable()
    if (channel) channel(m)
    else pending.push(m)
}
function query(m) {
    return new Promise((yes, no) => {
        const request = ++requestId
        callbacks.set(request, yes)
        send({ ...m, request })
        setTimeout(() => {
            if (callbacks.delete(request))
                no(new Error('The instrument did not answer. Enable audio and try again.'))
        }, 8000)
    })
}
$('audio').addEventListener('click', () => {
    if (!output || context.state !== 'running') {
        enable()
        return
    }
    muted = !muted
    gain.gain.setTargetAtTime(+!muted, context.currentTime, 0.008)
    showSound()
})
async function boot() {
    flash = loadFlash()
    wasm = await WebAssembly.compile(rawWasm)
    preview = new NibbleMachine(wasm, flash, master)
    preview.e.web_render(1024)
    receive(preview.snapshot(true))
    if (canSave) info('Press PLAY or use the space bar to hear the song.')
}
