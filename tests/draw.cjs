// SPDX-License-Identifier: MPL-2.0
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const dir = path.resolve(__dirname, '../build/browser')
const href = pathToFileURL(path.resolve(__dirname, '../release/Nibble.html')).href
const firstWave = 27680
const white = i => `[data-key="${[0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26][i]}"]`
const digits = bytes => Array.from(bytes.subarray(firstWave, firstWave + 16)).flatMap(b => [b >> 4, b & 15])
async function exercise(browser, fallback) {
    const p = await browser.newPage({ viewport: { width: 1366, height: 850 }, acceptDownloads: true })
    const errors = []
    p.on('pageerror', e => errors.push(e.message))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) errors.push(r.url())
    })
    if (fallback)
        await p.addInitScript(() => {
            window.AudioWorkletNode = undefined
        })
    p.setDefaultTimeout(6000)
    const wait = (index, value) => p.waitForFunction(([i, v]) => state?.[i] === v, [index, value])
    const read = t => p.waitForFunction(s => current.description.includes(s), t)
    const hint = t => p.waitForFunction(s => document.querySelector('#page').textContent === s, t)
    const key = i => p.click(white(i))
    const tap = b => p.click(`[data-button="${b}"]`)
    const sel = () => p.click('#hold-sel')
    const seq = () => p.click('#hold-seq')
    const save = async () => {
        await p.click('#export')
        const download = p.waitForEvent('download')
        await p.click('#exp-project')
        const saved = fs.readFileSync(await (await download).path())
        assert.equal(saved.toString('ascii', 0, 4), 'NIB1')
        assert.equal(saved.length, 32536)
        return saved
    }
    try {
        await p.goto(href)
        await wait(0, 2)
        await p.keyboard.press('ArrowRight')
        await p.keyboard.press('ArrowRight')
        await wait(2, 2)
        await tap('FX')
        await tap('FX')
        await wait(0, 7)
        await wait(22, 0)
        const before = await save()
        await seq()
        await hint('Draw levels')
        assert.match(await p.getAttribute(white(15), 'aria-label'), /Write level 15 \(hex F\)/)
        await key(0)
        await read('Wrote sample 00 level 0 next 01')
        await key(15)
        await read('Wrote sample 01 level 15 next 02')
        await wait(1, 2)
        await seq()
        await wait(28, 1)
        await p.keyboard.press('Shift+BracketLeft')
        await wait(28, 0)
        assert.deepEqual(digits(await save()), digits(before))
        await p.keyboard.press('Shift+BracketRight')
        await wait(28, 1)
        assert.deepEqual(digits(await save()).slice(0, 2), [0, 15])
        await sel()
        await hint('Select samples')
        assert.match(await p.getAttribute(white(15), 'aria-label'), /Select sample 0F/)
        await key(0)
        await key(15)
        await wait(26, 0)
        await wait(1, 15)
        await sel()
        await seq()
        await hint('Draw a ramp')
        await key(15)
        await read('Ramp from 00 Wrote sample 0F level 15')
        await seq()
        await sel()
        await tap('ENV')
        await wait(26, -1)
        await sel()
        await seq()
        await tap('OCT+')
        await wait(1, 31)
        await seq()
        await sel()
        await key(0)
        await wait(1, 16)
        await tap('LFO')
        await sel()
        await wait(28, 3)
        assert.deepEqual(
            digits(await save()),
            Array.from({ length: 32 }, (_, i) => i & 15),
        )
        // The selection crosses the two 16-key banks, and can run backwards.
        await sel()
        await key(15)
        await wait(1, 31)
        for (let i = 0; i < 31; i++) await p.keyboard.press('ArrowUp')
        await wait(1, 0)
        await wait(26, 31)
        await sel()
        await seq()
        await hint('Draw a ramp')
        await key(0)
        await read('Ramp from 1F Wrote sample 00 level 0')
        if (!fallback) await p.screenshot({ path: path.join(dir, 'drawing.png'), fullPage: true })
        await seq()
        await wait(28, 4)
        const full = await save()
        assert.deepEqual(
            digits(full),
            Array.from({ length: 32 }, (_, i) => Math.round((15 * i) / 31)),
        )
        assert.deepEqual(
            Array.from(full.subarray(firstWave + 16, firstWave + 4096)),
            Array.from(before.subarray(firstWave + 16, firstWave + 4096)),
        )
        await p.click('#new')
        await p.click('#keywaves')
        await wait(0, 2)
        await wait(2, 2)
        await wait(44, -1)
        await sel()
        await key(8)
        await sel()
        await wait(1, 8)
        await wait(44, 1)
        await hint('Wave frame')
        await read('F01 WAVE FRAME')
        await p.waitForFunction(() => document.querySelector('#intro').textContent.includes('frame 01'))
        if (!fallback) await p.screenshot({ path: path.join(dir, 'wave-jump.png'), fullPage: true })
        await tap('FX')
        await wait(0, 7)
        await wait(22, 1)
        await tap('EDIT')
        await wait(44, 1)
        const knob = p.locator('[data-enc="6"]')
        await knob.press('ArrowLeft')
        await wait(44, 0)
        await read('NO OFFSET')
        await knob.press('ArrowLeft')
        await wait(44, 255)
        await read('MOVE -1')
        await tap('FX')
        await wait(22, 255)
        await tap('EDIT')
        await knob.press('ArrowRight')
        await knob.press('ArrowRight')
        await wait(44, 1)
        assert.deepEqual(
            await save(),
            fs.readFileSync(path.resolve(__dirname, '../build/keywaves/Key-Waves.nib')),
        )
        await p.click('#new')
        await p.click('#pulsesweep')
        await wait(0, 2)
        await wait(2, 0)
        await wait(45, 0x27)
        await hint('Pulse sweep')
        await read('PU1 SWEEP NR10 27')
        for (const [r, from, to] of [
            [4, 0x27, 0x2f],
            [8, 0x2f, 0x27],
            [12, 0x27, 0],
            [0, 0x3c, 0x27],
            [4, 0x27, 0x2f],
        ]) {
            await sel()
            await key(r)
            await sel()
            await wait(1, r)
            await wait(46, from)
            await wait(45, to)
            await hint('Pulse sweep')
            assert.match(await p.textContent('#intro'), /Each S command/)
        }
        assert.equal(await p.locator('.compare-link').getAttribute('href'), 'Compare.html#pulse-sweep')
        if (!fallback) {
            await p.mouse.move(1, 1)
            await p.waitForTimeout(1190)
            await p.screenshot({ path: path.join(dir, 'sweep-player.png'), fullPage: true })
        }
        await tap('FX')
        await hint('Sweep setting')
        await wait(48, 0x3c)
        await knob.press('ArrowRight')
        await wait(48, 0x3b)
        await knob.press('ArrowLeft')
        await wait(48, 0x3c)
        await tap('EDIT')
        await wait(1, 4)
        await wait(45, 0x2f)
        await knob.press('ArrowRight')
        await wait(45, 0x2e)
        await knob.press('ArrowLeft')
        await wait(45, 0x2f)
        await p.locator('#channels button').nth(1).click()
        await wait(45, -1)
        await hint('Phrase')
        await p.locator('#channels button').first().click()
        await wait(45, 0x2f)
        assert.deepEqual(
            await save(),
            fs.readFileSync(path.resolve(__dirname, '../build/pulsesweep/Pulse-Sweep.nib')),
        )
        assert.deepEqual(errors, [])
        console.log(
            fallback ? 'Fallback' : 'AudioWorklet',
            'Wave levels, two ranges, undo, copy, paste and all 32 samples and the Key Waves and Pulse Sweep shortcuts passed.',
        )
    } catch (e) {
        console.error(
            await p.evaluate(() => [
                document.querySelector('#page').textContent,
                current.description,
                Array.from(state),
            ]),
            errors,
        )
        throw e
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
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
