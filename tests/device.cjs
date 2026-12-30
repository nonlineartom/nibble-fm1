// SPDX-License-Identifier: MPL-2.0
const { create, offsets: o } = require('./fixture.cjs')
const assert = require('node:assert/strict')

const m = create()
const pump = (n = 512) => m.process(new Float32Array(n), new Float32Array(n), 44100, () => {})
const tap = id => {
    m.put({ type: 'b', id, on: 1 })
    m.put({ type: 'b', id, on: 0 })
    pump()
}
const key = id => {
    m.put({ type: 'k', id, v: 115 })
    pump(2000)
    m.put({ type: 'k', id, v: 0 })
    pump(2200)
}
const turn = (id, n) => {
    m.put({ type: 'dial', id, n })
    pump(200)
}

m.open(m.template())
tap(11)
tap(10)
pump(14000)
assert.equal(m.view()[8], 1)
for (let c = 0; c < 4; c++) {
    assert.equal(m.view()[2], c)
    key(7 + c * 2)
    const p = m.project(),
        v = m.view()
    assert.equal(p[o.song + c], c)
    assert.equal(v[5], c)
    assert.equal(v[1], [3, 4, 5, 5][c])
    const pos = o.phrase + c * 64 + v[1] * 4
    assert.equal(p[pos], [25, 27, 41, 55][c])
    assert.equal(p[pos + 1], c)
    turn(1, 1)
}
tap(10)
assert.equal(m.view()[8], 0)
assert.equal(m.view()[7], 0)
assert.deepEqual([...m.project().slice(o.song, o.song + 4)], [0, 1, 2, 3])
tap(7)
assert.equal(m.view()[15], 0)
const first = m.project()
turn(3, 3)
tap(7)
const second = m.project()
assert.notDeepEqual(first, second)
assert.deepEqual(create(m.bank()).project(), second)
const flash = m.bank()
const latest = Buffer.from(flash.area).indexOf(second)
assert(latest >= 32)
flash.area[latest - 32] = 0xff
assert.deepEqual(create(flash).project(), first)
const corrupt = m.bank()
corrupt.area[latest + 300] ^= 0x80
const recovered = create(corrupt)
assert.deepEqual(recovered.project(), first)
assert.match(recovered.string(recovered.e.nb_web_caption(5)), /RECOVERED/)
const bad = second.slice()
bad[12] = 1
assert.equal(m.open(bad), 0)
assert.deepEqual(m.project(), second)

console.log(
    'Four-channel overdub joined in time. Verified reboot, torn header, damaged payload and rejection of a broken project.',
)
