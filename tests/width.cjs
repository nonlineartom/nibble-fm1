// SPDX-License-Identifier: MPL-2.0
// Play both pulse voices using page controls and physical key numbers.
// The board test replays the same events through its simulated sensors.
const { offsets } = require('./fixture.cjs')
const assert = require('node:assert/strict')
const { contacts, white } = require('./contacts.cjs')
const { m, b, key, play, turn, now, save } = contacts('width')
const shots = []
play(810)
b(2, 'ENV', 1)
b(2, 'ENV', 0)
turn(0, 1)
turn(2, -2)
turn(0, -1)
const original = m.project()
const widthOffset = offsets.inst + 11
assert.equal(original[widthOffset], 1)
for (let ch = 0; ch < 2; ch++) {
    if (ch) {
        turn(1, 1)
        turn(6, -1)
    }
    assert.equal(m.view()[0], 3)
    assert.equal(m.view()[2], ch)
    assert.equal(m.view()[6], 0)
    b(9, 'SEQ', 1)
    for (let i = 0; i < 16; i++) {
        const w = i & 3,
            down = now()
        const x = key(white[i], 110, 185)
        const t = m.snapshot(true)
        assert.equal(t.state[52], w)
        assert.equal(t.state[0], 3)
        assert.equal(t.state[6], 0)
        assert.equal(t.state[7], 0)
        assert.equal(m.project()[widthOffset], w)
        for (let j = 0; j < 16; j++) assert.equal(!!(t.keys & (1 << white[j])), (j & 3) === w)
        const segment = x.slice(1300, 7300)
        const duty = segment.filter(v => v < 0).length / segment.length
        const pitch = 65.4063913 * (1 << (i >> 2))
        assert.ok(Math.abs(duty - [0.125, 0.25, 0.5, 0.75][w]) < 0.055, [ch, i, duty])
        shots.push({ ch, i, down, pitch, w })
        key(white[i], 0, 115)
    }
    b(9, 'SEQ', 0)
    assert.equal(m.view()[0], 3)
}
const after = m.project()
assert.deepEqual(
    [...original.keys()].filter(i => i >= 8 && original[i] !== after[i]),
    [widthOffset],
)
assert.equal(after[widthOffset], 3)
play(280)
save({ shots })
console.log(
    'Two pulse voices, 32 widths played, all 512 white light states verified. Only the patch duty changed.',
)
