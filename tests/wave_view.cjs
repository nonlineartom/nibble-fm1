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
        await turn(1, 2)
        await at(2, 2)
        await tap('ENV')
        await title('Wave instrument')
        await seq()
        await title('Synth keys')
        await at(73, 3)
        await at(74, 0)
        await at(75, 69)
        assert.match(await p.locator('.compare-link').getAttribute('href'), /#synth-keys$/)
        assert.match(await key(26).getAttribute('aria-label'), /synth bank 0F · Ping-pong · A4/)
        assert.equal(await key(0).locator('span').innerText(), '00')
        await key(2).click()
        await at(74, 16)
        await p.waitForFunction(() => current.description.includes('bank 01 start frame 10'))
        await key(11).hover()
        await p.mouse.down()
        await p.waitForFunction(() => state[76] > 96 && state[76] < 112)
        if (!fallback) await p.screenshot({ path: path.join(dir, 'synth-keys-view.png'), fullPage: true })
        await p.mouse.up()
        await at(74, 96)
        await seq()
        await title('Wave instrument')
        await key(7).click()
        await at(75, 60)
        await turn(5, -3)
        await at(73, 0)
        await seq()
        await title('Frame keys')
        await tap('OCT+')
        await at(74, 112)
        await at(14, 0)
        assert.equal(await key(26).locator('span').innerText(), '7F')
        assert.match(await key(26).getAttribute('aria-label'), /wave frame 7F · Manual · C4/)
        await key(26).hover()
        await p.mouse.down()
        await at(76, 127)
        if (!fallback) await p.screenshot({ path: path.join(dir, 'frame-keys-view.png'), fullPage: true })
        await p.mouse.up()
        await at(76, -1)
        await turn(0, -1)
        await at(74, 126)
        await seq()
        await title('Wave instrument')
        await tap('FX')
        await at(0, 6)
        await at(22, 126)
        await tap('FX')
        await at(0, 7)
        await at(22, 126)
        await tap('EDIT')
        await at(0, 2)
        await tap('ENV')
        await tap('PLAY')
        await at(8, 1)
        await seq()
        await title('Frame keys')
        assert.match(await key(2).getAttribute('aria-label'), /Set wave frame/)
        await key(2).click()
        await at(74, 113)
        await at(8, 1)
        await seq()
        await tap('PLAY')
        await at(8, 0)
        await tap('REC')
        await at(7, 1)
        await at(73, -1)
        await seq()
        await key(9).click()
        await at(0, 2)
        await at(1, 5)
        assert.deepEqual(errors, [])
    } catch (e) {
        console.error(
            'Synth keys UI',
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
        'WAV bank and frame selection, note memory, live changes, editor navigation and armed step entry verified in both audio paths.',
    )
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
