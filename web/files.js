// SPDX-License-Identifier: MPL-2.0
const exportedGeneration = new Set()
const safeName = t => t.replace(/[^A-Za-z0-9-_]+/g, '_').replace(/^_+|_+$/g, '') || 'UNTITLED'
function download(name, data, mime = 'application/octet-stream') {
    const a = document.createElement('a'),
        uri = URL.createObjectURL(new Blob([data], { type: mime }))
    a.href = uri
    a.download = name
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(uri), 60000)
}
function fail(error) {
    dialog(
        'Couldn’t finish',
        '<p id="error-detail"></p><div class="end"><button id="dismiss-error">Close</button></div>',
    )
    $('error-detail').textContent = error.message || String(error)
    $('dismiss-error').onclick = dismiss
}
function beginNew() {
    dialog(
        'New song',
        `<p>Start blank or open an editable sound check. The four save slots and user kit stay intact.</p>
        ${state?.[16] ? '<p><strong>Unsaved changes in the current song will be lost.</strong></p>' : ''}
        <button class="wide primary" id="blank">Blank song <span>128 BPM</span></button>
        <button class="wide" id="demo">Bit Test <span>125 BPM</span></button>
        <button class="wide" id="keywaves">Key Waves <span>Draw a wave · 128 BPM</span></button>
        <button class="wide" id="pulsesweep">Pulse Sweep <span>PU1 · 128 BPM</span></button>`,
    )
    $('blank').onclick = () => install(preview.template(0), false)
    $('demo').onclick = () => install(preview.template(1), false)
    $('keywaves').onclick = () => install(preview.template(2), false)
    $('pulsesweep').onclick = () => install(preview.template(3), false)
}
async function install(bytes, kit) {
    try {
        const answer = await query({ type: 'open', bytes, kit })
        if (answer.result < 0)
            throw Error('Stop playback and release all keys before replacing the user kit.')
        if (answer.result !== 1)
            throw Error('The file failed its size, checksum or data checks. Your current song is unchanged.')
        dismiss()
        toast(kit ? 'User kit loaded · WAV instrument 0B' : 'Song ready')
    } catch (error) {
        fail(error)
    }
}
function openMenu() {
    dialog(
        'Open',
        `<p>Choose a file on this computer or drop it onto the instrument.</p>
        <button id="open-project" class="wide primary">Project or kit <span>.nib · .nbk</span></button>
        <button id="open-cartridge" class="wide">Import LSDj <span>.sav · .lsdsng · .kit</span></button>
        <button id="make-kit" class="wide">Build a user kit <span>1–15 sounds</span></button>
        <button id="open-slot" class="wide">Local slots <span>A–D</span></button>
        <button id="usb-files" class="wide">FM-1 transfer <span>USB MIDI</span></button>
        <p class="fine">Imported projects open as unsaved songs.</p>`,
    )
    for (const [id, types] of [
        ['open-project', '.nib,.nbk'],
        ['open-cartridge', '.sav,.lsdsng,.kit'],
    ]) {
        $(id).onclick = () => {
            $('choose').accept = types
            $('choose').click()
        }
    }
    $('make-kit').onclick = () => $('choose-hits').click()
    $('usb-files').onclick = transferMenu
    $('open-slot').onclick = () => {
        dismiss()
        chord('SAVE')
    }
}
async function confirmFile(bytes, kit, notes = [], cartridge = false) {
    const check = new NibbleMachine(wasm, null)
    if (check.open(bytes, kit) !== 1)
        throw Error(
            'Invalid file or unsupported version. Size, labels, ranges and CRC are checked before opening.',
        )
    const name = kit ? 'Install user kit' : textAt(bytes, 8, 8) || 'Untitled'
    let action = kit ? 'Install kit' : 'Open song'
    const warn =
        kit && state?.[30]
            ? 'This replaces the shared user kit for every song in this browser. Export the old kit first if you want to keep it.'
            : !kit && state?.[16]
              ? 'Unsaved changes in the current song will be lost.'
              : ''
    dialog(
        name,
        `<p id="chosen"></p><p id="limitations" class="fine"></p>${warn ? `<p><strong>${warn}</strong></p>` : ''}
       <div class="end"><button id="no">Cancel</button><button id="yes" class="primary">${action}</button></div>`,
    )
    $('chosen').textContent = kit
        ? 'Use instrument 0B on WAV to play this kit. Stop playback before installing it.'
        : `This song will open in memory at ${bytes[16] < 40 ? bytes[16] + 256 : bytes[16]} BPM. Your saved slots stay intact.`
    $('limitations').textContent = notes.join(' ')
    const links = cartridge ? kitLinks(bytes) : null
    let mapping = null
    if (links?.size && state?.[30]) {
        const label = document.createElement('label')
        label.textContent = 'Use the shared user kit for'
        mapping = document.createElement('select')
        mapping.id = 'kit-map'
        mapping.add(new Option('None · use local sounds', ''))
        for (const id of [...links.keys()].sort((a, b) => a - b))
            mapping.add(new Option('Cartridge bank ' + hex(id), id))
        label.appendChild(mapping)
        $('limitations').after(label)
    }
    $('yes').onclick = () => {
        const project = mapping?.value ? linkUserKit(bytes, Number(mapping.value)) : bytes
        install(project, kit)
    }
    $('no').onclick = dismiss
}
async function readFiles(files) {
    if (!files.length) return
    try {
        await ready
        const file = files[0],
            ext = file.name.split('.').pop().toLowerCase()
        if (files.length > 1 || !['nib', 'nbk', 'kit', 'sav', 'lsdsng'].includes(ext))
            return await buildKit(files)
        if (file.size > 512 * 1024) throw Error('This file is too large for a cartridge or a Nibble project.')
        const original = new Uint8Array(await file.arrayBuffer())
        if (ext === 'kit') {
            const { kit, notes } = importKit(original)
            await confirmFile(kit, true, notes)
        } else if (ext === 'sav' || ext === 'lsdsng') {
            const slots = ext === 'sav' ? savedSongs(original) : []
            if (slots.length) {
                dialog(
                    'Choose a song',
                    '<p>The working copy can include changes made since the last save.</p><label>Song<select id="which-song"></select></label><div class="end"><button id="pick-song" class="primary">Review import</button></div>',
                )
                const el = $('which-song')
                el.add(new Option('Working memory', ''))
                slots.forEach((item, i) =>
                    el.add(new Option(hex(item.slot) + ' · ' + item.name + ' v' + hex(item.version), i)),
                )
                $('pick-song').onclick = async () => {
                    try {
                        const chosen = el.value === '' ? null : slots[Number(el.value)]
                        const { project, notes } = readCartridge(
                            original,
                            ext,
                            file.name,
                            preview.template(),
                            chosen,
                        )
                        await confirmFile(project, false, notes, true)
                    } catch (error) {
                        fail(error)
                    }
                }
            } else {
                const { project, notes } = readCartridge(original, ext, file.name, preview.template())
                await confirmFile(project, false, notes, true)
            }
        } else await confirmFile(ext === 'nbk' ? upgradeKit(original) : original, ext === 'nbk')
    } catch (error) {
        fail(error)
    }
}
async function buildKit(files) {
    if (files.length > 15) throw Error('A kit holds up to 15 sounds. Select fewer files.')
    const clips = [...files].sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }))
    const kit = emptyKit()
    const decoder = new OfflineAudioContext(1, 1, 11468)
    const names = []
    let end = 0
    for (let i = 0; i < 15; i++) {
        const file = clips[i]
        if (file) {
            if (file.size > 16 * 1024 * 1024)
                throw Error('Use short audio samples. Each source file may be at most 16 MB.')
            const audio = await decoder.decodeAudioData(await file.arrayBuffer())
            if (end + audio.length > 32576)
                throw Error(
                    'These clips exceed 32,576 samples (2.84 s total). Trim the clips or select fewer and try again.',
                )
            const channels = Array.from({ length: audio.numberOfChannels }, (_, j) => audio.getChannelData(j))
            const name = file.name
                .replace(/\.[^.]*$/, '')
                .replace(/[^a-z0-9]/gi, '')
                .slice(0, 4)
                .toUpperCase()
                .padEnd(4, ' ')
            names.push(name.trim())
            writeAscii(kit, 8 + i * 4, name)
            for (let j = 0; j < audio.length; j++) {
                let x = 0
                for (const ch of channels) x += ch[j]
                // DMG DAC voltage falls as the four-bit code rises.
                const v = Math.max(0, Math.min(15, Math.round(7.5 - (8 * x) / channels.length)))
                if (end & 1) kit[98 + (end >> 1)] = (kit[98 + (end >> 1)] & 240) | v
                else kit[98 + (end >> 1)] = (v << 4) | 8
                end++
            }
        } else writeAscii(kit, 8 + i * 4, '----')
        kit[68 + i * 2] = end & 255
        kit[69 + i * 2] = end >> 8
    }
    await confirmFile(seal(kit), true, [
        `4-bit mono · 11,468 Hz · ${(end / 11468).toFixed(2)} s.`,
        names.join(' / '),
    ])
}
function exportMenu() {
    dialog(
        'Export',
        `<p>Keep the editable project or render a mix, isolated track or six-channel recording.</p>
        <button id="exp-project" class="wide primary">Project file <span>.nib</span></button>
        <button id="exp-audio" class="wide">Render audio <span>16-bit WAV</span></button>
        <button id="exp-lsdj" class="wide">LSDj project <span>.lsdsng</span></button>
        <button id="exp-save" class="wide">LSDj cartridge save <span>.sav</span></button>
        <button id="exp-kit" class="wide" ${state?.[30] ? '' : 'disabled'}>User kit <span>${state?.[30] ? '.nbk' : 'Empty'}</span></button>
        <button id="cart-kit" class="wide" ${state?.[30] ? '' : 'disabled'}>LSDj kit <span>.kit</span></button>
        <button id="usb-files" class="wide">FM-1 transfer <span>USB MIDI</span></button>
        <p class="fine">The user kit is separate from the project. Save both if a song uses your own samples.</p>`,
    )
    $('usb-files').onclick = transferMenu
    $('exp-project').onclick = async () => {
        try {
            const { project, state: v } = await query({ type: 'dump' })
            download(safeName(textAt(project, 8, 8)) + '.nib', project)
            exportedGeneration.add(v[17])
            dismiss()
        } catch (error) {
            fail(error)
        }
    }
    $('exp-kit').onclick = async () => {
        try {
            const { kit } = await query({ type: 'dump' })
            if (kit) download('user.nbk', kit)
            dismiss()
        } catch (error) {
            fail(error)
        }
    }
    $('cart-kit').onclick = async () => {
        try {
            const { kit } = await query({ type: 'dump' })
            const bytes = exportKit(kit)
            download(safeName(textAt(kit, kitName, 6)) + '.kit', bytes)
            dismiss()
        } catch (error) {
            fail(error)
        }
    }
    $('exp-audio').onclick = audioExport
    $('exp-lsdj').onclick = exportLsdj
    $('exp-save').onclick = exportSave
}
function audioExport() {
    dialog(
        'Render WAV',
        `<p>Render from song row 00. Your playback and edits can continue while the file is created.</p>
        <label>Length <input id="length" type="number" min="1" max="300" value="4"></label>
        <label>Unit <select id="unit"><option value="bars">4/4 bars at initial tempo</option><option value="seconds">Seconds</option></select></label>
        <label>Channels <select id="stem"><option value="-1">Current mix</option><option value="-2">All tracks</option><option value="-3" ${state[41] ? 'selected' : ''}>USB layout · mix + 4 stems</option>${trackNames.map((n, i) => `<option value="${i}">${n}</option>`).join('')}</select></label>
        <p class="fine" id="wav-mode"></p>
        <p class="fine">44.1 kHz · 16-bit PCM · up to 5 minutes. Use seconds for tempo changes or uneven grooves.</p>
        <progress max="1" value="0" id="progress" hidden></progress>
        <div class="end"><button id="cancel">Cancel</button><button id="render" class="primary">Render WAV</button></div>`,
    )
    const trackInfo = () => {
        $('wav-mode').textContent =
            $('stem').value === '-3'
                ? `Six discrete channels for a DAW. Stereo 1–2, PU1 3, PU2 4, WAV 5, NOI 6. Stems ${state[42] ? 'PRE · before mutes and levels' : 'POST · follows mutes and levels'} · ${['−6', '0', '+6'][state[43]]} dB. Set these on GLO row 5.`
                : 'Stereo left and right.'
    }
    trackInfo()
    $('stem').onchange = trackInfo
    $('cancel').onclick = dismiss
    $('render').onclick = async () => {
        const length = Number($('length').value),
            bars = $('unit').value === 'bars',
            stem = Number($('stem').value)
        const progress = $('progress')
        $('render').disabled = true
        progress.hidden = false
        try {
            const { project, kit, state: v } = await query({ type: 'dump' })
            const bpm = project[16] < 40 ? project[16] + 256 : project[16]
            const seconds = bars ? (length * 240) / bpm : length
            if (!Number.isFinite(seconds) || seconds < 0.01 || seconds > 300)
                throw Error('Choose a duration from 0.01 to 300 seconds.')
            const mask =
                stem >= 0 ? 15 ^ (1 << stem) : stem === -2 ? 0 : v[12] >= 0 ? 15 ^ (1 << v[12]) : v[11]
            const bounce = new NibbleMachine(wasm, null, 4096)
            if (kit) bounce.open(kit, true)
            if (!bounce.open(project) || !bounce.e.nb_web_bounce(mask, 0))
                throw Error('The first song row is empty. Put a phrase at row 00 before rendering.')
            const frames = Math.round(seconds * 44100)
            const multi = stem === -3,
                channels = multi ? 6 : 2,
                offset = multi ? 68 : 44
            const wav = new Uint8Array(offset + frames * channels * 2),
                view = new DataView(wav.buffer)
            writeAscii(wav, 0, 'RIFF')
            view.setUint32(4, wav.length - 8, true)
            writeAscii(wav, 8, 'WAVEfmt ')
            view.setUint32(16, multi ? 40 : 16, true)
            view.setUint16(20, multi ? 0xfffe : 1, true)
            view.setUint16(22, channels, true)
            view.setUint32(24, 44100, true)
            view.setUint32(28, 44100 * channels * 2, true)
            view.setUint16(32, channels * 2, true)
            view.setUint16(34, 16, true)
            if (multi) {
                // WAVEFORMATEXTENSIBLE with a zero speaker mask. These are
                // discrete tracker lanes and should not be downmixed as 5.1.
                view.setUint16(36, 22, true)
                view.setUint16(38, 16, true)
                view.setUint32(40, 0, true)
                wav.set([1, 0, 0, 0, 0, 0, 16, 0, 128, 0, 0, 170, 0, 56, 155, 113], 44)
            }
            writeAscii(wav, offset - 8, 'data')
            view.setUint32(offset - 4, frames * channels * 2, true)
            const pcm = f => Math.min(32767, Math.max(-32768, Math.round(32768 * f)))
            for (let s = 0; s < frames; s += 1024) {
                const n = Math.min(frames - s, 1024)
                if (multi) {
                    const ptr = bounce.e.nb_web_six(n, v[42], v[43])
                    if (!ptr) throw Error('The multichannel render could not start.')
                    wav.set(bounce.bytes(ptr, n * 12), offset + s * 12)
                } else {
                    bounce.render(n)
                    for (let i = 0; i < n; i++) {
                        view.setInt16(44 + (s + i) * 4, pcm(bounce.l[i]), true)
                        view.setInt16(46 + (s + i) * 4, pcm(bounce.r[i]), true)
                    }
                }
                if (s % 65536 === 0) {
                    progress.value = s / frames
                    await new Promise(done => setTimeout(done, 0))
                    if (!progress.isConnected || !modal.open) return
                }
            }
            download(
                safeName(textAt(project, 8, 8)) +
                    (multi ? '-6ch' : stem < 0 ? '' : '-' + trackNames[stem]) +
                    '.wav',
                wav,
                'audio/wav',
            )
            dismiss()
            toast('WAV rendered')
        } catch (error) {
            fail(error)
        }
    }
}
$('new').onclick = beginNew
$('open').onclick = openMenu
$('export').onclick = exportMenu
for (const id of ['choose', 'choose-hits'])
    $(id).onchange = e => {
        const files = Array.from(e.target.files)
        e.target.value = ''
        readFiles(files)
    }
document.ondragover = e => {
    if (e.dataTransfer.types.includes('Files')) {
        e.preventDefault()
        $('drop').hidden = false
    }
}
document.ondragleave = e => {
    if (!e.relatedTarget) $('drop').hidden = true
}
document.ondrop = e => {
    e.preventDefault()
    $('drop').hidden = true
    if (!usbBusy) readFiles(Array.from(e.dataTransfer.files))
}
