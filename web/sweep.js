// SPDX-License-Identifier: MPL-2.0
// Both clocks are read at the output rate. These are traces from the
// tracker and the firmware engine before either output filter, independent
// of which recording the listener has selected or the blind assignment.
function sweepHex(v) {
    return v.toString(16).toUpperCase().padStart(2, '0')
}
function sweepHz(div) {
    return div ? 131072 / div : 0
}
function sweepAt(points, sample) {
    let l = 0,
        h = points.length
    while (l + 1 < h) {
        const mid = (l + h) >> 1
        if (points[mid][0] <= sample) l = mid
        else h = mid
    }
    return points[l][1]
}
function sweepPath(points, n, base) {
    // Shared, logarithmic 130–1300 Hz scale. A muted gate sits on the baseline.
    const y = div =>
        div
            ? (base - 4 - 34 * Math.log10(Math.max(130, Math.min(1300, sweepHz(div))) / 130)).toFixed(2)
            : base
    let path = 'M0 ' + y(points[0][1])
    for (let i = 1; i < points.length; i++) {
        const [sample, div] = points[i]
        path += 'H' + ((1000 * sample) / n).toFixed(3) + 'V' + y(div)
    }
    return path + 'H1000'
}
function downloadSweep(t) {
    const { reference, firmware, rows } = t.trace
    const times = [
        ...new Set([...reference, ...firmware].map(e => e[0]).concat(rows.map(r => r.start))),
    ].sort((a, b) => a - b)
    const lines = [
        'sample_44100hz,seconds,row_hex,command_hex,nr10_hex,lsdj_divisor,nibble_divisor,lsdj_hz,nibble_hz',
    ]
    for (const sample of times) {
        const row = rows.findLast(r => r.start <= sample)
        const a = sweepAt(reference, sample),
            b = sweepAt(firmware, sample)
        lines.push(
            [
                sample,
                (sample / t.rate).toFixed(7),
                sweepHex(row?.row || 0),
                row ? 'S' + sweepHex(row.command) : '',
                sweepHex(row?.nr10 ?? 60),
                a,
                b,
                sweepHz(a).toFixed(6),
                sweepHz(b).toFixed(6),
            ].join(','),
        )
    }
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/csv' }))
    link.download = 'Pulse-Sweep-' + t.profile + '-timers.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 2000)
}
function setupSweep(t) {
    $('sweepview').hidden = t.mode !== 'sweep'
    if (t.mode !== 'sweep') return
    const { rows, reference, firmware, matching_steps, max_error_samples } = t.trace
    const n = channels[0][0].length
    const cell = $('sweeprows')
    cell.replaceChildren()
    let grid = 'M0 47H1000'
    for (const row of rows) {
        const b = document.createElement('button')
        const cmd = 'S' + sweepHex(row.command)
        const direction = row.nr10 === 0 ? 'Hold' : row.nr10 & 8 ? 'Fall' : 'Rise'
        b.append(sweepHex(row.row) + ' ' + cmd)
        const name = document.createElement('span')
        name.textContent = direction
        b.append(name)
        b.title = `Row ${sweepHex(row.row)} · ${cmd} · NR10 ${sweepHex(row.nr10)} · ${row.steps} pitch changes`
        b.setAttribute('aria-label', 'Jump to ' + b.title + ', ' + direction)
        // Land just past both NR14 writes, at the register's settled
        // value. At this sample rate 24 samples take about 0.54 ms.
        b.onclick = () => seek((row.start + 24) / n)
        cell.append(b)
        if (row.row) grid += 'M' + ((1000 * row.start) / n).toFixed(3) + ' 0V94'
    }
    $('sweepgrid').setAttribute('d', grid)
    $('sweepa').setAttribute('d', sweepPath(reference, n, 44))
    $('sweepb').setAttribute('d', sweepPath(firmware, n, 91))
    $('sweepseek').max = n - 1
    $('sweepseek').oninput = e => seek(+e.target.value / n)
    $('sweepcsv').onclick = () => downloadSweep(t)
    $('laghead').textContent = 'Pitch steps'
    $('lag').innerHTML = `${matching_steps} <small>/ ${matching_steps}</small>`
    const source = t.usb ? 'the simulated FM-1 USB output' : 'the offline engine'
    const timing =
        max_error_samples === 0
            ? 'on the same sample'
            : `within ${max_error_samples} sample${max_error_samples === 1 ? '' : 's'}`
    $('help').textContent =
        `A runs the save in LSDj on ${t.profile}. B plays ${source}. The timer plots show every write visible at 44.1 kHz. Sustained pitch changes matched ${timing}. The waveform score uses the entire note, with no alignment after the first trigger.`
}
function showSweepTime(t, p) {
    if (t.mode !== 'sweep') return
    const { rows, reference, firmware } = t.trace
    const n = channels[0][0].length
    const sample = Math.min(n - 1, Math.round(p * t.rate))
    const i = rows.findLastIndex(v => v.start <= sample)
    const nr = i < 0 ? 60 : rows[i].nr10
    const x = ((1000 * sample) / n).toFixed(2)
    const line = $('sweeppos')
    line.setAttribute('x1', x)
    line.setAttribute('x2', x)
    $('sweepseek').value = sample
    for (const [k, b] of Array.from($('sweeprows').children).entries()) {
        if (k === Math.max(0, i)) {
            if (!b.hasAttribute('aria-current')) b.setAttribute('aria-current', 'true')
        } else b.removeAttribute('aria-current')
    }
    for (const [key, points] of [
        ['A', reference],
        ['B', firmware],
    ]) {
        const div = sweepAt(points, sample)
        const caption = key + ' ' + (div ? sweepHz(div).toFixed(1) + ' Hz' : 'gate off')
        const label = $('sweepHz' + key)
        if (label.textContent !== caption) {
            label.textContent = caption
            label.title = div ? `Divisor ${div} · frequency register ${2048 - div}` : 'Pulse gate closed'
        }
    }
    const code = 'NR10 ' + sweepHex(nr)
    if ($('sweepcode').textContent !== code) $('sweepcode').textContent = code
}
