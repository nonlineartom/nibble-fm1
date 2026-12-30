// SPDX-License-Identifier: MPL-2.0
// Exercise the WebAssembly controls and save equivalent simulated
// contacts for the independent runs on each board configuration.
const { create, root } = require('./fixture.cjs')
const fs = require('node:fs')
const path = require('node:path')

const white = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26]
function contacts(name) {
    const m = create()
    const keys = ['98:pot:1023'],
        audio = []
    const dest = path.join(root, 'build', name)
    fs.mkdirSync(dest, { recursive: true })
    let time = 0
    function play(ms) {
        const n = Math.round(44.1 * (time + ms)) - Math.round(44.1 * time),
            x = new Float32Array(n)
        m.process(x, new Float32Array(n), 44100, () => {})
        time += ms
        audio.push(Buffer.from(x.buffer))
        return x
    }
    function input(name, message, ms = 175) {
        keys.push(time + ':' + name)
        m.put(message)
        return play(ms)
    }
    const b = (id, name, on) => input(name + (on ? '' : '^'), { type: 'b', id, on })
    const key = (id, v, wait) => input('n' + id + (v ? '@' + v : '^'), { type: 'k', id, v }, wait)
    const turn = (id, n) =>
        input('e' + id + ':' + n, { type: 'dial', id: id === 6 ? 2 : id >= 2 ? id + 1 : id, n })
    function save(data) {
        fs.writeFileSync(
            path.join(dest, 'controls.json'),
            JSON.stringify({ keys: keys.join(','), ms: time, ...data }),
        )
        fs.writeFileSync(path.join(dest, 'output.f32'), Buffer.concat(audio))
    }
    return { m, key, b, play, turn, now: () => time, save }
}
module.exports = { contacts, white }
