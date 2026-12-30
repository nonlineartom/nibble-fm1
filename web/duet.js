// SPDX-License-Identifier: MPL-2.0
// On-demand, read-only cartridge comparison. Nothing is persisted.
const songDialog = $('songwindow')
const songButton = document.createElement('button')
songButton.id = 'project-entry'
songButton.innerHTML = '<b>AB</b><span>Your song<small></small></span>'
let selectedProgram = null,
    selectedSong = null,
    comparisonJob = null

function songMessage(text, failed = false) {
    $('song-status').dataset.failed = String(failed)
    $('song-status').textContent = text
}
function redrawSong() {
    $('rom-name').textContent = selectedProgram?.name || 'Unmodified .gb file'
    $('project-name').textContent = selectedSong?.name || 'Bit Test · included'
    $('use-default').hidden = !selectedSong
    $('forget').hidden = !selectedProgram && !selectedSong && !songButton.isConnected
    $('run-song').disabled = !selectedProgram || !!comparisonJob
    $('progress').parentElement.hidden = !comparisonJob
    $('dismiss-song').setAttribute('aria-label', comparisonJob ? 'Cancel comparison' : 'Close')
    for (const id of ['pick-rom', 'pick-project', 'chip', 'duration', 'use-default'])
        $(id).disabled = !!comparisonJob
}
function openSong() {
    if (songDialog.open) return
    pause()
    if (blind) endTrial()
    redrawSong()
    songDialog.showModal()
    $(selectedProgram ? 'pick-project' : 'pick-rom').focus()
}
function songFiles(files) {
    if (comparisonJob) return true
    const list = Array.from(files)
    const program = list.find(f => /\.gbc?$/i.test(f.name))
    const song = list.find(f => /\.(nib|sav|lsdsng)$/i.test(f.name))
    if (!program && !song) {
        if (!songDialog.open && !list.some(f => /\.zip$/i.test(f.name))) return false
        openSong()
        songMessage('Choose an unzipped LSDj .gb program or a .nib, .lsdsng or .sav song.', true)
        return true
    }
    openSong()
    if (program) selectedProgram = program
    if (song) selectedSong = song
    songMessage(
        selectedProgram
            ? 'Ready to check your ROM and render both sides.'
            : 'Select the original LSDj 9.4.2 .gb program.',
    )
    redrawSong()
    return true
}
function cancelSong() {
    if (!comparisonJob) return
    comparisonJob.terminate()
    comparisonJob = null
    redrawSong()
    songMessage('Comparison canceled. Choose Compare to try again.')
}
function clearSong() {
    cancelSong()
    selectedProgram = selectedSong = null
    removeTake(songButton)
    $('songfacts').textContent = ''
    songButton.querySelector('small').textContent = ''
    songMessage('Files cleared. No copies are saved in this tab.')
    redrawSong()
}
function displaySong(result) {
    const { name, color, bpm, notes, score, db, raw, samples, skipped, events, strikes, writes, quiet } =
        result
    const profile = color ? 'CGB-E' : 'DMG-B'
    const help = quiet
        ? `${quiet} produced no measurable audio in this selection.`
        : 'Spectrum compares frequency content over time. Waveform also depends on phase. Both include the full selection at its original speed.'
    const facts = [
        `LSDj 9.4.2 verified · SameBoy 1.0.5 · ${profile} · 44.1 kHz stereo`,
        `Start to first trigger in samples, LSDj / Nibble    ${skipped.join(' / ')}`,
        `LSDj writes to sound registers    ${writes.toLocaleString('en-US')}`,
        `Trigger writes, PU1 / PU2 / WAV / NOI    ${strikes.join(' / ')}`,
        'The CSV reports sample times relative to the first trigger. Negative times are setup writes.',
        'A trigger can restart a voice or refresh its waveform. These counts can exceed the number of notes.',
        'Nibble uses the selected timer, a neutral mixer and the DMG output filter. User kits are not loaded.',
        ...(writes > 32768 ? ['The CSV contains the first 32,768 writes.'] : []),
        ...notes,
    ].join('\n')
    songButton.querySelector('small').textContent = profile
    songDialog.close()
    addTake(songButton, {
        name,
        tag: profile + ' · ' + bpm + ' BPM',
        desc: `Your project in LSDj 9.4.2 and Nibble. Both start at the first trigger. No tempo or phase correction.`,
        rate: 44100,
        channels: 2,
        mode: 'mix',
        metric: 'Spectrum',
        privateSong: true,
        score,
        db,
        raw,
        samples,
        help,
        facts,
        events,
        skipped,
        strikes,
        writes,
    })
    $('play').focus({ preventScroll: true })
    if (matchMedia('(max-width: 850px)').matches)
        songButton.scrollIntoView({ block: 'nearest', inline: 'center' })
    const view = document.querySelector('.viewer')
    if (view.getBoundingClientRect().top < 0 || $('play').getBoundingClientRect().bottom > innerHeight)
        view.scrollIntoView({ block: 'start' })
}
function failedSong(text) {
    cancelSong()
    songMessage(text, true)
}
function startSong() {
    if (comparisonJob || !selectedProgram) return
    let url
    try {
        const wasm = Uint8Array.from(atob($('bench-wasm').textContent), c => c.charCodeAt(0))
        const script = $('bench-worker').textContent
        url = URL.createObjectURL(new Blob([script], { type: 'text/javascript' }))
        const worker = (comparisonJob = new Worker(url))
        worker.onerror = event => {
            event.preventDefault()
            if (comparisonJob === worker)
                failedSong('The local worker stopped. Open Compare.html in a recent desktop Chrome browser.')
        }
        worker.onmessage = ({ data }) => {
            if (comparisonJob !== worker) return
            if (data.error) return failedSong(data.error)
            if (data.result) {
                worker.terminate()
                comparisonJob = null
                redrawSong()
                songMessage('Comparison ready. Change a setting to run again.')
                displaySong(data.result)
                return
            }
            $('progress').value = data.progress
            songMessage(
                data.progress < 30
                    ? 'Starting LSDj…'
                    : data.progress < 100
                      ? 'Rendering both engines…'
                      : 'Measuring the audio…',
            )
        }
        worker.postMessage(
            {
                wasm,
                rom: selectedProgram,
                song: selectedSong,
                color: $('chip').value === 'cgb',
                frames: Number($('duration').value),
            },
            [wasm.buffer],
        )
        $('progress').value = 0
        songMessage('Verifying the program…')
        redrawSong()
    } catch (e) {
        failedSong('The comparison could not start. Try desktop Chrome with this local file.')
    } finally {
        if (url) URL.revokeObjectURL(url)
    }
}
function registerLog() {
    const t = currentTake()
    if (!t.privateSong) return
    const lines = ['sample_from_trigger,address_hex,value_hex']
    const hex = (value, n) => value.toString(16).padStart(n, '0').toUpperCase()
    for (let i = 0; i < t.events.length; i += 2) {
        const pair = t.events[i + 1]
        lines.push(`${t.events[i]},0x${hex(0xff00 + (pair >> 8), 4)},0x${hex(pair & 255, 2)}`)
    }
    const a = document.createElement('a')
    a.download = 'Nibble-' + t.name.replace(/[^A-Za-z0-9_-]/g, '_') + '-LSDj.csv'
    a.href = URL.createObjectURL(new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/csv' }))
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
$('trace').onclick = registerLog
$('pick-rom').onclick = () => $('program').click()
$('pick-project').onclick = () => $('project').click()
for (const id of ['program', 'project'])
    $(id).onchange = e => {
        if (e.target.files.length) songFiles(e.target.files)
        e.target.value = ''
    }
$('use-default').onclick = () => {
    selectedSong = null
    $('duration').value = '338688'
    songMessage('Bit Test selected. The comparison starts at row 00.')
    redrawSong()
}
$('dismiss-song').onclick = () => songDialog.close()
songDialog.onclose = cancelSong
$('compare-song').onclick = $('song-edit').onclick = openSong
$('run-song').onclick = startSong
$('forget').onclick = $('song-remove').onclick = clearSong
window.addEventListener('pagehide', cancelSong)
