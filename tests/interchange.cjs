// SPDX-License-Identifier: MPL-2.0
const fs = require('node:fs'),
    path = require('node:path'),
    assert = require('node:assert/strict')
const {
    root,
    create,
    makeCartridge,
    expandSong,
    packSong,
    readCartridge,
    savedSongs,
    seal,
    offsets: o,
} = require('./fixture.cjs')
const dir = path.join(root, 'build/ref')
fs.mkdirSync(dir, { recursive: true })
const machine = create()
const original = machine.project(),
    defaults = machine.template()
const make = p => makeCartridge(p, defaults)
const read = bytes => readCartridge(bytes, 'lsdsng', 'test', defaults.slice()).project
const { data } = make(original)
fs.writeFileSync(path.join(dir, 'output.nib'), original)
fs.writeFileSync(path.join(dir, 'output.bin'), expandSong(data, 0))
fs.writeFileSync(path.join(dir, 'output.lsdsng'), data)
const reopened = read(data)
assert.equal(machine.open(reopened), 1)
const compare = (p, q) => {
    // Only the native user sample bank in factory preset
    // 0B cannot be represented in this cartridge. CRC covers both.
    const allowed = [4, 5, 6, 7, o.inst + 11 * 32 + 28, o.slice + 11 * 8 + 6]
    for (let i = 0; i < p.length; i++) if (!allowed.includes(i)) assert.equal(q[i], p[i], 'demo at ' + i)
}
compare(original, reopened)
assert.deepEqual(make(reopened).data, data)
assert.deepEqual(make(read(make(defaults).data)).data, make(defaults).data)
assert.throws(() => read(data.slice(0, 500)), /import failed/)
const wrong = expandSong(data, 0)
wrong[0x7fff] = 99
assert.throws(() => read(packSong(wrong, 'BROKEN')), /Unsupported/)
const short = new Uint8Array([0, 0, 0, 0, 0, 0, 0, 0, 0, 224, 255])
assert.throws(() => read(short), /ends before/)
const overflow = new Uint8Array(521)
for (let i = 9; i < 519; i += 3) overflow.set([192, 0, 255], i)
assert.throws(() => read(overflow), /too long/)
const mark = original.slice()
mark[18] = 2
mark[32 + 12] = 1
mark[o.phrase + 2] = 7
mark[o.phrase + 3] = 2
mark[o.table + 4] = 7
mark[o.table + 5] = 0
mark[o.phrase + 4] = 254
mark[o.mark + 31] = 129
const special = make(seal(mark))
const back = read(special.data)
assert.equal(machine.open(back), 1)
assert.equal(back[o.groove], 8)
assert.equal(back[o.phrase + 3], 0)
assert.equal(back[o.table + 5], 2)
assert.equal(back[32 + 12], 1)
assert.equal(back[o.phrase + 6], 9)
assert.equal(back[o.mark + 31], 1)
assert.match(special.notes.join(' '), /bookmarks/)
const large = expandSong(data, 0)
for (let i = 0; i < 4096; i++) large[0x6000 + i] = (i * 177 + 31) & 255
large[0x3080 + 4 * 16 + 2] = 58
large[0x3080 + 4 * 16 + 9] = 46
large[0x3eb2 + 13] = 0x4f
large[0x3eb2 + 14] = 0xfd
large[0x3eb2 + 3] = 2
const clone = read(packSong(large, 'FX'))
assert.equal(clone[o.synth + 8], 94)
assert.equal(clone[o.synth + 14], 12)
assert.equal(clone[o.synth + 2], 2)
const re = expandSong(make(clone).data, 0)
assert.equal(re[0x3eb2 + 13], 0x4f)
assert.equal(re[0x3eb2 + 14], 0xfd)
assert.deepEqual(re.slice(0x6000, 0x7000), large.slice(0x6000, 0x7000))
assert.equal(re[0x3080 + 4 * 16 + 2], 58)
assert.equal(re[0x3080 + 4 * 16 + 9], 46)
for (const value of [0, 192, 224, 255]) {
    const raw = new Uint8Array(32768).fill(value)
    assert.deepEqual(expandSong(packSong(raw, 'MARKERS'), 0), raw)
}
console.log(
    'Exchange files verified including wave RAM, kit references, groove aliases, markers and invalid files.',
)
if (process.argv.includes('--cartridge')) {
    const src = new Uint8Array(fs.readFileSync(path.join(dir, 'lsdj-slots.sav')))
    const slots = savedSongs(src)
    assert.equal(slots.length, 1)
    const entry = slots[0],
        ram = expandSong(src, entry.block, entry.slot)
    const different = []
    for (let i = 0; i < 32768; i++) if (ram[i] !== src[i]) different.push(i)
    assert(
        different.every(i => i === 0x3fc1),
        'Saved vs working bytes ' + different.map(i => i.toString(16)).slice(0, 10),
    )
    for (const slot of [entry, null]) {
        const { project } = readCartridge(src, 'sav', 'FROM LSDJ', defaults.slice(), slot)
        assert.equal(machine.open(project), 1, 'Invalid import')
        assert.deepEqual(project.slice(o.wave, o.synth), ram.slice(0x6000, 0x7000))
        assert.deepEqual(project.slice(o.song, o.mark), ram.slice(0x1290, 0x1690))
        for (let i = 0; i < 4080; i++) {
            const b = o.phrase + 4 * i
            assert.equal(project[b], ram[i])
            assert.equal(project[b + 1], ram[0x7000 + i])
            assert.equal(project[b + 2], ram[0x4000 + i])
            assert.equal(project[b + 3], ram[0x4ff0 + i])
        }
        assert(machine.e.nb_web_bounce(0, 0))
        machine.render(1024)
        assert(machine.l.some(n => Math.abs(n) > 0.01))
    }
    const cycle = src.slice()
    cycle[0x8200] = 224
    cycle[0x8201] = 1
    assert.throws(() => expandSong(cycle, 0, 0), /link is corrupt/)
    fs.writeFileSync(
        path.join(dir, 'import.json'),
        JSON.stringify({
            slots: slots.length,
            working_and_saved_mismatch_bytes: different,
            phrase_cells_verified: 4080,
            wave_bytes_verified: 4096,
            song_cells_verified: 1024,
        }),
    )
    console.log('Working SRAM and genuine compressed slot both opened, validated and played.')
}
