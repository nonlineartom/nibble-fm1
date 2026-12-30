// SPDX-License-Identifier: MPL-2.0
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const root = path.resolve(__dirname, '..')
const dir = path.join(root, 'build/browser')
fs.mkdirSync(dir, { recursive: true })
const record = name => path.join(dir, name)
const entry = pathToFileURL(path.join(root, 'release/Nibble.html')).href
const button = name => `[data-button="${name}"]`
const timer = ms => new Promise(cb => setTimeout(cb, ms))
;(async () => {
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    let p,
        errors = [],
        network = []
    try {
        p = await browser.newPage({ viewport: { width: 1440, height: 920 }, acceptDownloads: true })
        p.setDefaultTimeout(4500)
        p.on('pageerror', err => errors.push(err.message))
        p.on('console', m => {
            if (m.type() === 'error') {
                console.error(m.text())
                errors.push(m.text())
            }
        })
        p.on('request', r => {
            if (/^https?:/.test(r.url())) network.push(r.url())
        })
        const wait = async (index, value) => {
            try {
                await p.waitForFunction(([i, v]) => state?.[i] === v, [index, value])
            } catch (err) {
                console.error(
                    'Expected',
                    index,
                    value,
                    'actual',
                    await p.evaluate(() => Array.from(state || [])),
                )
                throw err
            }
        }
        const tap = async name => p.click(button(name))
        const turn = async (id, n) => {
            const dial = p.locator(`[data-enc="${id}"]`)
            const box = await dial.boundingBox()
            await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
            await p.mouse.down()
            await p.mouse.move(box.x + box.width / 2, box.y + box.height / 2 - n * 5)
            await p.mouse.up()
        }
        const shot = async name => p.screenshot({ path: record(name + '.png'), fullPage: true })
        const exportFile = async (method, confirm, filename, option) => {
            await p.click('#export')
            const download = p.waitForEvent('download')
            await p.click(method)
            if (option) await p.selectOption('#stem', option)
            if (confirm) await p.click(confirm)
            const file = await download
            assert(file.suggestedFilename().endsWith(path.extname(filename)))
            await file.saveAs(record(filename))
            return fs.readFileSync(record(filename))
        }
        const openFile = async (name, yes = true) => {
            await p.click('#open')
            await p.setInputFiles('#choose', record(name))
            if (yes) await p.click('#yes')
        }
        await p.goto(entry)
        await wait(0, 2)
        await p.evaluate(() => document.fonts.ready)
        await shot('desktop')
        await p.keyboard.press('Space')
        await wait(8, 1)
        assert.equal(await p.evaluate(() => mode), 'AudioWorklet')
        assert.equal(await p.evaluate(() => context.state), 'running')
        await p.waitForTimeout(220)
        await shot('playing')
        await tap('PLAY')
        await wait(8, 0)
        await p.click('#screen')
        await p.waitForSelector('#large-lcd')
        await p.keyboard.press('Escape')
        await p.click('#about')
        assert.equal(await p.textContent('#modal-title'), 'Nibble 1.0 RC1')
        await p.click('#close-dialog')
        await p.click('#guide')
        await p.getByRole('button', { name: 'Sound', exact: true }).click()
        assert.match(await p.textContent('#dialog-body'), /pressure vibrato/)
        assert.match(await p.textContent('#dialog-body'), /32-sample blocks/)
        await p.getByRole('button', { name: 'Commands', exact: true }).click()
        assert.match(await p.textContent('#dialog-body'), /Vibrato/)
        await p.click('#close-dialog')
        await p.click('#new')
        await p.click('#blank')
        await wait(5, 255)
        await wait(10, 128)
        await tap('REC')
        await wait(7, 1)
        await p.keyboard.press('b')
        await wait(1, 1)
        await p.click('[data-key="14"]')
        await wait(1, 2)
        await p.keyboard.press('Enter')
        await wait(7, 0)
        await p.keyboard.press('ArrowUp')
        await wait(1, 1)
        await turn(5, 3)
        await turn(6, 5)
        await wait(18, 3)
        await p.keyboard.press('Shift+BracketLeft')
        await wait(28, 3)
        await p.keyboard.press('Shift+BracketRight')
        await wait(28, 4)
        await p.click('#hold-seq')
        await p.click('[data-key="26"]')
        await wait(1, 15)
        await p.click('#hold-seq')
        await wait(0, 2)
        await p.click('#hold-sel')
        await p.click('[data-key="0"]')
        await wait(1, 0)
        await p.click('[data-key="2"]')
        await wait(26, 0)
        await tap('ENV')
        await wait(26, -1)
        await p.click('#hold-sel')
        await p.keyboard.press('ArrowDown')
        await wait(1, 2)
        await p.keyboard.down('Shift')
        await tap('LFO')
        await p.keyboard.up('Shift')
        await wait(28, 6)
        await tap('SAVE')
        await wait(15, 0)
        await wait(16, 0)
        await p.waitForFunction(() => localStorage.getItem('nibble.fm1.v1')?.length > 500000)
        const nib = await exportFile('#exp-project', null, 'test.nib')
        assert.equal(nib.toString('ascii', 0, 4), 'NIB1')
        assert.equal(nib.length, 32536)
        assert.equal(nib[5216], 25)
        assert.equal(nib[5216 + 4], 32)
        assert.equal(nib[5216 + 8], 25)
        assert.equal(nib[5216 + 12], 32)
        assert.equal(nib[5216 + 4 + 2], 3)
        assert.equal(nib[5216 + 4 + 3], 5)
        await p.reload()
        await wait(15, 0)
        await wait(5, 0)
        await wait(16, 0)
        console.log('Local save, reload, key recording, knobs, range paste and undo/redo verified.')
        const nib2 = await exportFile('#exp-project', null, 'reopen.nib')
        assert(nib.equals(nib2), 'Slot CRC/payload changed after reload')
        for (const [name, page] of [
            ['HOME', 0],
            ['SEQ', 1],
            ['EDIT', 2],
            ['ENV', 3],
            ['ARP', 4],
            ['LFO', 5],
            ['FX', 6],
            ['FX', 7],
            ['GLO', 8],
        ]) {
            await tap(name)
            await wait(0, page)
        }
        await p.keyboard.down('Shift')
        await tap('GLO')
        await p.keyboard.up('Shift')
        await wait(0, 9)
        await p.keyboard.down('Shift')
        await tap('SEQ')
        await p.keyboard.up('Shift')
        await wait(0, 10)
        await p.click('[data-key="0"]')
        await wait(8, 1)
        await p.click('#panic')
        await wait(8, 0)
        await p.keyboard.down('Shift')
        await tap('SAVE')
        await p.keyboard.up('Shift')
        await wait(0, 11)
        await tap('EDIT')
        await tap('SEL')
        await wait(0, 13)
        await tap('SEL')
        await wait(0, 2)
        await p.click('#channels button:nth-child(3)')
        await wait(2, 2)
        await turn(2, 62)
        await wait(6, 64)
        await tap('ENV')
        await wait(0, 3)
        await tap('FX')
        await wait(0, 12)
        await p.click('#new')
        await p.click('#demo')
        await wait(10, 125)
        const wave = await exportFile('#exp-audio', '#render', 'four.wav')
        assert.equal(wave.readUInt32LE(24), 44100)
        assert.equal(wave.length, 44 + Math.round((4 * 240 * 44100) / 125) * 4)
        let l = 0,
            r = 0,
            stereo = 0,
            clipped = 0
        for (let i = 44; i < wave.length; i += 4) {
            const a = wave.readInt16LE(i),
                b = wave.readInt16LE(i + 2)
            if (Math.abs(a) > l) l = Math.abs(a)
            if (Math.abs(b) > r) r = Math.abs(b)
            if (a !== b) stereo++
            if (Math.max(Math.abs(a), Math.abs(b)) >= 32767) clipped++
        }
        assert(l > 2500 && r > 2500 && stereo > 1000 && !clipped)
        console.log('Four-channel WAV', wave.length, 'bytes. Peak L/R', l, r, 'clipped', clipped)
        const six = await exportFile('#exp-audio', '#render', 'six.wav', '-3')
        assert.equal(six.length, 68 + (wave.length - 44) * 3)
        assert.equal(six.readUInt16LE(20), 65534)
        assert.equal(six.readUInt16LE(22), 6)
        assert.equal(six.readUInt32LE(40), 0)
        assert.equal(six.subarray(60, 64).toString(), 'data')
        const exchange = await exportFile('#exp-lsdj', '#ok-exp', 'demo.lsdsng')
        assert.equal((exchange.length - 9) % 512, 0)
        const singleSave = await exportFile('#exp-save', '#save-download', 'one.sav')
        assert(singleSave.equals(fs.readFileSync(path.join(root, 'build/ref/output.sav'))))
        await p.click('#export')
        await p.click('#exp-save')
        assert(await p.isChecked('#save-work'))
        assert(await p.isDisabled('#save-work'))
        assert.equal(await p.textContent('#save-total'), '1 song')
        assert(await p.isDisabled('#save-slot-1'))
        await p.check('#save-slot-0')
        assert.equal(await p.textContent('#save-total'), '2 songs')
        await shot('save-image')
        const save = p.waitForEvent('download')
        await p.click('#save-download')
        await (await save).saveAs(record('several.sav'))
        assert.equal(fs.statSync(record('several.sav')).size, 131072)
        // Match the real panel sequence for the second chip profile.
        await tap('GLO')
        await wait(0, 8)
        await turn(0, 3)
        await turn(6, 1)
        const colorProject = await exportFile('#exp-project', null, 'color.nib')
        assert.equal(colorProject[48], 2)
        assert.equal(colorProject[49], 0)
        const colorMix = await exportFile('#exp-audio', '#render', 'color.wav')
        const colorTaps = await exportFile('#exp-audio', '#render', 'color-six.wav', '-3')
        assert.equal(colorMix.length, wave.length)
        assert.equal(colorTaps.length, six.length)
        assert(!colorMix.equals(wave))
        assert(!colorTaps.equals(six))
        await openFile('several.sav', false)
        await p.waitForSelector('#which-song')
        assert.equal(await p.locator('#which-song option').count(), 3)
        await p.selectOption('#which-song', '1')
        await p.click('#pick-song')
        await p.click('#yes')
        await wait(10, 128)
        const slotSong = await exportFile('#exp-project', null, 'slot-import.nib')
        assert.equal(slotSong[5216], 25)
        assert.equal(slotSong[5216 + 4 + 2], 3)
        assert.equal(slotSong[5216 + 4 + 3], 5)
        console.log('Verified a new cartridge save and the selected extra slot through a second import.')
        await openFile('test.nib')
        await wait(10, 128)
        await wait(16, 1)
        const after = await exportFile('#exp-project', null, 'roundtrip.nib')
        assert(nib.equals(after))
        const bad = Buffer.from(nib)
        bad[120] ^= 1
        fs.writeFileSync(record('bad.nib'), bad)
        await openFile('bad.nib', false)
        await p.waitForSelector('#error-detail')
        assert.match(await p.textContent('#error-detail'), /Invalid|checksum/)
        await p.click('#dismiss-error')
        assert(nib.equals(await exportFile('#exp-project', null, 'preserved.nib')))
        await openFile('demo.lsdsng')
        await wait(10, 125)
        console.log('Exchange, malformed project rejection and project round trip verified.')
        const hit = Buffer.from(wave.subarray(0, 44 + 4410 * 4))
        hit.writeUInt32LE(hit.length - 8, 4)
        hit.writeUInt32LE(hit.length - 44, 40)
        fs.writeFileSync(record('tick.wav'), hit)
        await p.click('#open')
        await p.setInputFiles('#choose-hits', record('tick.wav'))
        await p.click('#yes')
        await wait(30, 1)
        const kit = await exportFile('#exp-kit', null, 'test.nbk')
        assert.equal(kit.length, 16392)
        assert.equal(kit.toString('ascii', 0, 4), 'NBK2')
        assert.equal(kit.toString('ascii', 8, 12), 'TICK')
        await openFile('test.nbk')
        await wait(31, 2)
        await tap('SAVE')
        await wait(16, 0)
        await p.reload()
        await wait(30, 1)
        const kit2 = await exportFile('#exp-kit', null, 'kitcopy.nbk')
        assert(kit.equals(kit2))
        const generation = await p.evaluate(() => state[31])
        await openFile('check.kit', false)
        assert.match(await p.textContent('#limitations'), /CHECK · 15 sounds · 1018 frames/)
        await p.click('#yes')
        await wait(31, generation + 1)
        const fromCart = await exportFile('#exp-kit', null, 'fromcart.nbk')
        assert(fromCart.equals(fs.readFileSync(record('check.nbk'))))
        const toCart = await exportFile('#cart-kit', null, 'tocartridge.kit')
        assert(toCart.equals(fs.readFileSync(record('check.kit'))))
        await openFile('map.lsdsng', false)
        await p.selectOption('#kit-map', '63')
        await shot('kit-link')
        await p.click('#yes')
        await p.waitForFunction(() => state[16] === 1)
        const linked = await exportFile('#exp-project', null, 'linked.nib')
        assert.equal(linked[21536 + 32 * 4 + 28], 3)
        assert.equal(linked[23584 + 8 * 4 + 6], 64)
        console.log(
            'Verified kit authoring, installation, persistence, full LSDj bank round trip and cartridge bank linking.',
        )
        for (const [width, height, name] of [
            [1280, 720, 'small'],
            [820, 1024, 'tablet'],
            [390, 844, 'phone'],
            [320, 568, 'narrow'],
        ]) {
            await p.setViewportSize({ width, height })
            await p.waitForTimeout(100)
            await shot(name)
            assert(
                await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
                name + ' horizontal overflow',
            )
        }
        assert.deepEqual(network, [])
        assert.deepEqual(errors, [])
        console.log('14 pages, screens, mobile layouts, offline Web Audio, no outgoing connections.')
    } catch (err) {
        if (p) await p.screenshot({ path: record('failure.png'), fullPage: true }).catch(() => {})
        console.error(errors)
        throw err
    } finally {
        await browser.close()
    }
})().catch(error => {
    console.error(error)
    process.exitCode = 1
})
