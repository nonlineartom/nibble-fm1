// SPDX-License-Identifier: MPL-2.0
const assert = require('node:assert/strict')
const crypto = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const b = require('./fixture.cjs')
const directory = path.join(b.root, 'build/browser')
fs.mkdirSync(directory,{recursive:true})
const sha = array => crypto.createHash('sha256').update(array).digest('hex')
const sound = b.emptyKit('CHECK')
const size = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 913]
let cursor = 0
for (let i = 0; i < 15; i++) {
    sound.set(Buffer.from('H' + String(i).padStart(2, '0') + ' '), 8 + i * 4)
    for (let j=0;j<size[i]*32;j++) {
        const v=15-((j*5+i*3+Math.floor(j/7))%16)
        b.setNibble(sound,196+cursor++,v)
    }
    sound[68+i*2]=cursor&255
    sound[69+i*2]=cursor>>8
}
assert.equal(cursor,32576)
const packed = b.exportKit(b.seal(sound))
// Regenerate this independent reference with tests/reference/patcher.py.
// The digest covers all 1,018 frames and excludes names and pointers.
const expected='09b6bae733f757a9711d5619dc125843953d116c5f9f11dca5e68f494c0a0b58'
assert.equal(sha(packed.subarray(96)),expected)
assert.deepEqual([...packed.slice(0,4)],[0x60,0x40,0x70,0x40])
assert.deepEqual([...packed.slice(30,32)],[0x00,0x80])
assert.equal(packed[0x5f],1)
const back = b.importKit(packed)
assert.deepEqual(back.kit,sound)
assert.deepEqual(b.exportKit(back.kit),packed)
// Force nonzero WASI output slots independent of compiler stack layout.
const memory = new WebAssembly.Memory({ initial: 1 })
const host = b.NibbleMachine.wasi(() => memory.buffer)
for (let i=0; i<2; i++) {
    const data = new Uint32Array(memory.buffer, 32, 5)
    data.fill(0xaaaaaaaa)
    assert.equal(host.environ_sizes_get(36,44),0)
    assert.deepEqual([...data],[0xaaaaaaaa,0,0xaaaaaaaa,0,0xaaaaaaaa])
    assert.equal(host.clock_time_get(0,0n,32),0)
    assert.deepEqual([...data],[0,0,0xaaaaaaaa,0,0xaaaaaaaa])
    memory.grow(1)
}
const player = b.create()
assert.equal(player.open(back.kit,true),1)
assert.deepEqual(b.create(player.bank()).kit(),sound)
fs.writeFileSync(path.join(directory,'check.kit'),packed)
fs.writeFileSync(path.join(directory,'check.nbk'),sound)
for(const [index,value] of [[0,0],[1,0],[2,0x67],[3,0x3f],[4,0x60],[31,0x81]]) {
    const bad=packed.slice()
    bad[index]=value
    assert.throws(()=>b.importKit(bad))
}
assert.throws(()=>b.importKit(packed.subarray(1)))
const empty=packed.slice()
empty.fill(0,2,32)
assert.throws(()=>b.importKit(empty))
const legacy = packed.slice()
legacy[0x5f]=0
const old=b.importKit(legacy)
assert(old.notes.join(' ').includes('legacy'))
for(let i=0;i<cursor;i++)
    assert.equal(b.getNibble(old.kit,196+i),15-b.getNibble(legacy,192+i))
// Partial hits are padded separately without pulling in the following sound.
const partial = b.emptyKit()
partial[98]=0x23
partial[99]=0x45
for(let i=0;i<15;i++)partial[68+i*2]=i?4:3
const round = b.importKit(b.exportKit(b.seal(partial))).kit
assert.equal(b.kitEnd(round,0),32)
assert.equal(b.kitEnd(round,1),64)
assert.deepEqual([...round.slice(98,100)],[0x23,0x48])
assert.equal(round[114],0x58)
for(let i=0;i<15;i++){
    const n=i===0?1:32576
    partial[68+i*2]=n&255
    partial[69+i*2]=n>>8
}
assert.throws(()=>b.exportKit(b.seal(partial)),/Padding/)
const first=b.emptyKit().slice(0,12098)
first[3]=49
first[68]=27
for(let i=1;i<15;i++)first[68+i*2]=27
const newKit=b.upgradeKit(b.seal(first))
assert.equal(player.open(newKit,true),1)
assert.deepEqual(newKit.subarray(8,12098),first.subarray(8))
first[72]^=1
assert.throws(()=>b.upgradeKit(first),/checksum/)
// Link by original cartridge bank ID, leaving other assignments untouched.
const demo = player.template(1)
const inst=b.offsets.inst+4*32, slice=b.offsets.slice+4*8
demo[inst+28]=2
demo[slice+6]=64
demo[inst+29]=0
demo[slice+7]=0
const linked=b.linkUserKit(b.seal(demo),63)
assert.equal(linked[inst+28],3)
assert.equal(linked[inst+29],0)
assert.equal(linked[slice+6],64)
assert.equal(demo[inst+28],2)
assert.equal(player.open(linked),1)
const defaults=player.template()
const cart=b.makeCartridge(linked,defaults)
const reloaded=b.readCartridge(cart.data,'lsdsng','kit.lsdsng',defaults.slice()).project
assert.equal(reloaded[slice+6],64)
assert.equal(b.linkUserKit(reloaded,0)[slice+7],1)
assert.throws(()=>b.linkUserKit(demo,64))
fs.writeFileSync(path.join(directory,'map.lsdsng'),cart.data)
console.log('LSDj Patcher payload matched. Verified all 32,576 samples, names, frame padding, invalid inputs, bank mapping and persistence.')

