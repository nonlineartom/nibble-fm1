// SPDX-License-Identifier: MPL-2.0
// Compare the same 64 programmed rows under the two tracker clock profiles.
let playColor = false,
    repeatFrom = -1,
    displayedRow = -1,
    displayedBar = -1
const trackNames = ['PU1', 'PU2', 'WAV', 'NOI']
const asHex = (n, width = 2) => n.toString(16).toUpperCase().padStart(width, '0')
function exercise() {
    return playColor ? takes[0].color : takes[0]
}
function timeOfRow(index) {
    const ex = exercise()
    return index === 64 ? length : ex.rows[index].grid / ex.rate
}
function rowAt(seconds) {
    const ex = exercise()
    const index = ex.rows.findIndex(r => r.grid > Math.round(seconds * ex.rate))
    return index > 0 ? index - 1 : 63
}
function repeatBoundary() {
    return [timeOfRow(repeatFrom), timeOfRow(repeatFrom + 16)]
}
function barPosition(seconds) {
    const [start, end] = repeatBoundary()
    return start + (Math.max(0, seconds - start) % (end - start))
}
function moveRepeat(value) {
    repeatFrom = value
    $('repeat16').setAttribute('aria-pressed', repeatFrom >= 0)
}
function setRows() {
    const enabled = testIndex === 0
    $('revision').hidden = $('rowbox').hidden = !enabled
    $('tag').hidden = enabled
    if (!enabled) moveRepeat(-1)
    else {
        $('device').hidden = exercise().voices.length < 5
        $('onmono').setAttribute('aria-pressed', !playColor)
        $('oncolor').setAttribute('aria-pressed', playColor)
    }
    displayedBar = displayedRow = -1
}
function refreshRows(p) {
    if (testIndex !== 0) return
    const index = rowAt(p)
    if (index === displayedRow) return
    const t = exercise()
    const bar = index >> 4
    $('here').textContent = t.profile + ' · ROW ' + asHex(index)
    if (!$('rowbox').open) {
        displayedRow = index
        return
    }
    if (displayedBar !== bar) {
        const start = bar * 16
        Array.from($('blocks').children).forEach((el, i) => el.setAttribute('aria-pressed', bar === i))
        Array.from($('rowkeys').children).forEach((el, i) => {
            const r = t.rows[start + i]
            const hits = r.cells.map((c, k) => (c.note ? trackNames[k] : '')).filter(Boolean)
            el.title = 'Row ' + asHex(start + i) + ' · ' + (hits.join(' ') || 'no new notes')
            el.setAttribute('aria-label', el.title)
            Array.from(el.lastElementChild.children).forEach((lamp, k) =>
                lamp.classList.toggle('hit', !!r.cells[k].note),
            )
        })
        displayedBar = bar
    }
    displayedRow = index
    Array.from($('rowkeys').children).forEach((el, i) => el.setAttribute('aria-current', i === (index & 15)))
    const row = t.rows[index]
    let twice = 0
    const tbody = $('rowdata').tBodies[0]
    for (const [ch, c] of row.cells.entries()) {
        const tr = tbody.rows[ch]
        const selected = stem === ch + 1
        tr.classList.toggle('focus', selected)
        tr.cells[0].firstChild.setAttribute('aria-pressed', selected)
        tr.cells[0].firstChild.title = selected ? 'Back to mix' : 'Solo ' + trackNames[ch]
        const fields = [
            (c.note || '---').padEnd(3, ' ') +
                ' ' +
                (c.instrument === null ? '--' : asHex(c.instrument)) +
                ' ' +
                (c.command || '---'),
        ]
        if (c.note) {
            const number = value => (ch === 3 ? asHex(value) : asHex(2048 - value, 3))
            const delta = c.scheduled_start - c.tracker_start
            fields.push(
                number(c.tracker_value),
                number(c.nibble_value),
                c.tracker_start - row.grid,
                c.scheduled_start - row.grid,
                (delta > 0 ? '+' : '') + delta,
            )
            if (c.writes > 1) twice++
        }
        for (let k = 1; k < tr.cells.length; k++) tr.cells[k].textContent = fields[k - 1] ?? ''
    }
    $('rowhelp').textContent =
        'Row ' +
        asHex(index) +
        ' starts at sample ' +
        row.grid +
        '. ' +
        (twice ? 'A gated note has two triggers here. ' : '') +
        (stem === 5
            ? 'The audio is from the FM-1 simulator. The timing values come from the same sequencer in C.'
            : 'Select a lane to solo it. Select it again to hear the mix.')
}
function downloadRows() {
    const t = exercise(),
        columns = [
            'model',
            'row_hex',
            'lane',
            'phrase_hex',
            'note',
            'instrument_hex',
            'command',
            'grid_sample',
            'lsdj_register_hex',
            'nibble_register_hex',
            'lsdj_final_trigger',
            'nibble_scheduled_trigger',
            'nibble_minus_lsdj_samples',
            'lsdj_trigger_count',
        ]
    const records = [columns.join(',')]
    for (const [i, row] of t.rows.entries())
        for (const [ch, c] of row.cells.entries()) {
            if (!c.note) continue
            const word = n => (ch === 3 ? asHex(n) : asHex(2048 - n, 3))
            records.push(
                [
                    t.profile,
                    asHex(i),
                    trackNames[ch],
                    asHex(c.phrase),
                    c.note,
                    c.instrument === null ? '' : asHex(c.instrument),
                    c.command,
                    row.grid,
                    word(c.tracker_value),
                    word(c.nibble_value),
                    c.tracker_start,
                    c.scheduled_start,
                    c.scheduled_start - c.tracker_start,
                    c.writes,
                ].join(','),
            )
        }
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([records.join('\r\n') + '\r\n'], { type: 'text/csv' }))
    a.download = 'Bit-Test-' + t.profile + '-notes.csv'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 2000)
}
function setUpRows() {
    function chooseChip(color) {
        if (playColor === color) return
        const at = position()
        if (blind) endTrial()
        playColor = color
        load(0, stem === 5 && exercise().voices.length < 5 ? 0 : stem, at)
    }
    $('onmono').onclick = () => chooseChip(false)
    $('oncolor').onclick = () => chooseChip(true)
    $('rowbox').ontoggle = () => {
        displayedRow = -1
        if ($('rowbox').open) refreshRows(position())
        else if (repeatFrom >= 0) $('repeat16').click()
    }
    $('getrows').onclick = downloadRows
    $('repeat16').onclick = () => {
        const at = position()
        const running = !!sources.length
        if (running) stop()
        offset = at
        if (repeatFrom >= 0) moveRepeat(-1)
        else {
            $('loop').checked = true
            moveRepeat(rowAt(at) & 48)
        }
        if (running) play()
        else draw()
    }
    for (let i = 0; i < 4; i++) {
        const b = document.createElement('button')
        b.textContent = asHex(i * 16) + '–' + asHex(i * 16 + 15)
        b.onclick = () => seek(timeOfRow(i * 16) / length)
        $('blocks').append(b)
    }
    for (let i = 0; i < 16; i++) {
        const b = document.createElement('button')
        b.innerHTML = asHex(i, 1) + '<span aria-hidden="true"><i></i><i></i><i></i><i></i></span>'
        b.onclick = () => seek(timeOfRow((rowAt(position()) & 48) + i) / length)
        $('rowkeys').append(b)
    }
    const body = $('rowdata').tBodies[0]
    trackNames.forEach((name, i) => {
        const tr = body.insertRow()
        const th = document.createElement('th')
        th.scope = 'row'
        const btn = document.createElement('button')
        btn.textContent = name
        btn.onclick = () => load(0, stem === i + 1 ? 0 : i + 1, position())
        th.append(btn)
        tr.append(th)
        for (let k = 0; k < 6; k++) tr.insertCell()
    })
}
