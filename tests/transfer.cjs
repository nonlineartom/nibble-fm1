// SPDX-License-Identifier: MPL-2.0
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const path = require('node:path'),
    fs = require('node:fs')
const { pathToFileURL } = require('node:url')
const root = path.resolve(__dirname, '..')
;(async () => {
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const page = await browser.newPage({ acceptDownloads: true })
    page.setDefaultTimeout(5000)
    const errors = []
    page.on('pageerror', err => errors.push(err.message))
    try {
        // Stub every MIDI request, including denied permission. All replies
        // come from a second instrument using the actual C file service.
        await page.addInitScript(() => {
            window.requests = []
            Object.defineProperty(navigator, 'requestMIDIAccess', {
                value: async options => {
                    requests.push(options)
                    if (!window.fakePorts) throw Error('Denied')
                    return fakePorts
                },
            })
        })
        await page.goto(pathToFileURL(path.join(root, 'release/Nibble.html')).href)
        await page.evaluate(() => ready)
        const click = id => page.click('#' + id)
        const choose = async () => {
            await click('open')
            await click('usb-files')
            await click('usb-choose')
        }
        assert.deepEqual(await page.evaluate(() => requests), [])
        await choose()
        assert.match(await page.innerText('#error-detail'), /permission/i)
        await click('dismiss-error')
        await page.evaluate(() => {
            const peer = (window.peer = new NibbleMachine(wasm, null, 4096))
            const ex = peer.e
            const listeners = (window.listeners = new Set())
            const input = {
                name: 'Nibble FM-1',
                id: 'i',
                addEventListener: (_, f) => listeners.add(f),
                removeEventListener: (_, f) => listeners.delete(f),
            }
            window.sends = 0
            const output = {
                id: 'o',
                name: 'Nibble FM-1',
                send: b => {
                    sends++
                    peer.bytes(ex.web_sx_in_buf(), b.length).set(b)
                    ex.web_sx_in(b.length)
                    peer.render(128)
                    const a = peer.bytes(ex.web_sx_out_buf(), ex.web_sx_out_len()).slice()
                    ex.web_sx_out_clear()
                    if (!a.length) throw Error('C file service did not respond')
                    const reply = () => listeners.forEach(f => f({ data: a }))
                    if (window.delayed) {
                        window.delayed = false
                        setTimeout(reply, 400)
                    } else reply()
                },
            }
            window.fakePorts = {
                inputs: new Map([['i', input]]),
                outputs: new Map([['o', output]]),
                sysexEnabled: true,
            }
            window.otherWriter = () => new SongPort(input, output)
        })
        await choose()
        await click('usb-read')
        await page.waitForSelector('#usb-slot')
        assert.equal(await page.evaluate(() => sends), 6)
        await click('close-dialog')
        await page.evaluate(() => {
            // Change one decoded HELLO to ensure we stop at the identity check.
            const original = SongPort.prototype.hello
            SongPort.prototype.hello = async function () {
                SongPort.prototype.hello = original
                return { ...(await original.call(this)), name: 'OTHER' }
            }
        })
        await choose()
        await click('usb-read')
        assert.match(await page.innerText('#error-detail'), /compatible/)
        assert.equal(await page.evaluate(() => sends), 7)
        await click('dismiss-error')
        await choose()
        await click('usb-read')
        await page.waitForSelector('#usb-slot')
        assert.equal(await page.isDisabled('#usb-backup'), true)
        await click('usb-send')
        await click('usb-cancel')
        await click('usb-send')
        await page.evaluate(() => {
            window.delayed = true
        })
        await click('usb-confirm')
        await page.keyboard.press('Escape')
        assert.equal(await page.isDisabled('#close-dialog'), true)
        assert.match(await page.innerText('#usb-status'), /A.nib verified/)
        const copy = page.waitForEvent('download')
        await click('usb-backup')
        const saved = await copy
        assert.match(saved.suggestedFilename(), /FM1-A-BIT_TEST\.nib/)
        const bytes = fs.readFileSync(await saved.path())
        assert.deepEqual(bytes, Buffer.from(await page.evaluate(() => Array.from(preview.project()))))
        await click('close-dialog')
        await click('new')
        await click('blank')
        await page.waitForFunction(() => state[10] === 128)
        await choose()
        await click('usb-read')
        await click('usb-open')
        assert.match(await page.innerText('#limitations'), /A\.nib/)
        await click('yes')
        await page.waitForFunction(() => state[10] === 125)
        await page.evaluate(async () => {
            const kit = new Uint8Array(16392)
            writeAscii(kit, 0, 'NBK2')
            writeAscii(kit, 8, 'TICK' + '----'.repeat(14))
            for (let j = 0; j < 15; j++) kit[68 + 2 * j] = 64
            if ((await query({ type: 'open', bytes: seal(kit), kit: true })).result !== 1)
                throw Error('Kit declined')
        })
        await page.waitForFunction(() => state[30] === 1)
        await click('export')
        await click('usb-files')
        await click('usb-choose')
        await click('usb-read')
        await page.selectOption('#usb-slot', '4')
        await click('usb-send')
        await click('usb-confirm')
        assert.match(await page.innerText('#usb-status'), /user.nbk verified/)
        assert.equal(await page.evaluate(() => peer.kit().length), 16392)
        await page.selectOption('#usb-slot', '0')
        await click('usb-send')
        assert.equal(await page.innerText('#usb-confirm'), 'Replace file')
        await page.evaluate(async () => {
            const client = otherWriter()
            client.budget = 80
            await client.write(0, preview.template(0))
            client.close()
        })
        await click('usb-confirm')
        assert.match(await page.innerText('#error-detail'), /destination changed/)
        await click('dismiss-error')
        await choose()
        await click('usb-read')
        await click('usb-send')
        await click('usb-confirm')
        assert.match(await page.innerText('#usb-status'), /A.nib verified/)
        await click('close-dialog')
        await page.waitForFunction(() => listeners.size === 0)
        assert.equal(await page.evaluate(() => requests.every(s => s.sysex === true)), true)
        assert.deepEqual(errors, [])
        console.log(
            'PASS MIDI permission, HELLO mismatch, slot list, send, CRC read-back, backup, open, kit, overwrite and disconnect',
        )
    } catch (e) {
        console.error(await page.locator('dialog').innerText({ timeout: 300 }), errors)
        throw e
    } finally {
        await browser.close()
    }
})().catch(err => {
    console.error(err.message)
    process.exitCode = 1
})
