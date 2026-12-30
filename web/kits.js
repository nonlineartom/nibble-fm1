// SPDX-License-Identifier: MPL-2.0
// The cartridge file holds one complete 16 KiB bank. The editor stores
// logical samples in DAC order, with the first sound starting at nibble 0.
const bankBytes = 0x4000,
    kitData = 98,
    kitName = kitData + bankBytes - 0x60,
    kitSize = kitName + 6
function kitLabel(data, offset, n, fallback) {
    const s = textAt(data, offset, n).replace(/[^\x20-\x7e]/g, ' ').trim()
    return (s || fallback).slice(0, n).padEnd(n, ' ')
}
function emptyKit(name = 'USER') {
    const data = new Uint8Array(kitSize)
    writeAscii(data, 0, 'NBK2')
    data.fill(0x88, kitData, kitName)
    writeAscii(data, kitName, name.slice(0, 6).padEnd(6, ' '))
    return data
}
function upgradeKit(bytes) {
    if (bytes.length !== 12098 || textAt(bytes, 0, 4) !== 'NBK1') return bytes
    const checked = seal(bytes.slice())
    if (!bytes.every((v, i) => v === checked[i])) throw Error('The older bank failed its checksum.')
    const kit = emptyKit()
    kit.set(bytes.subarray(8), 8)
    for (let j = 0; j < 15; j++) {
        if (kitEnd(kit, j) > 24000) throw Error('One of the sounds exceeds the older bank size.')
    }
    return seal(kit)
}
function kitEnd(data, i) {
    return i < 0 ? 0 : data[68 + i * 2] + 256 * data[69 + i * 2]
}
function getNibble(bytes, pos) {
    return (bytes[pos >> 1] >> (pos & 1 ? 0 : 4)) & 15
}
function setNibble(bytes, pos, n) {
    const index = pos >> 1
    bytes[index] = pos & 1 ? (bytes[index] & 240) | n : (n << 4) | (bytes[index] & 15)
}
function importKit(bytes) {
    if (bytes.length !== bankBytes || bytes[0] !== 0x60 || bytes[1] !== 0x40)
        throw Error('Choose a standalone 16 KiB LSDj .kit file beginning at $4060.')
    const pointers = new DataView(bytes.buffer, bytes.byteOffset, bytes.length)
    const name = kitLabel(bytes, 0x52, 6, 'USER')
    const result = emptyKit(name)
    const version = bytes[0x5f]
    let start = 0x4060,
        end = 0,
        finished = false,
        count = 0
    for (let i = 0; i < 15; i++) {
        const address = pointers.getUint16(i * 2 + 2, true)
        let label = '----'
        if (address === 0 || address === 0xffff) finished = true
        else {
            if (finished || address < start || address > 0x8000 || (address & 15))
                throw Error('The sample pointers are out of order, unaligned or beyond the 16 KiB bank.')
            if (address > start) {
                label = kitLabel(bytes, 0x22 + 3 * i, 3, 'H' + hex(i + 1)) + ' '
                count++
            }
            // v1 stores each 32-sample frame rotated right one place to
            // compensate for the Game Boy wave channel's skipped sample.
            // Preserve v1 DAC polarity. Older editor files used unsigned PCM.
            for (let block = start; block < address; block += 16) {
                const first = (block - 0x4000) * 2
                for (let j = 0; j < 32; j++) {
                    const code = version === 1
                        ? getNibble(bytes, first + ((j + 1) & 31))
                        : 15 - getNibble(bytes, first + j)
                    setNibble(result, kitData * 2 + end++, code)
                }
            }
            start = address
        }
        writeAscii(result, 8 + i * 4, label)
        result[68 + 2 * i] = end & 255
        result[69 + 2 * i] = end >> 8
    }
    if (!count) throw Error('The selected kit contains no sounds.')
    const notes = [`${name.trim()} · ${count} ${count === 1 ? 'sound' : 'sounds'} · ${end / 32} frames.`]
    if (version !== 1) notes.push('Assuming a legacy bank with unrotated, positive-polarity samples.')
    if ((bytes[0x5c] | bytes[0x5d]) && (bytes[0x5c] & bytes[0x5d]) !== 255)
        notes.push('Set loops on the instrument page. Forced loop flags are ignored.')
    return { kit: seal(result), notes }
}
function exportKit(kit) {
    if (kit?.length !== kitSize || textAt(kit, 0, 4) !== 'NBK2')
        throw Error('Load a user bank before exporting a kit.')
    const data = new Uint8Array(bankBytes).fill(255)
    const view = new DataView(data.buffer)
    view.setUint16(0, 0x4060, true)
    data[0x5c] = data[0x5d] = 0
    data[0x5f] = 1
    writeAscii(data, 0x52, kitLabel(kit, kitName, 6, 'USER'))
    let last = 14
    while (last >= 0 && kitEnd(kit, last) === kitEnd(kit, last - 1)) last--
    if (last < 0) throw Error('There are no samples to export.')
    let cursor = 0x60
    for (let i = 0; i < 15; i++) {
        const start = kitEnd(kit, i - 1),
            end = kitEnd(kit, i)
        if (end < start || end > 32576) throw Error('Invalid sample boundaries.')
        const title = kitLabel(kit, 8 + 4 * i, 4, 'H' + hex(i + 1)).slice(0, 3)
        writeAscii(data, 0x22 + i * 3, i <= last ? title : '\0--')
        if (i > last) {
            view.setUint16(2 * i + 2, 0, true)
            continue
        }
        for (let block = start; block < end; block += 32) {
            if (cursor + 16 > bankBytes)
                throw Error('Padding each sound to 32 samples exceeds the cartridge bank. Shorten one sound and retry, or export .nbk.')
            for (let j = 0; j < 32; j++) {
                const code = block + j < end ? getNibble(kit, kitData * 2 + block + j) : 8
                setNibble(data, cursor * 2 + ((j + 1) & 31), code)
            }
            cursor += 16
        }
        view.setUint16(2 * i + 2, 0x4000 + cursor, true)
    }
    return data
}
// A user bank occupies one local slot. Keep the original six-bit kit ID
// alongside it so the .lsdsng export still refers to the original bank.
function kitLinks(project) {
    const linked = new Map()
    for (let i = 0; i < 64; i++) {
        const inst = offsets.inst + 32 * i
        if (project[inst + 5] !== 2) continue
        for (let h = 0; h < 2; h++) {
            const address = inst + 28 + h,
                original = offsets.slice + 8 * i + 6 + h,
                id = project[original] ? project[original] - 1 : project[address]
            if (!linked.has(id)) linked.set(id, [])
            linked.get(id).push([address, original])
        }
    }
    return linked
}
function linkUserKit(project, id) {
    const updated = project.slice()
    if (id == null) return updated
    const targets = kitLinks(project).get(id)
    if (!targets?.length || id < 0 || id >= 64) throw Error('Choose a bank used by this project.')
    for (const [address, original] of targets) {
        updated[address] = 3
        updated[original] = id + 1
    }
    return seal(updated)
}

