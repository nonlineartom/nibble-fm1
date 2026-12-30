// SPDX-License-Identifier: MPL-2.0
// Local WAVs stay in this document. Decode PCM explicitly so a six-channel
// USB recording does not get downmixed into the stereo reference.
const sampleRate = 44100,
    rowSize = 5292,
    takeSize = rowSize * 64
let recording = null,
    pendingFile = 0
const takeButton = document.createElement('button')
takeButton.innerHTML = '<b>IN</b><span>Your recording<small>Bit Test</small></span>'
const emptyNote = $('notice').textContent

async function readCapture(file) {
    if (!file || file.size > 96 * 1024 * 1024) throw Error('Choose a WAV up to 96 MB.')
    const buf = await file.arrayBuffer()
    const view = new DataView(buf)
    const sig = p => String.fromCharCode(...new Uint8Array(buf, p, 4))
    const u32 = p => view.getUint32(p, true)
    const u16 = p => view.getUint16(p, true)
    if (buf.byteLength < 44 || sig(0) !== 'RIFF' || sig(8) !== 'WAVE') throw Error('Choose a RIFF WAV file.')
    const end = 8 + u32(4)
    if (end > buf.byteLength) throw Error('This WAV ends before the declared size.')
    let fmt, data, bytes, formatSize
    for (let i = 12; i + 8 <= end; ) {
        const chunk = sig(i)
        const size = u32(i + 4)
        i += 8
        if (i + size > end) throw Error('This WAV has a truncated chunk.')
        if (chunk === 'fmt ') {
            fmt = i
            formatSize = size
        }
        if (chunk === 'data' && !data) {
            data = i
            bytes = size
        }
        i += size + (size % 2)
    }
    if (!fmt || formatSize < 16 || !data || !bytes) throw Error('Missing WAV format or samples.')
    const kind = u16(fmt) === 65534 && formatSize >= 40 ? u32(fmt + 24) : u16(fmt)
    const nch = u16(fmt + 2),
        rate = u32(fmt + 4),
        stride = u16(fmt + 12),
        bits = u16(fmt + 14)
    if (
        !((kind === 1 && [8, 16, 24, 32].includes(bits)) || (kind === 3 && bits === 32)) ||
        nch < 1 ||
        nch > 16 ||
        rate < 16000 ||
        rate > 192000 ||
        stride !== (nch * bits) / 8 ||
        bytes % stride
    )
        throw Error('Use 8–32 bit PCM or 32-bit float WAV, 16–192 kHz.')
    const count = bytes / stride,
        n = Math.round((count * sampleRate) / rate)
    if (n < takeSize || n > 60 * sampleRate)
        throw Error('Record at least 7.68 seconds and trim the WAV to 60 seconds or less.')
    const width = Math.min(nch, 2)
    const target = new OfflineAudioContext(width, n, sampleRate)
    const source = target.createBuffer(width, count, rate)
    let over = 0
    for (let c = 0; c < width; c++) {
        const channel = source.getChannelData(c)
        for (let p = data + (c * bits) / 8, j = 0; j < count; j++, p += stride) {
            const x =
                kind === 3
                    ? view.getFloat32(p, true)
                    : bits === 8
                      ? (view.getUint8(p) - 128) / 128
                      : bits === 16
                        ? view.getInt16(p, true) / 32768
                        : bits === 24
                          ? (u16(p) + 65536 * view.getInt8(p + 2)) / 8388608
                          : view.getInt32(p, true) / 2147483648
            if (!Number.isFinite(x) || Math.abs(x) > 4)
                throw Error('Invalid or out-of-range floating-point samples.')
            if (Math.abs(x) >= 0.99996) over++
            channel[j] = x
        }
    }
    let wave = source
    if (rate !== sampleRate) {
        const resampler = target.createBufferSource()
        resampler.buffer = source
        resampler.connect(target.destination)
        resampler.start()
        wave = await target.startRendering()
    }
    const pcm = Array.from({ length: width }, (_, i) => wave.getChannelData(i))
    if (!pcm.some(ch => variance(ch) > 1e-10))
        throw Error('This recording is silent. Check the first stereo pair.')
    return { pcm, name: file.name, rate, channels: nch, over }
}

function variance(x) {
    let a = 0,
        b = 0
    for (const v of x) {
        a += v
        b += v * v
    }
    return Math.max(0, b / x.length - (a / x.length) ** 2)
}
function correlation(x, y) {
    let a = 0,
        b = 0,
        aa = 0,
        bb = 0,
        ab = 0
    for (let i = 0; i < x.length; i++) {
        a += x[i]
        b += y[i]
        aa += x[i] * x[i]
        bb += y[i] * y[i]
        ab += x[i] * y[i]
    }
    const n = x.length,
        denom = Math.sqrt(Math.max(0, aa * n - a * a) * Math.max(0, bb * n - b * b))
    return denom ? Math.min(1, Math.max(-1, (ab * n - a * b) / denom)) : 0
}
function sumSquares(channels) {
    const out = new Float64Array(channels[0].length + 1)
    for (const ch of channels) {
        let running = 0
        for (let j = 0; j < ch.length; j++) {
            running += ch[j] * ch[j]
            out[j + 1] += running
        }
    }
    return out
}
function energyProfile(sum, start, step, result) {
    for (let j = 0; j < result.length; j++, start += step)
        result[j] = Math.sqrt(Math.max(0, sum[start + step] - sum[start]) / step)
    return result
}
// Locate a complete 64-row take from its loudness pattern. Search once
// at 10 ms intervals, then refine locally. Keep one offset for the whole
// excerpt, without changing clock rate or aligning individual notes.
function autoStart(ref, pcm) {
    const limit = pcm[0].length - takeSize
    if (!limit) return 0
    const a = sumSquares(ref),
        b = sumSquares(pcm)
    let best = 0
    for (const [stride, range, window] of [
        [441, limit, 441],
        [7, 480, 126],
        [1, 12, 63],
    ]) {
        const x = energyProfile(a, 0, window, new Float64Array(takeSize / window))
        const y = new Float64Array(x.length)
        const last = Math.min(limit, best + range),
            first = Math.max(0, best - range)
        let score = -Infinity
        for (let off = first; ; off = Math.min(last, off + stride)) {
            const value = correlation(x, energyProfile(b, off, window, y))
            if (value > score) {
                score = value
                best = off
            }
            if (off === last) break
        }
    }
    return best
}
function referenceFor(input) {
    const target = +$('target').value
    const audio = decode(target < 2 ? takes[0] : takes[0].color)[target % 2]
    if (input.pcm.length === 1) return [audio[0].map((x, i) => (x + audio[1][i]) / 2)]
    return audio
}
function assess(input, off) {
    const ref = referenceFor(input)
    const max = input.pcm[0].length - takeSize
    const lag = off == null ? autoStart(ref, input.pcm) : Math.min(max, Math.max(0, Math.round(off)))
    const local = input.pcm.map(ch => ch.subarray(lag, lag + takeSize))
    const profile = ch => energyProfile(sumSquares([ch]), 0, rowSize, new Float64Array(64))
    const score = Math.min(...local.map((ch, i) => correlation(profile(ref[i]), profile(ch))))
    const shape = local.map((ch, i) => correlation(ref[i], ch))
    const powers = local.map(variance)
    const db = powers.some(p => p < 1e-12)
        ? null
        : powers.reduce((a, p, i) => a + 10 * Math.log10(p / variance(ref[i])), 0) / powers.length
    const warning =
        db === null
            ? 'One or more channels are silent. '
            : score < 0.8
              ? 'Weak match. Check the project, tempo and start. '
              : ''
    const extra = input.over ? 'Possible clipping in the input. ' : ''
    const refId = +$('target').value
    const reference = (refId % 2 ? 'Nibble' : 'LSDj') + (refId >= 2 ? ' CGB' : '')
    const info = local.length === 1 ? 'mono' : 'stereo'
    const help = `${warning}${extra}64-row energy correlation versus ${reference}. Waveform correlation at the same start is ${shape.map(x => x.toFixed(4)).join(' / ')} (${info}). The level reading uses the original samples.`
    const t = {
        name: 'Your recording',
        tag: `${reference} · ${info}`,
        desc: input.name,
        local: true,
        reference,
        rate: sampleRate,
        channels: local.length,
        mode: 'mix',
        metric: 'Row energy',
        score,
        db,
        lag,
        help,
        samples: [ref, local],
    }
    return { t, max }
}

function showRecording(input, off = null) {
    if (input.check) {
        if (off === null) input.check.starts = input.check.detected.slice()
        else
            input.check.starts[input.check.index] = Math.max(
                0,
                Math.min(Math.round(off), input.pcm[0].length - sampleRate),
            )
        return showCheck(input)
    }
    takeButton.querySelector('small').textContent = 'Bit Test'
    const { t, max } = assess(input, off)
    pause()
    recording = input
    $('remove').hidden = $('adjust').hidden = false
    $('shift').max = max
    $('shift').value = t.lag
    $('shift').disabled = !max
    $('notice').textContent =
        `${input.channels} ch · ${input.rate} Hz · Using ${input.channels === 1 ? 'mono' : 'channels 1–2'}. Start is in samples at 44.1 kHz.`
    addTake(takeButton, t)
}
async function addFile(file) {
    if (!file) return
    const token = ++pendingFile
    $('local').open = true
    $('notice').textContent = 'Reading local audio…'
    try {
        const input = await readCapture(file)
        if (token !== pendingFile) return
        if ($('rec-kind').value === 'chip') startCheck(input)
        else showRecording(input)
    } catch (e) {
        if (token === pendingFile) $('notice').textContent = e.message
    }
}
$('choose').onclick = () => $('takefile').click()
$('takefile').onchange = e => {
    addFile(e.target.files[0])
    e.target.value = ''
}
$('shift').onchange = e => {
    if (recording) showRecording(recording, e.target.value === '' ? null : +e.target.value)
}
$('target').onchange = $('realign').onclick = () => {
    if (recording) showRecording(recording)
}
$('remove').onclick = () => {
    pendingFile++
    removeTake(takeButton)
    recording = null
    $('remove').hidden = $('adjust').hidden = true
    $('chiprows').replaceChildren()
    $('notice').textContent = $('rec-kind').value === 'chip' ? '11 to 60 seconds. PCM or float.' : emptyNote
}
$('rec-kind').onchange = () => {
    const chip = $('rec-kind').value === 'chip'
    $('chip-hint').hidden = !chip
    $('song-hint').hidden = $('song-target').hidden = chip
    $('remove').click()
}
window.addEventListener('dragover', e => {
    if (!e.dataTransfer.types.includes('Files')) return
    if ($('songwindow').open) {
        e.preventDefault()
        return
    }
    e.preventDefault()
    $('local').classList.add('dropping')
})
window.addEventListener('dragleave', e => {
    if (!e.relatedTarget) $('local').classList.remove('dropping')
})
window.addEventListener('drop', e => {
    e.preventDefault()
    $('local').classList.remove('dropping')
    if (songFiles(e.dataTransfer.files)) return
    addFile(e.dataTransfer.files[0])
})
