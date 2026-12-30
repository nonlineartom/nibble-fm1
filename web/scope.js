// SPDX-License-Identifier: MPL-2.0
// The WAV data in both views is the original PCM. Inspection never modifies
// the audio buffers, their timing, gain, or the precomputed measurements.
let displayChannel = 0,
    frequencyView = false,
    hoverBin = 0
const bins = 1024
const realParts = new Float64Array(bins),
    imagParts = new Float64Array(bins)
const windowFn = Float64Array.from(
    { length: bins },
    (_, n) => 0.5 - 0.5 * Math.cos((2 * Math.PI * n) / (bins - 1)),
)
const bitFlip = Uint16Array.from({ length: bins }, (_, i) => {
    let r = 0
    for (let j = 1; j < bins; j <<= 1) {
        r = (r << 1) | (i & 1)
        i >>= 1
    }
    return r
})
const binLog = Math.log(bins / 2)
function transform(x, at, linear = false) {
    const start = Math.max(0, Math.min(x.length - bins, at - bins / 2))
    let mean = 0
    for (let i = 0; i < bins; i++) mean += x[start + i]
    mean /= bins
    for (let i = 0; i < bins; i++) {
        realParts[bitFlip[i]] = (x[start + i] - mean) * windowFn[i]
        imagParts[i] = 0
    }
    for (let size = 2; size <= bins; size *= 2) {
        const a = Math.cos((-2 * Math.PI) / size),
            b = Math.sin((-2 * Math.PI) / size)
        for (let block = 0; block < bins; block += size) {
            let cos = 1,
                sin = 0
            for (let i = block; i < block + size / 2; i++) {
                const j = i + size / 2,
                    x = realParts[j] * cos - imagParts[j] * sin,
                    y = realParts[j] * sin + imagParts[j] * cos
                realParts[j] = realParts[i] - x
                imagParts[j] = imagParts[i] - y
                realParts[i] += x
                imagParts[i] += y
                const next = cos * a - sin * b
                sin = sin * a + cos * b
                cos = next
            }
        }
    }
    // Scaling for a full-scale sinusoid through a Hann window. The Nyquist bin
    // has no negative-frequency partner. Do not double its amplitude.
    for (let i = 1; i <= bins / 2; i++) {
        const magnitude = Math.hypot(realParts[i], imagParts[i])
        if (linear) {
            realParts[i] = magnitude
            continue
        }
        const amplitude = (magnitude * (i === bins / 2 ? 2 : 4)) / (bins - 1)
        realParts[i] = Math.max(-120, 20 * Math.log10(amplitude))
    }
    return realParts
}
function scopeText() {
    const t = currentTake(),
        name = t.channels === 1 ? 'mono' : displayChannel ? 'right' : 'left'
    $('unit').textContent =
        (frequencyView
            ? '43 Hz/bin'
            : t.mode === 'mix'
              ? length.toFixed(2) + ' s'
              : t.mode === 'pairs'
                ? '42 ms'
                : t.amp
                  ? '32 ms'
                  : '12 ms') +
        ' · ' +
        name
    $('rateinfo').textContent = frequencyView ? 'Hann · 1,024 FFT' : '44.1 kHz'
    $('timeview').setAttribute('aria-pressed', !frequencyView)
    $('frequency').setAttribute('aria-pressed', frequencyView)
    $('left').setAttribute('aria-pressed', displayChannel === 0)
    $('right').setAttribute('aria-pressed', displayChannel === 1)
    $('channelpair').hidden = t.channels === 1
    canvas.setAttribute(
        'aria-label',
        frequencyView
            ? 'Frequency spectra of A and B. Use the position slider to seek.'
            : 'Synchronized waveforms. Use the position slider to seek.',
    )
}
function setView(freq, c = displayChannel) {
    frequencyView = freq
    displayChannel = c
    hoverBin = 0
    scopeText()
    draw()
}
function drawSpectrum(w, h, time) {
    const left = 34,
        right = w - 12,
        bottom = h - 21,
        top = 9,
        rate = takes[testIndex].rate
    const X = k => left + ((right - left) * Math.log(k)) / binLog
    const Y = v => bottom - (bottom - top) * Math.max(0, Math.min(1, (v + 80) / 80))
    ctx.save()
    ctx.fillStyle = '#94a095'
    ctx.strokeStyle = '#243028'
    ctx.font = '10px ui-monospace, monospace'
    ctx.textAlign = 'right'
    ctx.lineWidth = 1
    for (let db = 0; db >= -80; db -= 20) {
        let y = Y(db)
        ctx.beginPath()
        ctx.moveTo(left, y)
        ctx.lineTo(right, y)
        ctx.stroke()
        ctx.fillText(db === 0 ? 'dBFS' : String(db), left - 6, y + 3)
    }
    ctx.textAlign = 'center'
    for (const hz of w > 500
        ? [50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]
        : [100, 500, 2000, 10000]) {
        let x = X((hz * bins) / rate)
        ctx.beginPath()
        ctx.moveTo(x, top)
        ctx.lineTo(x, bottom)
        ctx.stroke()
        ctx.fillText(hz >= 1000 ? hz / 1000 + 'k' : String(hz), x, h - 4)
    }
    let levels = []
    for (let side = 0; side < 2; side++) {
        const data = transform(channels[side][displayChannel], Math.floor(time * rate))
        levels.push(data[hoverBin])
        ctx.beginPath()
        ctx.moveTo(X(1), Y(data[1]))
        for (let k = 2; k <= bins / 2; k++) ctx.lineTo(X(k), Y(data[k]))
        ctx.strokeStyle = ctx.fillStyle = colors[side]
        ctx.globalAlpha = ab === 2 || side === ab ? 1 : 0.64
        ctx.lineWidth = 1.4
        ctx.stroke()
        ctx.lineTo(right, bottom)
        ctx.lineTo(left, bottom)
        ctx.globalAlpha = 0.07
        ctx.fill()
    }
    if (hoverBin) {
        const x = X(hoverBin)
        ctx.globalAlpha = 1
        ctx.beginPath()
        ctx.moveTo(x, top)
        ctx.lineTo(x, bottom)
        ctx.strokeStyle = '#d5d9cf'
        ctx.stroke()
        const block = Math.min(right - 118, Math.max(left, x > (left + right) / 2 ? x - 126 : x + 7))
        ctx.fillStyle = '#171d19'
        ctx.fillRect(block, top, 118, 59)
        ctx.fillStyle = '#e4e7d8'
        ctx.font = '12px ui-monospace, monospace'
        ctx.textAlign = 'left'
        ctx.fillText(`${((hoverBin * rate) / bins).toFixed(1)} Hz`, block + 8, top + 15)
        for (let i = 0; i < 2; i++) {
            ctx.fillStyle = colors[i]
            ctx.fillText(`${'AB'[i]} ${levels[i].toFixed(1)} dBFS`, block + 8, top + 33 + i * 17)
        }
    }
    ctx.restore()
}
function showBin(e) {
    if (!frequencyView) return
    const r = canvas.getBoundingClientRect()
    const pct = (e.clientX - r.left - 34) / (r.width - 46)
    hoverBin = pct < 0 || pct > 1 ? 0 : Math.round(Math.exp(pct * binLog))
    if (!sources.length) draw()
}
// Keep the hidden source independent of the on-screen A/B highlighting.
let xSince = 0,
    blind = false,
    secret = 0,
    correct = 0,
    trials = 0,
    heard = false,
    answered = false
function playingSide() {
    return ab === 2 ? secret : ab
}
function revealControls() {
    $('unknown').hidden = $('trial').hidden = !blind
    $('blind').textContent = blind ? 'End blind test' : 'Blind test'
    $('blind').setAttribute('aria-pressed', blind)
    $('answerA').disabled = $('answerB').disabled = !heard || answered
    $('answerA').hidden = $('answerB').hidden = answered
    $('next').hidden = !answered
    $('next').textContent = trials === 8 ? 'Start again' : 'Next trial'
    $('tally').textContent = `${correct} / ${trials} correct`
}
function trialStart() {
    if (trials === 8) trials = correct = 0
    secret = crypto.getRandomValues(new Uint8Array(1))[0] & 1
    heard = answered = false
    $('task').textContent = `Trial ${trials + 1} of 8. Compare A and B with X.`
    revealControls()
    switchTo(2)
    if (!sources.length) play()
}
function markTrial() {
    if (blind && ab === 2 && !heard && !answered && sources.length && audio.currentTime - xSince > 0.16) {
        heard = true
        revealControls()
    }
}
function guess(n) {
    if (!blind || !heard || answered) return
    answered = true
    trials++
    if (n === secret) correct++
    $('task').textContent =
        `${n === secret ? 'Correct.' : 'Different.'} X was ${'AB'[secret]}.` +
        (trials === 8 ? ' Eight trials complete.' : '')
    revealControls()
}
function endTrial() {
    blind = heard = answered = false
    correct = trials = 0
    revealControls()
    if (ab === 2) switchTo(0)
}
function setupInspection() {
    $('frequency').onclick = () => setView(true)
    $('timeview').onclick = () => setView(false)
    $('left').onclick = () => setView(frequencyView, 0)
    $('right').onclick = () => setView(frequencyView, 1)
    $('blind').onclick = () => {
        if (blind) endTrial()
        else {
            blind = true
            trialStart()
        }
    }
    $('unknown').onclick = () => {
        switchTo(2)
        if (!sources.length) play()
    }
    $('answerA').onclick = () => guess(0)
    $('answerB').onclick = () => guess(1)
    $('next').onclick = trialStart
    canvas.addEventListener('pointermove', showBin)
    canvas.addEventListener('pointerleave', () => {
        hoverBin = 0
        if (frequencyView && !sources.length) draw()
    })
}
