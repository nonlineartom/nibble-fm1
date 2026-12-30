// SPDX-License-Identifier: MPL-2.0
// Compare the two SEQ key maps on a single playhead.
let keyLoop = 0,
    firstKey = 0,
    shownKey = -1,
    shownStep = -1
function keyNumber(t, seconds) {
    return Math.max(0, Math.min(t.keys.length - 1, Math.floor((seconds * t.rate + 1e-6) / t.slot)))
}
function keyWindow(t) {
    const dt = t.slot / t.rate
    return [firstKey * dt, (firstKey + keyLoop) * dt]
}
function newKeyRange(t, seconds) {
    const index = keyNumber(t, seconds)
    firstKey = keyLoop === 2 ? index & ~1 : index
    shownKey = -1
}
function keyPosition(time) {
    const [a, b] = keyWindow(currentTake())
    return a + (Math.max(0, time - a) % (b - a))
}
function selectKeys(count, at, start) {
    const playing = !!sources.length
    if (playing) stop()
    keyLoop = count
    if (count) $('loop').checked = true
    offset = at
    newKeyRange(currentTake(), at)
    if (playing || start) play()
    else draw()
}
function saveNoiseCSV(t) {
    const csv = ['model,source,white_key,note,register_nr43_hex,lfsr_bits,spectral_cosine,attack_delta_db']
    t.keys.forEach((key, i) => {
        csv.push(
            [
                t.profile,
                t.usb ? 'FM-1 USB' : 'Nibble',
                i + 1,
                key.label.trim(),
                asHex(key.nr43),
                i & 1 ? 7 : 15,
                t.cosine[i].toFixed(7),
                t.levels[i].toFixed(5),
            ].join(','),
        )
    })
    downloadCSV(csv, 'Noise-Keys-' + t.profile)
}
function downloadCSV(csv, name) {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([csv.join('\r\n') + '\r\n'], { type: 'text/csv' }))
    link.download = name + '.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
function setupKeys(t) {
    const panel = $('contactpanel')
    const isBank = t.mode === 'banks'
    panel.classList.toggle('banks', isBank)
    $('bankread').hidden = !isBank
    panel.hidden = !isBank && t.mode !== 'pairs'
    if (panel.hidden) {
        keyLoop = 0
        return
    }
    if (isBank && keyLoop === 2) keyLoop = 1
    newKeyRange(t, offset)
    shownStep = -1
    $('keychoices').querySelector('[data-loop="2"]').hidden = isBank
    $('keychoices').querySelector('[data-loop="1"]').textContent = isBank ? 'Loop bank' : 'Loop key'
    $('keyscore').title = isBank
        ? 'Mean spectral cosine and waveform correlation for this bank'
        : 'Attack spectrum similarity and change in level'
    const grid = $('keypads')
    grid.setAttribute(
        'aria-label',
        isBank
            ? 'Play a synth bank at A4'
            : 'Play a white key. Odd keys use long noise. Even keys use short noise.',
    )
    grid.replaceChildren()
    t.keys.forEach((note, i) => {
        const b = document.createElement('button')
        const number = document.createElement('span')
        number.textContent = String(i + 1)
        const name = document.createElement('strong')
        if (isBank) {
            name.textContent = asHex(i)
            b.append(number, name, miniShape(note))
            b.title =
                'White key ' +
                (i + 1) +
                ' · Synth ' +
                asHex(i) +
                ' · Frames ' +
                asHex(i * 16) +
                ' to ' +
                asHex(i * 16 + 15) +
                ' at A4'
        } else {
            name.textContent = note.label.replace(/ /g, '')
            const reg = document.createElement('small')
            reg.textContent = asHex(note.nr43)
            b.append(number, name, reg)
            b.title =
                'White key ' +
                (i + 1) +
                ' · ' +
                (i & 1 ? '7-bit' : '15-bit') +
                ' noise ' +
                name.textContent +
                ' · NR43 ' +
                reg.textContent
        }
        b.setAttribute('aria-label', 'Play ' + b.title)
        b.onclick = () => selectKeys(keyLoop, (i * t.slot) / t.rate, true)
        grid.append(b)
    })
    for (const b of $('keychoices').children) {
        b.onclick = () => {
            const count = +b.dataset.loop
            const at = keyNumber(t, position())
            selectKeys(count, ((count === 2 ? at & ~1 : count === 0 ? 0 : at) * t.slot) / t.rate, false)
        }
    }
    if (isBank) return setupBanks(t)
    $('keycsv').onclick = () => saveNoiseCSV(t)
    $('laghead').textContent = 'Labels & NR43'
    $('lag').innerHTML = '120 <small>/ 120</small>'
    $('help').textContent =
        'A plays individual HISS settings in LSDj on ' +
        t.profile +
        '. B uses the 16 keys in ' +
        (t.usb ? 'the compiled firmware over simulated FM-1 USB.' : 'the offline instrument.') +
        ' Each contact is aligned separately. Mean spectrum compares the first ' +
        ((1000 * t.window) / t.rate).toFixed(1) +
        ' ms of each hit. The scope holds that hit until the next one.'
}
function showKey(t, p) {
    if (!['pairs', 'banks'].includes(t.mode)) return
    const i = keyNumber(t, p)
    if (t.mode === 'banks') showBankStep(t, i, p)
    if (shownKey === i) return
    shownKey = i
    for (const [index, b] of Array.from($('keypads').children).entries()) {
        b.setAttribute('aria-current', index === i)
        b.classList.toggle('pairmate', t.mode === 'pairs' && index === (i ^ 1))
    }
    for (const b of $('keychoices').children) b.setAttribute('aria-pressed', +b.dataset.loop === keyLoop)
    if (t.mode === 'banks') {
        $('keynote').textContent = 'KEY ' + (i + 1) + ' · SYNTH ' + asHex(i)
        $('keyscore').textContent =
            'Spectrum ' + t.cosine[i].toFixed(5) + ' · Waveform ' + t.raw[i].toFixed(3)
        return
    }
    $('keynote').textContent =
        'KEY ' + (i + 1) + ' · ' + (i & 1 ? '7' : '15') + ' BIT · NR43 ' + asHex(t.keys[i].nr43)
    $('keyscore').textContent =
        t.cosine[i].toFixed(4) + ' · ' + (t.levels[i] > 0 ? '+' : '') + t.levels[i].toFixed(2) + ' dB'
}

// Use actual NR34 trigger times for the frame indicator. The stepped
// glyphs come from the verified packed samples, never from an audio FFT.
function shapePath(key, frame) {
    const levels = key.levels.slice(frame * 32, (frame + 1) * 32)
    let path = ''
    for (let j = 0; j < 32; j++) {
        const y = 31 - 2 * parseInt(levels[j], 16)
        path += (j ? 'V' : 'M0 ') + y + 'h4'
    }
    return path
}
function miniShape(k) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    svg.setAttribute('viewBox', '-2 -2 132 36')
    svg.setAttribute('preserveAspectRatio', 'none')
    svg.setAttribute('aria-hidden', 'true')
    const path = document.createElementNS(svg.namespaceURI, 'path')
    path.setAttribute('d', shapePath(k, 0))
    path.setAttribute('vector-effect', 'non-scaling-stroke')
    path.setAttribute('stroke-width', '1.2')
    svg.appendChild(path)
    return svg
}
function setupBanks(t) {
    $('keycsv').onclick = () => {
        const csv = [
            'model,source,white_key,synth_hex,transfer,frame_hex,tracker_sample,engine_sample,delta_samples,frame_spectral_cosine,bank_waveform_correlation,bank_db,packed_wave_hex',
        ]
        t.keys.forEach((k, i) => {
            t.order.forEach((f, j) => {
                csv.push(
                    [
                        t.profile,
                        t.usb ? 'FM-1 USB' : 'Nibble',
                        i + 1,
                        asHex(i),
                        j + 1,
                        asHex(k.frame + f),
                        k.tracker[j],
                        k.player[j],
                        k.player[j] - k.tracker[j],
                        t.frameScores[i][j],
                        t.raw[i],
                        t.levels[i],
                        k.levels.slice(32 * f, 32 * (f + 1)).toUpperCase(),
                    ].join(','),
                )
            })
        })
        downloadCSV(csv, 'Synth-Keys-' + t.profile)
    }
    $('bankseek').oninput = e => {
        const i = keyNumber(t, position())
        const j = +e.target.value
        seek((i * t.slot + t.lead + t.keys[i].tracker[j] + t.step / 2) / (length * t.rate))
    }
    $('laghead').textContent = '4-bit levels'
    $('lag').innerHTML = '8192 <small>/ 8192</small>'
    $('help').textContent =
        'A plays LSDj 9.4.2 on ' +
        t.profile +
        '. B plays ' +
        (t.usb ? 'the compiled FM-1 over simulated USB' : 'the offline instrument') +
        '. Spectrum compares 32 short windows per key. Waveform includes phase over the full 1.28 s hold. The bars show the engine’s RAM changes against LSDj’s triggers. Above the line means later. Drag to inspect a change.'
}
function shapeTime(t, p) {
    const start = (keyNumber(t, p) * t.slot + t.lead) / t.rate
    return Math.max(start + 0.009, Math.min(start + 1.26, p))
}
function showBankStep(t, i, p) {
    const k = t.keys[i]
    const sample = p * t.rate - i * t.slot - t.lead
    let j = 0
    while (j < 31 && k.tracker[j + 1] <= sample) j++
    if (i === shownKey && j === shownStep) return
    const svg = $('bankbars')
    if (i !== shownKey) {
        const scale = Math.max(4, ...k.player.map((n, q) => Math.abs(n - k.tracker[q])))
        let markup = '<path d="M0 19H320" stroke="#526258" stroke-width="0.9"/>'
        for (let q = 0; q < 32; q++) {
            const delta = k.player[q] - k.tracker[q],
                h = Math.max(1, (16 * Math.abs(delta)) / scale)
            markup +=
                '<rect x="' +
                (10 * q + 1) +
                '" y="' +
                (delta >= 0 ? 19 - h : 19) +
                '" width="8" height="' +
                h +
                '" class="' +
                (delta < 0 ? 'early' : 'late') +
                '"/>'
        }
        svg.innerHTML = markup + '<path class="cursor" d="M0 0h8l-4 4Z"/>'
    }
    const frame = k.frame + t.order[j]
    const diff = k.player[j] - k.tracker[j]
    $('bankid').textContent = 'W' + asHex(frame) + ' · ' + (j + 1) + '/32'
    $('bankdelta').textContent = 'Δ ' + (diff > 0 ? '+' : '') + diff + ' samples'
    $('bankseek').value = j
    $('bankseek').setAttribute('aria-valuetext', 'Frame ' + asHex(frame) + ', ' + $('bankdelta').textContent)
    $('bankpath').setAttribute('d', shapePath(k, t.order[j]))
    $('bankshape').setAttribute('aria-label', 'Wave ' + asHex(frame) + ', 32 four-bit samples')
    svg.querySelector('.cursor').setAttribute('transform', 'translate(' + (10 * j + 1) + ' 0)')
    svg.querySelectorAll('rect').forEach((r, q) => r.classList.toggle('current', q === j))
    shownStep = j
}
