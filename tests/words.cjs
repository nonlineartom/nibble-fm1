// SPDX-License-Identifier: MPL-2.0
// Use an independent address calculation. A symmetrical encoder / decoder
// error can survive a round trip while scrambling words on a Game Boy.
const assert = require('node:assert/strict')
const {
    create,
    makeCartridge,
    newSave,
    savedSongs,
    readCartridge,
    packSong,
    expandSong,
    offsets,
    seal,
    textAt,
} = require('./fixture.cjs')
const unit = create()
const defaults = unit.template()
const original = unit.project()
const build = p => makeCartridge(p, defaults)
const read = (src, ext = 'lsdsng', entry = null) =>
    readCartridge(src, ext, 'WORD', defaults.slice(), entry).project
const bit = build(original).ram
assert.deepEqual(Array.from(bit.slice(0x1890, 0x1898)), [9, 4, 26, 6, 47, 4, 0, 0])
assert.deepEqual(Array.from(bit.slice(0x18b0, 0x18b6)), [23, 4, 38, 10, 0, 0])
assert.equal(textAt(bit, 0x1dd0, 3), 'BIT')
const p = defaults.slice()
const expected = new Uint8Array(14 * 32)
for (let i = 0; i < 14; ++i) {
    const base = offsets.word + i * 36
    p.set(Buffer.from('V' + i.toString().padStart(2, '0') + ' '), base)
    for (let row = 0; row < 16; ++row) {
        const at = 16 * i + row
        const sound = (at + 1) % 60
        const length = (at * 23) & 255
        p[base + 4 + row] = sound
        p[base + 20 + row] = length
        expected.set([sound, length], 2 * at)
    }
}
assert.equal(unit.open(seal(p)), 1)
const song = build(p)
const songBytes = expandSong(song.data, 0)
assert.deepEqual(songBytes.slice(0x1890, 0x1a50), expected)
assert.equal(textAt(songBytes, 0x1dd0 + 13 * 3, 3), 'V13')
const bank = newSave([song])
const section = x => x.slice(offsets.word, offsets.word + 14 * 36)
for (const opened of [read(song.data), read(bank, 'sav'), read(bank, 'sav', savedSongs(bank)[0])]) {
    assert.equal(unit.open(opened), 1)
    assert.deepEqual(section(opened), section(p))
}
assert.equal(new Set(Array.from(expected).filter((_, i) => !(i & 1))).size, 60)
songBytes.set([59, 0, 60, 255, 255, 1], 0x1890)
const safe = read(packSong(songBytes, 'BADCODE'))
assert.equal(unit.open(safe), 1)
assert.deepEqual(Array.from(section(safe).slice(4, 7)), [59, 0, 0])
assert.deepEqual(Array.from(section(safe).slice(20, 23)), [0, 255, 1])
const invalid = p.slice()
invalid[offsets.word + 4] = 60
assert.equal(unit.open(seal(invalid)), 0)
console.log(
    'All 224 word rows verified in working memory, saved SRAM and a song file. All 60 sound codes covered.',
)
