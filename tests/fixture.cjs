// SPDX-License-Identifier: MPL-2.0
const fs = require('node:fs'),
    path = require('node:path'),
    vm = require('node:vm')
const root = path.resolve(__dirname, '..')
const source = ['machine', 'binary', 'kits', 'cartridge', 'lsdsng']
    .map(file => fs.readFileSync(path.join(root, 'web', file + '.js'), 'utf8'))
    .join('\n')
const hex = n => n.toString(16).toUpperCase().padStart(2, '0')
const api = vm.runInThisContext(`(function(hex){${source}
return {NibbleMachine,makeCartridge,newSave,readCartridge,packSong,expandSong,savedSongs,offsets,seal,textAt,importKit,exportKit,upgradeKit,kitEnd,emptyKit,kitLinks,linkUserKit,setNibble,getNibble}})`)(
    hex,
)
const wasm = new WebAssembly.Module(fs.readFileSync(path.join(root, 'fm1/build/emu/app.wasm')))
const create = (flash, volume = 4096) => new api.NibbleMachine(wasm, flash, volume)
module.exports = { ...api, create, root, wasm }
