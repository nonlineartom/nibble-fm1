// SPDX-License-Identifier: MPL-2.0
// The FM-1 can play every frame or animated synth at a constant pitch.
// Keep the real gestures and the audio together for the board replay.
const { contacts, white } = require('./contacts.cjs')
const { root, makeCartridge, offsets } = require('./fixture.cjs')
const { writeFileSync, mkdtempSync, rmSync } = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
function calibrate() {
    const { execFileSync } = require('node:child_process')
    const dir = mkdtempSync(path.join(root, 'build', 'wave-probe-'))
    try {
        const target = path.join(dir, 'probe')
        execFileSync(
            'cc',
            [
                '-Ifm1',
                '-std=c99',
                '-O2',
                '-ffp-contract=off',
                '-Wall',
                '-Wextra',
                '-Werror',
                'tests/wave_probe.c',
                'fm1/engine.c',
                'fm1/tone.c',
                'fm1/project.c',
                '-lm',
                '-o',
                target,
            ],
            { cwd: root },
        )
        const offsets = execFileSync(target, { encoding: 'utf8' })
            .trim()
            .split('\n')
            .map(x => x.split(' ').map(Number))
        assert.equal(offsets.length, 64)
        return offsets
    } finally {
        rmSync(dir, { recursive: true, force: true })
    }
}
const calibration = calibrate()
function probe(model) {
    const { m, key, b, play, turn, now, save } = contacts('wave-keys/' + model)
    const tap = (k, name) => {
        b(k, name, 1)
        b(k, name, 0)
    }
    play(810)
    if (model === 'cgb') {
        tap(5, 'GLO')
        turn(0, 3)
        turn(5, 1)
        tap(4, 'EDIT')
    }
    assert.equal(m.project()[48], model === 'cgb' ? 2 : 1)
    const base = path.join(root, 'build/wave-keys')
    if (model === 'dmg') {
        for (let i = 0; i < 2; i++) {
            const t = m.template(i)
            writeFileSync(path.join(base, 'palette' + i + '.nib'), t)
            writeFileSync(path.join(base, 'palette' + i + '.bin'), makeCartridge(t, m.template()).ram)
        }
    }
    turn(1, 2)
    tap(2, 'ENV')
    const clean = m.project()
    const shots = [],
        high = []
    // Observe RAM changes at the player's normal 128-sample block boundary.
    const original = m.render.bind(m)
    let trace = null,
        samples = 0
    m.render = count => {
        original(count)
        samples += count
        if (trace) {
            const at = m.view()[76]
            if (at >= 0 && trace.at(-1)?.[1] !== at) trace.push([samples, at])
        }
    }
    function strike(i, mode, frame, pitch, group) {
        const down = now(),
            hold = group === shots ? 1280 : group === high ? 120 : 42
        if (group) trace = []
        const pcm = key(white[i], 110, hold)
        const t = m.snapshot(true)
        assert.deepEqual(Array.from(t.state.slice(73, 76)), [mode, frame, pitch])
        if (!mode) assert.equal(t.state[76], frame)
        else assert.equal(t.state[76] >> 4, i)
        for (let j = 0; j < 16; j++) assert.equal(!!(t.keys & (1 << white[j])), i === j)
        if (group) {
            assert.ok(pcm.some(x => Math.abs(x) > 0.01))
            const [silence, ...render] =
                calibration[(model === 'dmg' ? 0 : 32) + (group === high ? 16 : 0) + i]
            assert.equal(render.length, trace.length)
            for (let j = 0; j < trace.length; j++)
                assert.ok(Math.abs(trace[j][0] - trace[0][0] - render[j]) <= 128)
            group.push({ white: i, frame, down, trace, silence, render })
            trace = null
        }
        key(white[i], 0, group === shots ? 220 : group === high ? 100 : 45)
        assert.equal(m.view()[76], -1)
    }
    b(9, 'SEQ', 1)
    for (let i = 0; i < 16; i++) strike(i, 3, i * 16, 69, shots)
    b(9, 'SEQ', 0)
    for (let i = 0; i < 4; i++) tap(13, 'OCTUP')
    key(19, 106, 200)
    key(19, 0, 180)
    turn(4, -3)
    b(9, 'SEQ', 1)
    tap(13, 'OCTUP')
    for (let i = 0; i < 16; i++) strike(i, 0, i, 120, high)
    b(9, 'SEQ', 0)
    play(250)
    save({ shots, high })
    const patch = makeCartridge(m.project(), m.template()).ram
    assert.equal(patch[0x30a3], 15)
    assert.equal(patch[0x30a9], 0)
    for (let i = 0; i < 4; i++) tap(12, 'OCTDN')
    key(16, 106, 200)
    key(16, 0, 180)
    b(9, 'SEQ', 1)
    for (let bank = 0; bank < 16; bank++) {
        if (bank) tap(13, 'OCTUP')
        for (let i = 0; i < 16; i++) strike(i, 0, bank * 16 + i, 69)
    }
    assert.equal(makeCartridge(m.project(), m.template()).ram[0x30a3], 255)
    for (let mode = 1; mode <= 3; mode++) {
        turn(4, 1)
        for (let i = 0; i < 16; i++) strike(i, mode, i * 16, 69)
    }
    b(9, 'SEQ', 0)
    const end = m.project()
    const idx = offsets.inst + 2 * 32
    // The choice should only change the patch's start, the checksum and revision.
    assert.equal(end[idx + 21], 240)
    clean[idx + 21] = 240
    assert.deepEqual(end.slice(48), clean.slice(48))
}
for (const m of ['dmg', 'cgb']) probe(m)
console.log(
    'Each profile played 256 frames, all 16 banks in Once, Loop and Pingpong, and a second octave-range test at C9. Selection LEDs and patch export checked.',
)
