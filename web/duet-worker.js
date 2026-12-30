// SPDX-License-Identifier: MPL-2.0
// No files, ports, timers, or network are exposed to the guest. The only
// input to SameBoy is a verified user-selected program and a separate save.
const romId = '511467aef585d531a0cdb53bbc53f17f15c5ce8297d1ea39aa184f78ed0e5251'
const hex = n => n.toString(16).toUpperCase().padStart(2, '0')
const notices = {
    [-1]: 'The native project did not pass validation. Reopen it in Nibble first.',
    [-2]: 'Start your song on row 00, then export it again.',
    [-3]: 'This program does not use the expected save size.',
    [-4]: 'No Nibble notes in the first 12 seconds. Check the starting row.',
    [-5]: 'LSDj changed the song during startup. Save in LSDj 9.4.2 or open the project in Nibble first.',
    [-6]: 'No LSDj trigger in the first 12 seconds. Check the starting row.',
}
async function instance(wasm) {
    let exports
    const absent = () => 8
    const host = {
        fd_write: absent,
        fd_close: absent,
        fd_fdstat_get: absent,
        fd_seek: absent,
        fd_prestat_get: absent,
        fd_prestat_dir_name: absent,
        proc_exit() {
            throw Error('The comparison stopped before playback.')
        },
        clock_time_get(clock, precision, addr) {
            new DataView(exports.memory.buffer).setBigUint64(addr, 0n, true)
            return 0
        },
    }
    const result = await WebAssembly.instantiate(wasm, { wasi_snapshot_preview1: host })
    exports = result.instance.exports
    exports._initialize()
    return exports
}

async function install(e, program, file) {
    const bytes = (slot, n) => new Uint8Array(e.memory.buffer, e.buffer(slot), n)
    if (!program || program.size !== 1048576) throw Error('Select the unzipped 1 MiB LSDj 9.4.2 .gb file.')
    const rom = new Uint8Array(await program.arrayBuffer())
    if (!self.crypto?.subtle) throw Error('Open this local file in desktop Chrome to verify LSDj.')
    const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', rom))
    if (Array.from(hash, hex).join('').toLowerCase() !== romId)
        throw Error('This file differs from the original LSDj 9.4.2 release. Choose an unmodified copy.')
    bytes(0, rom.length).set(rom)
    rom.fill(0)
    const len = e.project(0)
    const defaults = bytes(2, len).slice()
    const ext = file?.name.split('.').pop().toLowerCase()
    if (file && (file.size > 131072 || !['lsdsng', 'sav', 'nib'].includes(ext)))
        throw Error('Select a .nib, .lsdsng or .sav project up to 128 KiB.')
    const source = file ? new Uint8Array(await file.arrayBuffer()) : null
    let song, notes
    if (!file || ext === 'nib') {
        if (!file) e.project(1)
        else {
            if (source.length !== len) throw Error('This .nib file has the wrong size.')
            bytes(2, len).set(source)
        }
        if (!e.valid()) throw Error('The .nib checksum or song data is invalid.')
        song = makeCartridge(bytes(2, len), defaults)
        notes = song.notes
    } else {
        const result = readCartridge(source, ext, file.name, defaults)
        const ram = ext === 'lsdsng' ? expandSong(source, 0) : source.subarray(0, 32768)
        if (ram[0x7fff] !== 22)
            throw Error('This test expects format 22. Open the older song in Nibble and export a .nib first.')
        bytes(2, len).set(result.project)
        if (!e.valid()) throw Error(notices[-1])
        song = { title: textAt(result.project, 8, 8), ram }
        notes = result.notes
    }
    bytes(1, 131072).set(newSave([song]))
    return { name: song.title, notes, bpm: song.ram[0x3fb4] + (song.ram[0x3fb4] < 40 ? 256 : 0) }
}
function measure(sides) {
    let aa = 0,
        bb = 0,
        ab = 0,
        ap = 0,
        bp = 0,
        sp = 0
    const spec = new Float64Array(bins / 2 + 1)
    for (let c = 0; c < 2; c++) {
        const x = sides[0][c],
            y = sides[1][c]
        let a = 0,
            b = 0
        for (let i = 0; i < x.length; i++) {
            a += x[i]
            b += y[i]
            aa += x[i] * x[i]
            bb += y[i] * y[i]
            ab += x[i] * y[i]
        }
        aa -= (a * a) / x.length
        bb -= (b * b) / y.length
        ab -= (a * b) / x.length
        for (let i = bins / 2; i <= x.length - bins / 2; i += bins / 2) {
            spec.set(transform(x, i, true).subarray(0, spec.length))
            const yy = transform(y, i, true)
            for (let k = 1; k < spec.length; k++) {
                ap += spec[k] * spec[k]
                bp += yy[k] * yy[k]
                sp += spec[k] * yy[k]
            }
        }
    }
    const valid = aa > 1e-6 && bb > 1e-6
    if (aa < 1e-6 && bb < 1e-6)
        throw Error('Both tracks are silent. Check panning and the start of the song.')
    return {
        score: ap > 0 && bp > 0 ? Math.min(1, sp / Math.sqrt(ap * bp)) : null,
        raw: valid ? ab / Math.sqrt(aa * bb) : null,
        db: valid ? 10 * Math.log10(bb / aa) : null,
        quiet: valid ? null : aa > bb ? 'Nibble' : 'LSDj',
    }
}
async function render({ rom, song, wasm, color, frames }) {
    const e = await instance(wasm)
    const meta = await install(e, rom, song)
    let status = e.begin(+color, frames)
    let shown = -1
    while (status >= 0 && status < 100) {
        if (status !== shown) {
            shown = status
            self.postMessage({ progress: status })
        }
        status = e.step()
    }
    if (status !== 100) throw Error(notices[status] || 'Cannot run this project.')
    self.postMessage({ progress: 100 })
    const samples = [3, 4].map(which => {
        const pcm = new Int16Array(e.memory.buffer, e.buffer(which), frames * 2)
        return [0, 1].map(c => Float32Array.from({ length: frames }, (_, i) => pcm[2 * i + c] / 32768))
    })
    const stats = measure(samples)
    const strikes = Array.from(new Uint32Array(e.memory.buffer, e.buffer(5), 4))
    const writes = e.detail(2)
    const events = new Int32Array(e.memory.buffer, e.buffer(6), Math.min(32768, writes) * 2).slice()
    self.postMessage(
        {
            result: {
                ...meta,
                ...stats,
                samples,
                color,
                strikes,
                writes,
                events,
                skipped: [e.detail(0), e.detail(1)],
            },
        },
        [events.buffer, ...samples.flat().map(channel => channel.buffer)],
    )
}
self.onmessage = event => {
    render(event.data).catch(err =>
        self.postMessage({ error: err instanceof Error ? err.message : 'Unable to compare this song.' }),
    )
}
