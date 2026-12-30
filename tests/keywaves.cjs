// SPDX-License-Identifier: MPL-2.0
// The same performance goes to the WASM panel, host build and firmware
// emulator. No project template is patched to make either recording.
const {
    create,
    newSave,
    makeCartridge,
    savedSongs,
    readCartridge,
    expandSong,
    root,
} = require('./fixture.cjs')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const out = path.join(root, 'build/keywaves')
fs.mkdirSync(out, { recursive: true })
const white = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26]
const knobs = ['SELECT', 'ALGO', 'K1', 'K2', 'K3', 'K4']
const buttons = [
    'FX',
    'SEL',
    'ENV',
    'LFO',
    'EDIT',
    'GLO',
    'HOME',
    'SAVE',
    'ARP',
    'SEQ',
    'PLAY',
    'REC',
    'OCT-',
    'OCT+',
]
const m = create()
function pump(ms) {
    const n = Math.round(44.1 * ms)
    m.process(new Float32Array(n), new Float32Array(n), 44100, () => {})
}
let time = 810
pump(time)
const keys = ['80:pot:1023']
const host = ['wait 810']
function add(input, native, text, delay = 164) {
    m.put(input)
    keys.push(time + ':' + native)
    host.push(text)
    time += delay
    pump(delay)
}
function turn(id, n) {
    // The panel lists PRESETS before K1. The emulator bus uses raw encoder indices.
    if (n)
        add(
            { type: 'dial', id: id >= 2 ? id + 1 : id, n },
            'e' + id + ':' + n,
            'turn ' + knobs[id] + ' ' + n,
            Math.max(164, 18 * Math.abs(n)),
        )
}
function hold(name) {
    add({ type: 'b', id: buttons.indexOf(name), on: 1 }, name, 'press ' + name)
}
function up(name) {
    add({ type: 'b', id: buttons.indexOf(name), on: 0 }, name + '^', 'release ' + name)
}
function tap(name) {
    hold(name)
    up(name)
}
function key(id, v = 95) {
    add({ type: 'k', id, v }, 'n' + id + '@' + v, 'key ' + id + ' down ' + v + '\nwait 88', 88)
    add({ type: 'k', id, v: 0 }, 'n' + id + '^', 'key ' + id + ' up\nwait 72', 72)
}
function files() {
    hold('SEL')
    tap('SAVE')
    up('SEL')
}
files()
turn(3, 1)
tap('SAVE')
turn(1, 2)
tap('FX')
tap('FX')
host.push('expect channel 2', 'expect page 7', 'expect wave 0')
hold('SEQ')
const triangle = Array.from({ length: 32 }, (_, i) => Math.min(i, 31 - i))
triangle.forEach((v, i) => key(white[v], 37 + ((i * 17) % 89)))
up('SEQ')
host.push('expect row 0', 'expect cell 0', 'wait 950', 'shot triangle.png')
turn(3, 1)
host.push('expect wave 1')
hold('SEQ')
key(0)
up('SEQ')
hold('SEL')
key(0)
turn(0, 31)
up('SEL')
hold('SEQ')
key(26)
up('SEQ')
host.push('expect wave 1', 'expect cell 15', 'wait 950', 'shot ramp-second.png')
tap('EDIT')
tap('REC')
key(16)
tap('REC')
turn(0, 7)
host.push('listen')
turn(4, 6)
turn(5, 1)
host.push(
    'expect row 8',
    'expect command 6',
    'expect value 1',
    'wait 900',
    'said F01 WAVE FRAME',
    'shot wave-pair.png',
)
const preview = { keys: keys.join(','), ms: time + 950 }
tap('FX')
host.push('expect page 7', 'expect wave 1', 'wait 370', 'shot wave-target.png')
tap('EDIT')
host.push('expect row 8', 'expect command 6', 'expect value 1')
turn(0, -8)
host.push('expect code 46', 'expect note 69', 'expect instrument 2')
files()
for (const [i, letter] of [...'KEYWAVES'].entries()) {
    if (i) turn(4, 1)
    turn(5, letter.charCodeAt(0) - 'UNTITLED'.charCodeAt(i))
}
host.push('expect file 1', 'wait 1120', 'shot wave-title.png')
tap('SAVE')
host.push(
    'expect dirty 0',
    'expect slot 0',
    'reboot',
    'wait 900',
    'expect channel 2',
    'tap PLAY',
    'wait 495',
    'expect active 1',
    'expect key 69',
    'wait 770',
    'where',
)
const data = m.slot(0)
assert(data)
assert.deepEqual(m.project(), data)
assert.deepEqual(m.template(2), data)
assert.deepEqual(create(m.bank()).project(), data)
assert.deepEqual([...data.subarray(5216, 5220)], [46, 2, 0, 0])
assert.deepEqual([...data.subarray(5248, 5252)], [0, 255, 6, 1])
const wave = [...data.slice(27680, 27712)].flatMap(x => [x >> 4, x & 15])
const ramp = Array.from({ length: 32 }, (_, i) => Math.round((i * 15) / 31))
assert.deepEqual(wave, triangle.concat(ramp))
const song = makeCartridge(data, m.template())
assert.equal(song.title, 'KEYWAVES')
const file = newSave([song])
assert.deepEqual(savedSongs(file), [{ slot: 0, block: 0, name: 'KEYWAVES', version: 1 }])
assert.deepEqual(file.slice(0, 32768), song.ram)
assert.deepEqual(expandSong(file, 0, 0), song.ram)
assert.deepEqual(file.slice(0x6000, 0x6020), data.slice(27680, 27712))
const back = readCartridge(file, 'sav', 'KEYWAVES', m.template())
assert(m.open(back.project))
assert.deepEqual(back.project.slice(27680, 27712), data.slice(27680, 27712))
const compressed = readCartridge(song.data, 'lsdsng', 'Key-Waves.lsdsng', m.template())
assert.deepEqual(compressed.project, back.project)
fs.writeFileSync(
    path.join(out, 'panel.json'),
    JSON.stringify({ keys: keys.join(','), ms: time + 620, preview }),
)
fs.writeFileSync(path.join(out, 'panel.txt'), host.join('\n') + '\n')
fs.writeFileSync(path.join(out, 'Key-Waves.nib'), data)
fs.writeFileSync(path.join(out, 'Key-Waves.sav'), file)
fs.writeFileSync(path.join(out, 'Key-Waves.lsdsng'), song.data)
console.log('Panel to KEYWAVES. Both 32-sample frames, row 08, working SRAM and slot 00 verified.')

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
