// SPDX-License-Identifier: MPL-2.0
// Record a real panel path into instrument 40. The native test replays
// these sensor contacts. No project file or audio is sent to the board.
const assert = require('node:assert/strict')
const { contacts } = require('./contacts.cjs')
const { offsets } = require('./fixture.cjs')
const { m, b, key, play, turn, now, save } = contacts('word-keys')
const tap = (id, name) => {
    b(id, name, 1)
    b(id, name, 0)
}
const shots = []
function sound(label, k, ms) {
    const start = now()
    const data = key(k, 110, ms)
    const tail = key(k, 0, 295)
    const active = data.filter(v => Math.abs(v) > 0.002)
    assert.ok(active.length > 1100, label)
    assert.ok(
        tail.slice(-2900).every(v => Math.abs(v) < 0.0002),
        label,
    )
    shots.push({ label, start, ms, k })
}
play(820)
turn(1, 2)
turn(6, 62)
tap(2, 'ENV')
tap(0, 'FX')
assert.equal(m.view()[0], 12)
sound('BIT', 2, 445)
turn(6, 1)
sound('GO', 6, 445)
turn(6, 1)
const slot = offsets.word + 2 * 36
turn(2, 26)
assert.equal(m.project()[slot + 4], 26)
assert.equal(m.project()[slot + 20], 6)
turn(3, -6)
assert.equal(m.project()[slot + 20], 0)
sound('IH hold', 4, 730)
turn(2, 33)
turn(3, 8)
const p = m.project()
assert.equal(p[slot + 4], 59)
assert.equal(p[slot + 20], 8)
sound('ZZ', 4, 360)
tap(7, 'SAVE')
play(1320)
save({ shots, slot, word: Array.from(p.slice(slot, slot + 36)) })
console.log('Word keys: BIT, GO, sustained IH and final ZZ. Edited word 02 and saved from the panel.')
