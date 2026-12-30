// SPDX-License-Identifier: MPL-2.0
// LSDj SRAM interchange. These are data records, not a cartridge emulator.
// Layout reference: LSDj manual appendix C. The two format-defined RLE dictionary
// tokens are from libLSDJ defaults.h (Stijn Frishert, MIT, see notices).
const offsets = {
    song: 64,
    mark: 1088,
    chain: 1120,
    phrase: 5216,
    inst: 21536,
    slice: 23584,
    table: 24096,
    groove: 27168,
    wave: 27680,
    synth: 31776,
    word: 32032,
}
const stamps = [
    [0x8e, 0xcd, 0xcc, 0xbb, 0xaa, 0xa9, 0x99, 0x88, 0x87, 0x76, 0x66, 0x55, 0x54, 0x43, 0x32, 0x31],
    [0xa8, 0, 0, 0xff, 0, 0, 3, 0, 0, 0xd0, 0, 0, 0, 0xf3, 0, 0],
]
function cartridgeError(detail) {
    throw Error(`LSDj import failed. ${detail} Your current project has not changed.`)
}
function expandSong(source, start, slot = -1) {
    const ram = new Uint8Array(32768)
    const standalone = slot < 0,
        visited = new Set(),
        defaultWaves = []
    let written = 0,
        block = start
    const put = value => {
        if (written >= ram.length) cartridgeError('The uncompressed song is too long.')
        ram[written++] = value
    }
    for (let depth = 0; depth < 191; depth++) {
        if (
            block < 0 ||
            block >= 191 ||
            visited.has(block) ||
            (!standalone && source[0x8141 + block] !== slot)
        )
            cartridgeError('A block link is corrupt.')
        visited.add(block)
        let pos = (standalone ? 9 : 0x8200) + block * 512
        const end = Math.min(pos + 512, source.length)
        const read = () => {
            if (pos >= end) cartridgeError('A block ended unexpectedly.')
            return source[pos++]
        }
        let next = -1
        while (pos < end) {
            const code = read()
            if (code !== 192 && code !== 224) {
                put(code)
                continue
            }
            const sub = read()
            if (sub === code) {
                put(code)
                continue
            }
            if (code === 192) {
                const n = read()
                for (let i = 0; i < n; i++) put(sub)
                continue
            }
            if (sub === 240 || sub === 241) {
                const n = read()
                if (sub === 240) defaultWaves.push([written, n * 16])
                for (let i = 0; i < n; i++) for (const val of stamps[sub - 240]) put(val)
                continue
            }
            next = sub
            break
        }
        if (next === 255) {
            if (written !== 32768) cartridgeError('The song ends before all four SRAM banks are present.')
            // In format 22 the F0 dictionary pattern reverses polarity and changes
            // two ramp bytes. Only transform this marker, never drawn samples.
            if (ram[0x7fff] === 22)
                for (const [from, n] of defaultWaves) {
                    for (let j = from; j < from + n; j++) ram[j] ^= 255
                    for (let j = from; j < from + n; j += 16) {
                        ram[j + 4] = 0x45
                        ram[j + 5] = 0x55
                    }
                }
            return ram
        }
        if (next < 1 || next > 191) cartridgeError('Invalid block ending.')
        block = standalone ? block + 1 : next - 1
    }
    cartridgeError('Too many blocks.')
}
function savedSongs(source) {
    const entries = []
    if (source.length < 131072 || source[0x813e] !== 106 || source[0x813f] !== 107) return entries
    const blocks = source.subarray(0x8141, 0x8200)
    for (let i = 0; i < 32; i++) {
        const block = blocks.indexOf(i)
        if (block < 0) continue
        const name = cleanText(textAt(source, 0x8000 + i * 8, 8), 8)
        entries.push({ slot: i, block, name: name || `SONG ${hex(i)}`, version: source[0x8100 + i] })
    }
    return entries
}
function cleanText(s, count) {
    return s
        .replace(/[^\x20-\x7e]/g, ' ')
        .trim()
        .slice(0, count)
}
function readCartridge(source, ext, name, p, entry = null) {
    const o = offsets,
        notes = []
    let ram, title
    if (ext === 'lsdsng') {
        ram = expandSong(source, 0)
        title = textAt(source, 0, 8)
    } else if (entry) {
        ram = expandSong(source, entry.block, entry.slot)
        title = entry.name
    } else {
        if (![32768, 131072].includes(source.length))
            cartridgeError('Choose a 32 KiB working song, 128 KiB .sav or .lsdsng file.')
        ram = source.subarray(0, 32768)
        const active = source[0x8140]
        title = active < 32 ? textAt(source, 0x8000 + 8 * active, 8) : ''
        notes.push('Importing working memory.')
    }
    for (const i of [0x1e78, 0x3e80, 0x7ff0])
        if (ram[i] !== 114 || ram[i + 1] !== 98) cartridgeError('Missing song signature.')
    const version = ram[0x7fff]
    if (version < 16 || version > 22)
        cartridgeError(`Unsupported song format ${version}. Resave in LSDj 9.4.2 first.`)
    if (version !== 22) notes.push(`Earlier format ${version} is experimental.`)
    if (p.length !== 32536 || textAt(p, 0, 4) !== 'NIB1')
        cartridgeError('The Nibble project version is incompatible.')
    title = cleanText(title, 8) || cleanText(name.replace(/\.[^.]+$/, '').toUpperCase(), 8) || 'IMPORTED'
    writeAscii(p, 8, title.padEnd(8, ' '))
    p[16] = ram[0x3fb4]
    p[17] = ram[0x3fb5]
    p[18] = 0
    p[31] = +!ram[0x3fc0]
    p[48] = 1
    for (let ch = 0; ch < 4; ch++) {
        const last = ram[0x3fc6 + ch]
        p[27 + ch] = last < 64 || (ch === 2 && last === 64) ? last : ch
    }
    for (let i = 0; i < 1024; i++) {
        const c = ram[0x1290 + i]
        if (c !== 255 && c >= 128) cartridgeError('A chain number is outside 00–7F.')
        p[o.song + i] = c
    }
    for (const r of ram.subarray(0xff0, 0x1000)) if (r !== 255) p[o.mark + (r >> 3)] |= 1 << (r & 7)
    for (let i = 0; i < 2048; i++) {
        p[o.chain + 2 * i] = ram[0x2080 + i]
        p[o.chain + 2 * i + 1] = ram[0x2880 + i]
    }
    let ignored = 0
    const command = x => {
        if (x >= 20) {
            ignored++
            return 0
        }
        return x
    }
    for (let i = 0; i < 4080; i++) {
        const pos = o.phrase + 4 * i,
            ins = ram[0x7000 + i]
        if (ins !== 255 && ins > 64) cartridgeError('An instrument reference is invalid.')
        p[pos] = ram[i]
        p[pos + 1] = ins
        p[pos + 2] = command(ram[0x4000 + i])
        p[pos + 3] = ram[0x4ff0 + i]
    }
    // Start from a plain unused pulse record for every unallocated slot.
    // This prevents Nibble's own kit, speech or table presets leaking into
    // imported songs when a phrase references an uninitialised instrument.
    const blank = p.slice(o.inst + 63 * 32, o.inst + 64 * 32)
    for (let i = 0; i < 64; i++) p.set(blank, o.inst + 32 * i)
    p.fill(0, o.slice, o.table)
    let kits = 0,
        voices = 0
    for (let i = 0; i < 64; i++) {
        const base = 0x3080 + 16 * i,
            src = ram.subarray(base, base + 16),
            type = src[0]
        if (!ram[0x2040 + i] && !src.some(x => x !== 0)) continue
        if (type > 3) cartridgeError(`Instrument ${hex(i)} has an unknown type.`)
        const v = o.inst + i * 32,
            s = o.slice + i * 8
        const label = cleanText(textAt(ram, 0x1e7a + 5 * i, 5), 5)
        writeAscii(p, v, (label || ['PULSE', 'WAVE', 'KIT', 'NOISE'][type]).padEnd(5, ' '))
        const f = src[5]
        p[v + 5] = type
        p[v + 10] = src[7] & 3
        p[v + 13] = f & 128 ? 2 : type !== 2 && f & 64 ? 3 : f & 16 ? 1 : 0
        p[v + 14] = Math.min(f & 7, 5)
        p[v + 15] = type === 2 ? 0 : src[8] & 15
        p[v + 16] = +(type !== 2 && !(f & 32))
        p[v + 19] = src[6] & 32 ? src[6] & 31 : 255
        p[v + 20] = +!!(f & 8)
        if (type === 0 || type === 3) {
            p[v + 6] = src[1]
            p[v + 7] = src[9]
            p[v + 8] = src[10]
            p[v + 9] = src[3] & 64 ? 64 - (src[3] & 63) : 0
            p[v + 11] = src[7] >> 6
            p[v + 12] = type === 0 ? src[4] & 127 : 127
            p[v + 17] = type === 0 ? src[11] : 0
            p[v + 18] = type === 0 ? src[2] : 0
            if (type === 3) p[v + 27] = src[2] & 1
        } else {
            p[v + 26] = [0, 3, 2, 1][(src[1] >> 5) & 3]
            if (type === 1) {
                p[v + 17] = src[12]
                p[v + 21] = src[3]
                p[v + 22] = src[9] & 3
                p[v + 23] = Math.max(1, (src[11] + 4) & 255)
                p[v + 24] = 15 - (src[10] & 15)
                p[v + 25] = src[2] & 15
            } else {
                kits++
                p[v + 17] = src[8]
                p[v + 28] = (src[2] & 63) % 3
                p[v + 29] = (src[9] & 63) % 3
                p[v + 30] = src[10] & 3
                p[v + 31] = (src[2] >> 6) & 1
                for (const [j, number] of [src[2] & 63, src[9] & 63].entries()) {
                    if (number >= 3) p[s + 6 + j] = number + 1
                }
                p[s] = src[12]
                p[s + 1] = src[13]
                p[s + 2] = src[3]
                p[s + 3] = src[11]
                p[s + 4] = f & 64 ? (src[2] & 128 ? 2 : 1) : 0
                p[s + 5] = f & 32 ? (src[9] & 128 ? 2 : 1) : 0
            }
        }
    }
    for (let i = 0; i < 512; i++) {
        const a = o.table + i * 6
        p[a] = ram[0x1690 + i]
        p[a + 1] = ram[0x3480 + i]
        p[a + 2] = command(ram[0x3680 + i])
        p[a + 3] = ram[0x3880 + i]
        p[a + 4] = command(ram[0x3a80 + i])
        p[a + 5] = ram[0x3c80 + i]
        const g = ram[0x1090 + i]
        p[o.groove + i] = !(i % 16) && !g ? 6 : g
    }
    p.set(ram.subarray(0x6000, 0x7000), o.wave)
    for (let i = 0; i < 16; i++) {
        const a = o.synth + i * 16,
            s = ram.subarray(0x3eb2 + 16 * i, 0x3ec2 + 16 * i)
        p[32 + i] = (ram[0x3fc4 + (i >> 3)] >> (i & 7)) & 1
        p[a] = [1, 0, 2, 3][s[0] & 3]
        p[a + 1] = s[1] & 3
        p[a + 2] = version === 22 ? Math.min(2, s[3]) : [0, 2, 1, 0][s[3] & 3]
        p[a + 3] = s[4] & 3
        // Version 22 stores two byte-wide LIMITs offset by 0F. Older
        // formats store a pair of inverted four-bit values in byte 13.
        const low = version === 22 ? (s[13] + 15) & 255 : 15 - (s[13] >> 4)
        const high = version === 22 ? (s[14] + 15) & 255 : 15 - (s[13] & 15)
        p.set([s[5], s[6], s[2] >> 4, s[8], low, s[7], s[9], s[10], s[2] & 15, s[12], high, s[11]], a + 4)
    }
    for (let i = 0; i < 14; i++) {
        const dest = o.word + 36 * i,
            src = 0x1890 + 32 * i
        writeAscii(p, dest, cleanText(textAt(ram, 0x1dd0 + 3 * i, 3), 3).padEnd(4, ' '))
        for (let k = 0; k < 16; k++) {
            // Word rows on the cartridge are (allophone, duration)
            // pairs. Nibble keeps separate columns in its native file.
            const phone = ram[src + 2 * k]
            p[dest + 4 + k] = phone <= 59 ? phone : 0
            p[dest + 20 + k] = ram[src + 2 * k + 1]
            if (phone) voices++
        }
    }
    if (kits) notes.push(`${kits} kit patch${kits > 1 ? 'es' : ''} use local percussion unless mapped to a user kit.`)
    if (voices) notes.push('Speech uses a different voice.')
    if (ignored) notes.push(`${ignored} unsupported command cells were left blank.`)
    notes.push('Wave samples are preserved. Regenerating a synth bank can change its sound.')
    return { project: seal(p), notes }
}
