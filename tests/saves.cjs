// SPDX-License-Identifier: MPL-2.0
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {
    root,
    create,
    makeCartridge,
    newSave,
    savedSongs,
    expandSong,
    readCartridge,
    seal,
    textAt,
} = require('./fixture.cjs')
const dir = path.join(root, 'build/ref')
fs.mkdirSync(dir, { recursive: true })
const machine = create()
const original = machine.project(),
    defaults = machine.template()
const song = makeCartridge(original, defaults)
const fresh = newSave([song])
assert.equal(fresh.length, 131072)
assert.equal(fresh[0x8140], 0)
assert.equal(textAt(fresh, 0x813e, 2), 'jk')
assert.equal(savedSongs(fresh).length, 1)
assert.deepEqual(fresh.subarray(0, 32768), song.ram)
assert.deepEqual(fresh.subarray(0x8200, 0x8200 + song.data.length - 9), song.data.slice(9))
assert.throws(() => newSave([]), /Choose/)
assert.throws(() => newSave(Array(33).fill(song)), /Choose/)
assert.throws(() => newSave([{ ram: new Uint8Array(32768) }]), /Invalid/)
const songs = [song]
// All slots carry distinct tempos and data. Use nonconsecutive marker
// bytes and a full noise-scale entry to exercise the linked blocks.
for (let slot = 1; slot <= 4; slot++) {
    const p = original.slice()
    p.set(Buffer.from('SLOT ' + 'ABCD'[slot - 1] + '  '), 8)
    p[16] = 100 + slot * 10
    p[5216] = slot * 5
    p[5216 + 64 * 3] = 90 + slot
    p[5216 + 3] = slot === 2 ? 224 : 192
    assert.equal(machine.open(seal(p)), 1)
    songs.push(makeCartridge(p, defaults))
}
const bank = newSave(songs)
const entries = savedSongs(bank)
assert.equal(entries.length, 5)
let next = 0
for (const [i, e] of entries.entries()) {
    assert.equal(e.slot, i)
    assert.equal(e.name, songs[i].title)
    assert.equal(e.version, 1)
    assert.equal(e.block, next)
    const raw = expandSong(bank, e.block, e.slot)
    fs.writeFileSync(path.join(dir, 'slots-' + i + '.bin'), raw)
    assert.deepEqual(raw, songs[i].ram)
    assert.equal(machine.open(readCartridge(bank, 'sav', 'TEST', defaults.slice(), e).project), 1)
    next += (songs[i].data.length - 9) / 512
}
assert(bank.slice(0x8141 + next, 0x8200).every(b => b === 255))
const collision = bank.slice()
collision[0x8141 + entries[1].block + 1] = 0
assert.throws(() => expandSong(collision, entries[1].block, 1), /corrupt/)
const dense = { ram: new Uint8Array(32768).fill(192), title: 'DENSE' }
dense.ram[0x7fff] = 22
assert.throws(() => newSave([dense, dense]), /191 blocks/)
assert.deepEqual(newSave([song]), fresh)
fs.writeFileSync(path.join(dir, 'output.sav'), fresh)
fs.writeFileSync(path.join(dir, 'slots.sav'), bank)
console.log(
    'New save and five-song SRAM',
    next,
    'blocks. Links, recovery from validation failure, size and overflow verified.',
)
