// SPDX-License-Identifier: MPL-2.0
// New projects only. Never modify an existing save or a ROM. Musical data for
// the exchange file is read from the user's current, validated Nibble project.
function packSong(ram, name, startBlock = 0) {
    const chunks = [new Uint8Array(512)]
    let p = 0
    function add(bytes) {
        if (p + bytes.length > 509) {
            chunks.at(-1).set([224, startBlock + chunks.length + 1], p)
            chunks.push(new Uint8Array(512))
            p = 0
        }
        chunks.at(-1).set(bytes, p)
        p += bytes.length
    }
    for (let i = 0; i < ram.length; ) {
        const v = ram[i]
        let count = 1
        while (i + count < ram.length && count < 255 && ram[i + count] === v) count++
        if (count >= 4 && v !== 192) {
            add([192, v, count])
            i += count
        } else {
            add(v === 192 || v === 224 ? [v, v] : [v])
            i++
        }
    }
    chunks.at(-1).set([224, 255], p)
    const out = new Uint8Array(9 + 512 * chunks.length)
    writeAscii(out, 0, name.slice(0, 8))
    out[8] = 1
    chunks.forEach((a, i) => out.set(a, 9 + 512 * i))
    return out
}
function makeCartridge(p, defaults) {
    const r = new Uint8Array(32768),
        o = offsets
    if (textAt(p, 0, 4) !== 'NIB1' || p.length !== 32536) throw Error('Expected a Nibble project.')
    const blank = defaults.subarray(o.inst + 63 * 32, o.inst + 64 * 32)
    const title =
        textAt(p, 8, 8)
            .toUpperCase()
            .replace(/[^A-Z0-9_ -]/g, '_') || 'NIBBLE'
    for (const pos of [0x1e78, 0x3e80, 0x7ff0]) writeAscii(r, pos, 'rb')
    r[0x7fff] = 22
    r[0x3fb4] = p[16]
    r[0x3fb5] = p[17]
    r[0x3fba] = 7
    r[0x3fbb] = 2
    r[0x3fc0] = +!p[31]
    r.set(p.subarray(27, 31), 0x3fc6)
    r.fill(255, 0x0ff0, 0x1000)
    let marks = 0
    for (let i = 0; i < 256; i++)
        if (p[o.mark + (i >> 3)] & (1 << (i & 7))) {
            if (marks < 16 && i < 255) r[0xff0 + marks] = i
            marks++
        }
    const used = new Set(p.subarray(27, 31))
    const bit = (ptr, index) => (r[ptr + (index >> 3)] |= 1 << (index & 7))
    const groove = n => (n === 0 ? p[18] : n === p[18] ? 0 : n)
    function arg(fx, a) {
        if (fx === 1 && a < 32) r[0x2020 + a] = 1
        return fx === 7 ? groove(a & 31) : a
    }
    r.set(p.subarray(o.song, o.mark), 0x1290)
    for (let i = 0; i < 1024; i++) if (r[0x1290 + i] < 128) bit(0x3ea2, r[0x1290 + i])
    for (let i = 0; i < 2048; i++) {
        const f = p[o.chain + 2 * i]
        if (f !== 255) {
            bit(0x3e82, f)
            bit(0x3ea2, i >> 4)
        }
        r[0x2080 + i] = f
        r[0x2880 + i] = p[o.chain + 2 * i + 1]
    }
    let kits = false,
        speech = false,
        cuts = 0
    for (let i = 0; i < 4080; i++) {
        const pos = o.phrase + 4 * i
        let [n, inst, fx, a] = p.subarray(pos, pos + 4)
        if (n === 254 && (inst >= 64 || p[o.inst + inst * 32 + 5] !== 2)) {
            n = 0
            inst = 255
            fx = 9
            a = 0
            cuts++
        }
        if (n || fx || inst !== 255) bit(0x3e82, i >> 4)
        if (inst < 64) used.add(inst)
        if (inst === 64) speech = true
        r[i] = n
        r[0x7000 + i] = inst
        r[0x4000 + i] = fx
        r[0x4ff0 + i] = arg(fx, a)
    }
    for (let i = 0; i < 64; i++) {
        const v = p.subarray(o.inst + i * 32, o.inst + (i + 1) * 32),
            s = p.subarray(o.slice + i * 8, o.slice + (i + 1) * 8)
        const type = v[5],
            dest = 0x3080 + 16 * i,
            d = r.subarray(dest, dest + 16)
        if (!used.has(i) && v.every((y, j) => y === blank[j]) && !s.some(Boolean)) continue
        r[0x2040 + i] = 1
        writeAscii(r, 0x1e7a + 5 * i, textAt(v, 0, 5))
        d[0] = type
        d[5] = (v[14] & 7) | (v[20] << 3) | [0, 16, 128, 64][v[13]]
        if (v[19] < 32) {
            d[6] = 32 | v[19]
            r[0x2020 + v[19]] = 1
        }
        d[7] = v[10]
        d[8] = v[15]
        if (type !== 2 && !v[16]) d[5] |= 32
        if (type === 0 || type === 3) {
            d[1] = v[6]
            d[9] = v[7]
            d[10] = v[8]
            d[3] = v[9] ? 64 + ((64 - v[9]) & 63) : 0
            if (type === 0) {
                d[2] = v[18]
                d[4] = v[12]
                d[7] |= v[11] << 6
                d[11] = v[17]
            } else {
                d[2] = v[27]
                d[4] = 49
            }
        } else {
            d[1] = 0x88 | ([0, 3, 2, 1][v[26]] << 5)
            d[4] = 255
            if (type === 1) {
                d[2] = v[25]
                d[3] = v[21]
                d[9] = v[22]
                d[10] = 0xd0 | (15 - v[24])
                d[11] = v[23] - 4
                d[12] = v[17]
            } else {
                kits = true
                // Imported instruments keep numbers from the original cartridge
                // even when a local percussion substitute is being auditioned.
                d[2] = (s[6] && s[6] <= 64 ? s[6] - 1 : v[28]) | (v[31] << 6) | (s[4] === 2 ? 128 : 0)
                d[3] = s[2]
                d[5] = (d[5] & ~96) | (s[4] ? 64 : 0) | (s[5] ? 32 : 0)
                d[8] = v[17]
                d[9] = (s[7] && s[7] <= 64 ? s[7] - 1 : v[29]) | (s[5] === 2 ? 128 : 0)
                d[10] = 0xd0 | v[30]
                d[11] = s[3]
                d[12] = s[0]
                d[13] = s[1]
            }
        }
    }
    for (let i = 0; i < 512; i++) {
        const a = o.table + 6 * i,
            t = p.subarray(a, a + 6)
        if (t.some(Boolean)) r[0x2020 + (i >> 4)] = 1
        r[0x1690 + i] = t[0]
        r[0x3480 + i] = t[1]
        r[0x3680 + i] = t[2]
        r[0x3880 + i] = arg(t[2], t[3])
        r[0x3a80 + i] = t[4]
        r[0x3c80 + i] = arg(t[4], t[5])
        r[0x1090 + 16 * groove(i >> 4) + (i & 15)] = p[o.groove + i]
    }
    r.set(p.subarray(o.wave, o.synth), 0x6000)
    for (let i = 0; i < 16; i++) {
        const s = p.subarray(o.synth + i * 16, o.synth + (i + 1) * 16)
        // Preserve the rendered frames. Explicit regeneration is an edit.
        if (p[32 + i]) bit(0x3fc4, i)
        r.set(
            [
                [1, 0, 2, 3][s[0]],
                s[1],
                s[6] * 16 + s[12],
                s[2],
                s[3],
                s[4],
                s[5],
                s[9],
                s[7],
                s[10],
                s[11],
                s[15],
                s[13],
                s[8] - 15,
                s[14] - 15,
            ],
            0x3eb2 + i * 16,
        )
    }
    for (let i = 0; i < 14; i++) {
        const pos = o.word + i * 36
        writeAscii(r, 0x1dd0 + i * 3, textAt(p, pos, 3))
        for (let row = 0; row < 16; row++) {
            const target = 0x1890 + i * 32 + 2 * row
            r[target] = p[pos + 4 + row]
            r[target + 1] = p[pos + 20 + row]
        }
    }
    const data = packSong(r, title),
        test = expandSong(data, 0)
    if (!test.every((v, i) => v === r[i])) throw Error('Compressed project verification failed.')
    const notes = [
        'Use the project in LSDj 9.4.2. Keep your original .nib file. This exchange format does not store mixer settings, the FM-1 clock, or a user sample bank.',
    ]
    if (kits || speech) notes.push('Kit and speech playback will use the receiving cartridge’s sounds.')
    if (cuts) notes.push('OFF cells were mapped to K00.')
    if (marks > 16 || p[o.mark + 31] & 128) notes.push('Only 16 bookmarks below row FF fit.')
    if (p[18])
        notes.push('The default groove was exchanged with groove 00 and direct G commands were remapped.')
    return { data, notes, title, ram: r }
}

// A fresh 128 KiB SRAM image. Song 00 starts in working memory and
// has its own directory entry. Never open or patch an existing save.
function newSave(songs) {
    if (songs.length < 1 || songs.length > 32) throw Error('Choose between one and 32 songs.')
    const sav = new Uint8Array(131072)
    sav.fill(255, 0x8141, 0x8200)
    writeAscii(sav, 0x813e, 'jk')
    let start = 0
    for (const [i, song] of songs.entries()) {
        if (song.ram?.length !== 32768 || song.ram[0x7fff] !== 22) throw Error('Invalid working song.')
        const packed = packSong(song.ram, song.title, start)
        const blocks = (packed.length - 9) / 512
        if (start + blocks > 191) throw Error('Only 191 blocks fit. Select fewer songs and try again.')
        if (!i) sav.set(song.ram, 0)
        sav.set(packed.subarray(0, 8), 0x8000 + i * 8)
        sav[0x8100 + i] = packed[8]
        sav.fill(i, 0x8141 + start, 0x8141 + start + blocks)
        sav.set(packed.subarray(9), 0x8200 + start * 512)
        start += blocks
    }
    const entries = savedSongs(sav)
    if (entries.length !== songs.length) throw Error('Save directory verification failed.')
    for (const entry of entries) {
        const original = songs[entry.slot].ram
        if (!expandSong(sav, entry.block, entry.slot).every((v, i) => v === original[i]))
            throw Error('Save data verification failed.')
    }
    return sav
}
async function exportLsdj() {
    try {
        const { project } = await query({ type: 'dump' })
        const { data, notes, title } = makeCartridge(project, preview.template())
        dialog(
            'Export LSDj project',
            '<p id="caveat"></p><p class="fine">Experimental exchange format. Verify playback in an emulator before using the project on a cartridge.</p><div class="end"><button id="back-exp">Back</button><button id="ok-exp" class="primary">Export .lsdsng</button></div>',
        )
        $('caveat').textContent = notes.join(' ')
        $('back-exp').onclick = exportMenu
        $('ok-exp').onclick = () => {
            download(safeName(title) + '.lsdsng', data)
            dismiss()
        }
    } catch (error) {
        fail(error)
    }
}

async function exportSave() {
    try {
        const { project } = await query({ type: 'dump' })
        const local = new NibbleMachine(wasm, flash)
        const defaults = local.template()
        const currentSong = makeCartridge(project, defaults)
        dialog(
            'LSDj cartridge save',
            `<p>Start a new 128 KiB save with your current song in working memory and slot 00. Optionally add songs from this browser.</p>
            <div class="save-list" id="save-list"></div>
            <div class="save-space">
             <div><span id="save-total"></span><span id="save-blocks"></span></div>
             <progress aria-label="Cartridge storage used" max="191" id="save-meter"></progress>
            </div>
            <p id="save-notes" aria-live="polite" class="fine"></p>
            <div class="end"><button id="save-back">Back</button><button id="save-download" class="primary">Export .sav</button></div>`,
        )
        const choices = []
        const add = (name, song, index) => {
            const row = document.createElement('label')
            const title = document.createElement('span')
            const info = document.createElement('span')
            const box = document.createElement('input')
            box.type = 'checkbox'
            box.disabled = !song || index < 0
            box.checked = index < 0
            box.id = index < 0 ? 'save-work' : 'save-slot-' + index
            const blocks = song ? (song.data.length - 9) / 512 : 0
            title.textContent = name
            info.textContent = song ? song.title : 'Empty'
            row.append(box, title, info)
            $('save-list').appendChild(row)
            choices.push({ box, blocks, song })
            box.onchange = update
        }
        function selection() {
            return choices.filter(item => item.box.checked && item.song)
        }
        function update() {
            const selected = selection()
            const total = selected.reduce((n, item) => n + item.blocks, 0)
            const tooLarge = total > 191
            $('save-blocks').textContent = total + ' / 191 blocks'
            $('save-total').textContent = selected.length === 1 ? '1 song' : selected.length + ' songs'
            $('save-meter').value = total
            $('save-download').disabled = tooLarge
            const notes = [...new Set(selected.flatMap(item => item.song.notes.slice(1)))]
            $('save-notes').textContent = tooLarge
                ? 'The selection is too large. Uncheck a song to free space.'
                : [
                      'For LSDj 9.4.2. Keep your original save separate. Mixer, clock and user samples stay in Nibble.',
                      ...notes,
                  ].join(' ')
        }
        add('Current', currentSong, -1)
        for (let i = 0; i < 4; i++) {
            const bytes = local.slot(i)
            add('Slot ' + 'ABCD'[i], bytes && makeCartridge(bytes, defaults), i)
        }
        update()
        $('save-back').onclick = exportMenu
        $('save-download').onclick = () => {
            try {
                const file = newSave(selection().map(item => item.song))
                download(safeName(currentSong.title) + '.sav', file)
                dismiss()
            } catch (error) {
                fail(error)
            }
        }
    } catch (error) {
        fail(error)
    }
}
