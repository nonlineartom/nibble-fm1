// SPDX-License-Identifier: MPL-2.0
// Exercise the local screen reader bridge in both audio runtimes.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const dir = path.resolve(__dirname, '../build/browser')
const href = pathToFileURL(path.resolve(__dirname, '../release/Nibble.html')).href
async function exercise(browser, fallback) {
    const p = await browser.newPage({ viewport: { width: 1366, height: 850 } })
    const network = [],
        errors = []
    p.on('pageerror', e => errors.push(e.message))
    p.on('request', req => {
        if (/^https?:/.test(req.url())) network.push(req.url())
    })
    if (fallback)
        await p.addInitScript(() => {
            window.AudioWorkletNode = undefined
        })
    p.setDefaultTimeout(5200)
    const text = (s, large = false) =>
        p.waitForFunction(
            ([id, t]) => document.getElementById(id)?.textContent.includes(t),
            [large ? 'large-announcement' : 'lcd-announcement', s],
        )
    const key = k => p.keyboard.press(k)
    const status = () => p.textContent('#lcd-announcement')
    try {
        await p.goto(href)
        await p.waitForFunction(() => current?.description)
        assert.equal(await p.isVisible('#lcd-text'), false)
        assert.match(await p.textContent('#lcd-text'), /Phrase 00 Pulse 1 row 00 C 4 instrument 00 K09/)
        await key('/')
        await text('C 4 instrument 00 K09')
        assert(await p.evaluate(() => !context))
        await p.click('#guide')
        await p.getByRole('button', { name: 'Keys', exact: true }).click()
        await p.click('#readout')
        assert.equal(await p.getAttribute('#readout', 'aria-pressed'), 'true')
        await key('Escape')
        assert(await p.isVisible('#lcd-text'))
        assert(await p.evaluate(() => !context))
        await key('ArrowDown')
        await text('row 01 blank')
        await key('ArrowUp')
        await text('row 00 C 4')
        await p.focus('[data-enc="3"]')
        await key('ArrowUp')
        await text('C sharp 4')
        assert.equal(await status(), 'C sharp 4')
        assert.equal(await p.getAttribute('[data-enc="3"]', 'aria-label'), 'Knob 1, NOTE')
        await p.click('[data-button=ENV]')
        await text('PLUCK group 1')
        await p.focus('[data-enc="4"]')
        await key('ArrowUp')
        await text('DUTY 50%')
        assert.equal(await status(), 'DUTY 50%')
        await p.click('#screen')
        await p.waitForSelector('#large-description')
        assert.match(await p.textContent('#large-description'), /PLUCK group 1 .* DUTY 50%/)
        await key('/')
        await text('DUTY 50%', true)
        await key('ArrowDown')
        await text('group 2', true)
        if (!fallback) {
            await p.screenshot({ path: path.join(dir, 'readout.png') })
            await p.setViewportSize({ width: 390, height: 844 })
            assert(
                await p.evaluate(
                    () =>
                        document.getElementById('dialog-body').scrollWidth <=
                        document.getElementById('dialog-body').clientWidth + 1,
                ),
            )
        }
        await p.click('#readout')
        await text('announcements off', true)
        await key('Escape')
        await key('ArrowUp')
        await p.waitForFunction(() => current.description.includes('group 1'))
        assert.equal(await p.isVisible('#lcd-text'), false)
        await key('Backslash')
        await text('group 1')
        assert(await p.isVisible('#lcd-text'))
        await key('Backslash')
        await text('announcements off')
        await key('ArrowDown')
        await p.waitForFunction(() => current.description.includes('group 2'))
        await p.waitForTimeout(300)
        assert.equal(await status(), 'LCD announcements off')
        await p.keyboard.down('Shift')
        await p.click('[data-button=GLO]')
        await p.waitForFunction(() => state[0] === 9)
        await p.click('[data-button=GLO]')
        await p.keyboard.up('Shift')
        await p.waitForFunction(() => state[0] === 14)
        await p.waitForFunction(() => current.description.includes('Chip check DMG White key 1'))
        assert.equal(await p.textContent('#page'), 'Chip Check')
        assert.equal(await p.getAttribute('[data-enc="5"]', 'aria-label'), 'Knob 3, AMP')
        await p.click('[data-button=PLAY]')
        await p.waitForFunction(() => state[8] === 1 && current.description.includes('Playing all'))
        await p.click('[data-button=PLAY]')
        await p.waitForFunction(() => state[8] === 0)
        await p.click('[data-button=GLO]')
        await p.waitForFunction(() => state[0] === 9)
        assert.deepEqual(network, [])
        assert.deepEqual(errors, [])
        const runtime = await p.evaluate(() => mode)
        assert.equal(runtime, fallback ? 'Web Audio compatibility mode' : 'AudioWorklet')
        console.log(runtime, 'verified local descriptions, reader messages and disabling')
    } finally {
        await p.close()
    }
}
;(async () => {
    fs.mkdirSync(dir, { recursive: true })
    const b = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    try {
        await exercise(b, false)
        await exercise(b, true)
    } finally {
        await b.close()
    }
})().catch(err => {
    console.error(err)
    process.exitCode = 1
})
