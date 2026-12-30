// SPDX-License-Identifier: MPL-2.0
// Check all 120 noise settings by playing the physical white-key map.
// Compare to genuine cartridge labels and NR43 writes when available.
const { contacts, white } = require('./contacts.cjs')
const { root } = require('./fixture.cjs')
const { readFileSync, existsSync, writeFileSync } = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
function probe(model) {
    const { m, key, b, play, turn, now, save } = contacts('noise-keys/' + model)
    play(810)
    if (model === 'cgb') {
        b(5, 'GLO', 1)
        b(5, 'GLO', 0)
        turn(0, 3)
        turn(5, 1)
        b(4, 'EDIT', 1)
        b(4, 'EDIT', 0)
    }
    assert.equal(m.project()[48], model === 'cgb' ? 2 : 1)
    turn(1, 3)
    b(2, 'ENV', 1)
    b(2, 'ENV', 0)
    const clean = m.project()
    b(9, 'SEQ', 1)
    const tones = new Array(120)
    const shots = []
    let count = 0
    function run(base, record = false) {
        assert.equal(m.view()[53], base)
        for (let i = 0; i < 16; i++) {
            const expected = base + (i >> 1) + 60 * (i & 1)
            const down = now()
            const pcm = key(white[i], 110, 26)
            const t = m.snapshot(true)
            const info = t.state[57 + i]
            const nr43 = info >>> 24
            const label = String.fromCharCode(info & 255, (info >>> 8) & 255, (info >>> 16) & 255).replace(
                /\0/g,
                '',
            )
            assert.equal(t.state[54], expected + 1)
            assert.equal(t.state[55], nr43)
            assert.equal((nr43 >> 3) & 1, i & 1)
            if (i & 1) assert.equal(nr43, tones[expected - 60].nr43 | 8)
            if (tones[expected]) assert.deepEqual(tones[expected], { nr43, label })
            tones[expected] = { nr43, label }
            for (let j = 0; j < 16; j++) {
                assert.equal(!!(t.keys & (1 << white[j])), i === j)
                assert.equal(!!(t.state[34] & (1 << white[j])), (i ^ 1) === j)
            }
            if (record) {
                play(170)
                assert.ok(pcm.some(x => Math.abs(x) > 0.01))
                shots.push({ white: i, code: expected + 1, nr43, label, down })
            }
            key(white[i], 0, record ? 124 : 48)
            count++
        }
    }
    run(48, true)
    b(9, 'SEQ', 0)
    play(280)
    save({ shots })
    b(9, 'SEQ', 1)
    for (const base of [0, 8, 16, 24, 32, 40, 52]) {
        turn(0, base - m.view()[53])
        run(base)
    }
    b(9, 'SEQ', 0)
    assert.equal(count, 128)
    assert.equal(tones.filter(Boolean).length, 120)
    assert.deepEqual(m.project(), clean)
    writeFileSync(path.join(root, 'build/noise-keys', model, 'notes.json'), JSON.stringify(tones))
    return tones
}
function docs(file) {
    const f = path.join(root, 'docs', file + '.json')
    return existsSync(f) ? JSON.parse(readFileSync(f)) : null
}
for (const model of ['dmg', 'cgb']) {
    const tones = probe(model)
    const labels = docs('labels-' + model)?.tests?.NOI?.labels
    const nr43 = docs('measurements-' + model)?.fm1_noise
    if (labels)
        assert.deepEqual(
            tones.map(t => t.label),
            labels,
        )
    if (nr43)
        assert.deepEqual(
            tones.map(t => t.nr43),
            nr43,
        )
    if (process.argv.includes('--require-tracker')) assert.ok(labels && nr43)
    if (labels && nr43) console.log(model, 'matched 120 running cartridge labels and NR43 values.')
}
console.log(
    '128 strikes across eight banks for each profile, 120 distinct settings. Checked both key lights for every pair and preserved the project.',
)
