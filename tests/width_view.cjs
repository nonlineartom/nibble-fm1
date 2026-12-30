// SPDX-License-Identifier: MPL-2.0
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const dir = path.resolve(__dirname, '../build/browser')
fs.mkdirSync(dir, { recursive: true })
const href = pathToFileURL(path.resolve(__dirname, '../release/Nibble.html')).href
async function check(browser, fallback) {
    const p = await browser.newPage({ viewport: { width: 1366, height: 850 } })
    const errors = []
    p.on('pageerror', e => errors.push(e.message))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) errors.push(r.url())
    })
    if (fallback)
        await p.addInitScript(() => {
            window.AudioWorkletNode = undefined
        })
    p.setDefaultTimeout(7000)
    const tap = name => p.click('[data-button="' + name + '"]')
    const key = n => p.locator('[data-key="' + n + '"]')
    const seq = () => p.click('#hold-seq')
    const at = (i, n) => p.waitForFunction(([i, v]) => state?.[i] === v, [i, n])
    const title = t => p.waitForFunction(t => document.querySelector('#page')?.textContent === t, t)
    const turn = async (i, n) => {
        for (let j = 0; j < Math.abs(n); j++)
            await p.locator('[data-enc="' + i + '"]').press(n > 0 ? 'ArrowUp' : 'ArrowDown')
    }
    try {
        await p.goto(href)
        await at(0, 2)
        await turn(5, 9)
        await at(49, 1)
        await turn(6, -7)
        await at(49, 2)
        await title('Pulse width')
        assert.deepEqual(await p.evaluate(() => [...state.slice(49, 52)]), [2, 1, 0])
        await tap('FX')
        await at(0, 3)
        await title('Pulse instrument')
        await seq()
        await title('Choose a width')
        for (const [id, label] of [
            [0, 'C2'],
            [9, 'C3'],
            [18, 'C4'],
            [26, 'C5'],
        ]) {
            assert.match(
                await key(id).getAttribute('aria-label'),
                new RegExp('Play ' + label + ' and set patch width'),
            )
        }
        await key(18).click()
        await at(52, 2)
        await p.waitForFunction(() => current.description.includes('Pulse width 50%'))
        if (!fallback) await p.screenshot({ path: path.join(dir, 'width-view.png'), fullPage: true })
        await seq()
        await title('Pulse instrument')
        assert.doesNotMatch(await key(18).getAttribute('aria-label'), /patch width/)
        await p.keyboard.press('Shift+BracketLeft')
        await at(52, 1)
        await p.keyboard.press('Shift+BracketRight')
        await at(52, 2)
        await tap('EDIT')
        await at(49, 2)
        await at(50, 2)
        await tap('FX')
        await tap('PLAY')
        await at(8, 1)
        await seq()
        await title('Choose a width')
        assert.match(await key(26).getAttribute('aria-label'), /Set patch width 75%/)
        await key(26).click()
        await at(52, 3)
        await at(8, 1)
        await seq()
        await tap('PLAY')
        await at(8, 0)
        await tap('EDIT')
        await at(49, 2)
        await at(50, 3)
        await tap('ENV')
        await tap('REC')
        await at(7, 1)
        await at(52, -1)
        await seq()
        await key(9).click()
        await at(0, 2)
        await at(1, 5)
        assert.deepEqual(errors, [])
    } catch (e) {
        console.error(
            'Width UI',
            fallback,
            errors,
            await p.evaluate(() => [
                document.querySelector('#page')?.textContent,
                typeof state === 'undefined' ? [] : state && [...state],
                typeof current === 'undefined' ? '' : current?.description,
            ]),
        )
        throw e
    } finally {
        await p.close()
    }
}
;(async () => {
    const b = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    try {
        await check(b, false)
        await check(b, true)
    } finally {
        await b.close()
    }
    console.log(
        'Width labels, W shortcut, choice, undo, redo, live change and armed step grid verified in both audio paths.',
    )
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
