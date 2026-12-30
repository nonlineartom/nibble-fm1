// SPDX-License-Identifier: MPL-2.0
// Open PU1SWEEP using the same controls as on an FM-1. Render reference
// USB channels and export the exact patch, including its nonzero sweep.
const {
    create,
    newSave,
    makeCartridge,
    expandSong,
    readCartridge,
    savedSongs,
    seal,
    root,
} = require('./fixture.cjs')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const out = path.join(root, 'build/pulsesweep')
fs.mkdirSync(out, { recursive: true })
const m = create()
const events = [
    [800, 'SEL', 1, true],
    [980, 'SAVE', 7, true],
    [1160, 'SAVE^', 7, false],
    [1340, 'SEL^', 1, false],
    [1520, 'e3:5', 4, 5],
    [1900, 'SAVE', 7, true],
    [2080, 'SAVE^', 7, false],
]
let time = 0
function advance(t) {
    const n = Math.round((t - time) * 44.1)
    m.process(new Float32Array(n), new Float32Array(n), 44100, () => {})
    time = t
}
for (const [when, , id, token] of events) {
    advance(when)
    m.put(typeof token === 'boolean' ? { type: 'b', id, on: token ? 1 : 0 } : { type: 'dial', id, n: token })
}
advance(2500)
const data = m.project()
assert.deepEqual(data, m.template(3))
const song = makeCartridge(data, m.template())
assert.equal(song.title, 'PU1SWEEP')
const file = newSave([song])
assert.deepEqual(savedSongs(file), [{ slot: 0, block: 0, name: 'PU1SWEEP', version: 1 }])
assert.deepEqual(expandSong(file, 0, 0), song.ram)
assert.equal(file[0x3084], 0x43)
for (const [i, arg] of [
    [0, 0x15],
    [4, 8],
    [8, 8],
    [12, 0x27],
]) {
    assert.equal(file[0x4000 + i], 15)
    assert.equal(file[0x4ff0 + i], arg)
    assert.equal(file[i], i ? 0 : 25)
}
const back = readCartridge(file, 'sav', 'PU1SWEEP', m.template())
assert(m.open(back.project))
assert.deepEqual(back.project.slice(5216, 5280), data.slice(5216, 5280))
assert.deepEqual(readCartridge(song.data, 'lsdsng', 'Pulse-Sweep.lsdsng', m.template()).project, back.project)
fs.writeFileSync(path.join(out, 'Pulse-Sweep.nib'), data)
fs.writeFileSync(path.join(out, 'Pulse-Sweep.sav'), file)
fs.writeFileSync(path.join(out, 'Pulse-Sweep.lsdsng'), song.data)
fs.writeFileSync(
    path.join(out, 'panel.json'),
    JSON.stringify({ keys: events.map(([t, s]) => t + ':' + s).join(',') }),
)
console.log('PU1SWEEP from the Files menu. All four S changes and the instrument round-trip.')

for (const [tag, value] of [
    ['dmg', 1],
    ['cgb', 2],
]) {
    const machine = create()
    const d = data.slice()
    d[48] = value
    const { seal } = require('./fixture.cjs')
    assert(machine.open(seal(d)))
    assert(machine.e.nb_web_bounce(0, 0))
    const rendered = []
    for (let i = 0; i < 88200; i += 1024) {
        const n = Math.min(88200 - i, 1024)
        const ptr = machine.e.nb_web_six(n, 0, machine.view()[43])
        rendered.push(Buffer.from(machine.bytes(ptr, 12 * n)))
    }
    fs.writeFileSync(path.join(out, tag + '.pcm'), Buffer.concat(rendered))
}
