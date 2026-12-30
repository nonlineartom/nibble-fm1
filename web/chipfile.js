// SPDX-License-Identifier: MPL-2.0
// Read a complete run of Chip Check. The first pass looks only at AC power
// in the signal and the gaps. Never align to the expected reference PCM.
const checkStep = (44100 * 96 * 70224) / 4194304
function splitCheck(x) {
    const n = x.length
    if (n < Math.ceil(6 * checkStep + 44100))
        throw Error('Record a complete Chip Check run. Allow 11 seconds after pressing START.')
    const sums = new Float64Array(n + 1),
        squares = new Float64Array(n + 1)
    let s = 0,
        q = 0
    for (let i = 0; i < n; i++) {
        s += x[i]
        q += x[i] * x[i]
        sums[i + 1] = s
        squares[i + 1] = q
    }
    const ac = (a, b) => {
        a = Math.max(0, Math.round(a))
        b = Math.min(n, Math.round(b))
        if (b <= a) return 0
        const m = (sums[b] - sums[a]) / (b - a)
        return Math.max(0, (squares[b] - squares[a]) / (b - a) - m * m)
    }
    // Score each burst relative to the following gap, allowing ±1.5%
    // timing error in both the capture clock and playback oscillator.
    let best = -Infinity,
        first = 0,
        step = 0
    for (let drift = -6; drift <= 6; drift++) {
        const distance = checkStep * (1 + drift / 400)
        const limit = n - 6 * distance - 44100
        for (let start = 0; start <= limit; start += 220) {
            let score = 0
            for (let k = 0; k < 6; k++) {
                const a = start + k * distance
                const body = ac(a + 3300, a + distance * 0.71)
                const after = ac(a + distance * 0.77, a + distance * 0.98)
                score += Math.min(1, (body - after) / (body + after + 1e-10))
            }
            if (score > best) {
                best = score
                first = start
                step = distance
            }
        }
    }
    if (best < 4.7)
        throw Error('Couldn’t find seven Chip Check tones. Record START once, including all six quiet gaps.')
    const onsets = []
    // Refine each onset near its expected time and require an actual burst.
    // A DC bias in a line input cannot pass the variance checks.
    for (let k = 0; k < 7; k++) {
        const center = Math.round(first + step * k)
        const power = ac(center + 7500, center + 36500)
        const gap = k === 0 ? ac(center + 55700, center + 64400) : ac(center - 12100, center - 4800)
        if (power < Math.max(gap * 6, 1e-10))
            throw Error('Low or missing signal at test ' + (k + 1) + '. Check levels, gaps and channel.')
        const min = Math.max(0, center - 4300),
            max = Math.min(center + 4300, n - 44100)
        let start = -1
        for (let j = min; j <= max; j += 8) {
            if (
                ac(j, j + 320) < power * 0.25 ||
                ac(j, j + 2200) < power * 0.5 ||
                ac(j + 2200, j + 4200) < power * 0.5
            )
                continue
            const dc = j >= 720 ? (sums[j] - sums[j - 720]) / 720 : 0
            const threshold = Math.max(Math.sqrt(power) * 0.19, Math.sqrt(gap) * 5)
            for (let i = j; i <= Math.min(j + 320, max); i++)
                if (Math.abs(x[i] - dc) > threshold) {
                    start = i
                    break
                }
            if (start !== -1) break
        }
        if (start < 0)
            throw Error(
                'Check the recording around tone ' + (k + 1) + '. A complete, uninterrupted run is needed.',
            )
        onsets.push(start)
    }
    return onsets
}
// Estimate the first harmonic by maximizing the magnitude of the centered,
// Hann-windowed waveform at a set of frequencies near the nominal timer.
// A coarse scan followed by local refinement avoids reading a single FFT
// bin as a pitch. Reject weak peaks instead of always reporting a frequency.
function checkHz(samples, target) {
    const n = samples.length
    const x = new Float64Array(n)
    let mean = 0
    for (const v of samples) mean += v
    mean /= n
    for (let i = 0; i < n; i++)
        x[i] = (samples[i] - mean) * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (n - 1)))
    function energy(f) {
        const step = (2 * Math.PI * f) / 44100
        const c = Math.cos(step),
            s = Math.sin(step)
        let r = 1,
            i = 0,
            a = 0,
            b = 0
        for (let k = 0; k < n; k++) {
            a += r * x[k]
            b += i * x[k]
            const v = r * c - i * s
            i = i * c + r * s
            r = v
        }
        return a * a + b * b
    }
    let best = 0,
        hz = 0
    const margin = Math.ceil((target * 0.025) / 0.5)
    for (let i = -margin; i <= margin; i++) {
        const f = target + i * 0.5,
            m = energy(f)
        if (m > best) {
            best = m
            hz = f
        }
    }
    if (
        best < 1e-12 ||
        (best * 8) / (n * n) < variance(samples) * 0.08 ||
        Math.abs(target - hz) >= margin * 0.5
    )
        return null
    let l = hz - 0.5,
        r = hz + 0.5
    for (let i = 0; i < 23; i++) {
        const a = (2 * l + r) / 3,
            b = (l + 2 * r) / 3
        if (energy(a) > energy(b)) r = b
        else l = a
    }
    return (l + r) / 2
}
function checkBands(x) {
    const bands = new Float64Array(bins / 2 + 1)
    for (let i = bins / 2; i + bins / 2 <= x.length; i += bins / 2) {
        const ft = transform(x, i, true)
        for (let b = 1; b <= bins / 2; b++) bands[b] += ft[b] * ft[b]
    }
    return bands.map(Math.sqrt)
}
function checkStats(ref, local, k) {
    const a = ref.subarray(5000, 33000),
        b = local.subarray(5000, 33000)
    const p = checkBands(a),
        q = checkBands(b)
    let x = 0,
        y = 0,
        z = 0
    for (let i = 1; i < p.length; i++) {
        x += p[i] * q[i]
        y += p[i] * p[i]
        z += q[i] * q[i]
    }
    const db = variance(b) > 1e-12 ? 10 * Math.log10(variance(b) / variance(a)) : null
    const target = k < 4 ? (k === 3 ? 65536 : 131072) / 298 : 0
    const hz = target ? checkHz(b, target) : null,
        base = target ? checkHz(a, target) : null
    return {
        score: z > 0 && db !== null ? Math.min(1, x / Math.sqrt(y * z)) : null,
        db,
        hz,
        base,
        cents: hz && base ? 1200 * Math.log2(hz / base) : null,
    }
}

function startCheck(input) {
    const readings = input.pcm.map(x => {
        try {
            return { starts: splitCheck(x) }
        } catch (error) {
            return { error }
        }
    })
    const ch = readings.findIndex(r => r.starts)
    if (ch === -1) throw readings[0].error
    const select = $('chipchannel')
    select.options[0].textContent = input.pcm.length < 2 ? 'Mono' : 'Left'
    for (let k = 0; k < 2; k++) select.options[k].disabled = !readings[k]?.starts
    select.value = String(ch)
    select.disabled = readings.filter(r => r.starts).length < 2
    input.check = { index: 0, readings }
    setCheckChannel(input)
}
function setCheckChannel(input) {
    const c = input.check
    c.channel = +$('chipchannel').value
    c.detected = c.readings[c.channel].starts
    c.starts = c.detected.slice()
    showCheck(input)
}
function checkRow(k, keepFocus = false) {
    const c = recording.check
    const buttons = $('chiprows').querySelectorAll('button')
    const same = testIndex === libraryIndex(takeButton),
        side = ab === 1 ? 1 : 0
    const run = same && sources.length > 0
    c.index = k
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', i === k))
    const t = c.rows[k]
    $('shift').value = t.lag
    addTake(takeButton, t)
    if (same) switchTo(side)
    if (run) play()
    if (keepFocus) buttons[k].focus({ preventScroll: true })
}
function signedValue(x, n) {
    return x === null ? '—' : (x > 0 ? '+' : '') + x.toFixed(n)
}
function showCheck(input) {
    const c = input.check
    const selector = $('chipref')
    const reference = selector.selectedOptions[0].textContent
    const kind = +selector.value
    const path = (kind >= 3 ? 2 : 0) + (kind % 3 === 1 ? 1 : 0)
    const side = kind % 3 === 0 ? 1 : 0
    const x = input.pcm[c.channel]
    const inputName = $('chipchannel').selectedOptions[0].textContent
    const missing = c.readings.some(r => r.error) ? ' One channel failed burst detection.' : ''
    const clipping = input.over ? ' Check for clipping.' : ''
    const previous = c.rows
    c.rows = c.starts.map((start, k) => {
        const test = takes[k + 1]
        const variant = [test, ...test.alternates][path]
        const source = decode(variant)[side][0]
        const local = x.subarray(start, start + 44100)
        const stats = checkStats(source, local, k)
        const pitch = stats.hz
            ? ' Pitch is ' +
              signedValue(stats.cents, 2) +
              ' cents relative to ' +
              stats.base.toFixed(3) +
              ' Hz.'
            : k < 4
              ? ' No clear fundamental near the expected pitch.'
              : ''
        const help =
            'Select a row below to listen. The score compares average spectra. The original timing and level are preserved.' +
            pitch +
            clipping
        return {
            name: test.name,
            reference: reference.split(' ')[0],
            tag: reference + ' · ' + inputName,
            desc: input.name,
            local: true,
            calibration: true,
            mode: 'check',
            metric: 'Spectrum',
            lag: start,
            channels: 1,
            rate: 44100,
            help,
            samples: [[source], [local]],
            ...stats,
        }
    })
    const rows = c.rows.map((t, k) => {
        const tr = document.createElement('tr'),
            button = document.createElement('button')
        button.type = 'button'
        button.textContent = t.name
        button.onclick = () => checkRow(k, true)
        tr.insertCell().appendChild(button)
        for (const v of [
            t.hz?.toFixed(2),
            signedValue(t.cents, 2),
            signedValue(t.db, 2),
            t.score?.toFixed(4),
        ])
            tr.insertCell().textContent = v ?? '—'
        return tr
    })
    $('chiprows').replaceChildren(...rows)
    $('remove').hidden = $('adjust').hidden = false
    $('shift').max = x.length - 44100
    $('shift').disabled = false
    $('notice').textContent =
        input.channels +
        ' ch · ' +
        input.rate +
        ' Hz · ' +
        inputName +
        '. Start adjusts the selected tone at 44.1 kHz. Auto align restores all seven starts.' +
        missing +
        clipping
    takeButton.querySelector('small').textContent = 'Chip Check'
    if (!previous) pause()
    recording = input
    checkRow(c.index)
}
$('chipchannel').onchange = () => {
    if (recording?.check) setCheckChannel(recording)
}
$('chipref').onchange = () => {
    if (recording?.check) showCheck(recording)
}
$('chipcsv').onclick = () => {
    if (!recording?.check) return
    const c = recording.check
    const reference = $('chipref').selectedOptions[0].textContent
    const csv = [
        'test,reference,channel,original_rate_hz,start_at_44100,detected_at_44100,pitch_hz,reference_hz,cents,delta_db,spectrum_cosine,possible_clip_samples',
    ]
    for (const [k, t] of c.rows.entries())
        csv.push(
            [
                t.name,
                reference,
                c.channel + 1,
                recording.rate,
                t.lag,
                c.detected[k],
                t.hz,
                t.base,
                t.cents,
                t.db,
                t.score,
                recording.over,
            ].join(','),
        )
    const uri = URL.createObjectURL(new Blob([csv.join('\r\n') + '\r\n'], { type: 'text/csv' }))
    const a = document.createElement('a')
    a.href = uri
    a.download = 'Chip-Check.csv'
    a.click()
    setTimeout(() => URL.revokeObjectURL(uri), 1500)
}
