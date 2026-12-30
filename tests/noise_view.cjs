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
        await turn(1, 3)
        await at(2, 3)
        await tap('ENV')
        await at(0, 3)
        await title('Noise instrument')
        await seq()
        await title('Noise pairs')
        await at(53, 48)
        for (const [id, label] of [
            [0, '15-bit noise 30 · NR43 17'],
            [2, '7-bit noise D3 · NR43 1F'],
            [26, '7-bit noise C5 · NR43 38'],
        ])
            assert.ok((await key(id).getAttribute('aria-label')).includes(label))
        assert.equal(await key(26).locator('span').innerText(), '16')
        await key(2).click()
        await at(54, 109)
        await at(16, 0)
        await p.waitForFunction(() => current.description.includes('NR43 1F white key 2'))
        if (!fallback) await p.screenshot({ path: path.join(dir, 'noise-pairs-view.png'), fullPage: true })
        await tap('OCT+')
        await at(53, 52)
        await at(14, 0)
        await key(26).click()
        await at(54, 120)
        assert.ok((await key(26).getAttribute('aria-label')).includes('7-bit noise C8 · NR43 08'))
        await tap('OCT-')
        await at(53, 48)
        await turn(0, -1)
        await at(53, 47)
        await turn(0, 1)
        await at(53, 48)
        await key(2).click()
        await at(54, 109)
        await seq()
        await title('Noise instrument')
        assert.equal(await key(26).locator('span').innerText(), 'F')
        assert.doesNotMatch(await key(2).getAttribute('aria-label'), /NR43/)
        await tap('EDIT')
        await at(0, 2)
        await seq()
        await key(2).click()
        await at(1, 1)
        await at(16, 1)
        await seq()
        await tap('ENV')
        await tap('PLAY')
        await at(8, 1)
        await seq()
        await title('Noise pairs')
        assert.match(await key(2).getAttribute('aria-label'), /Select 7-bit/)
        await key(4).click()
        await at(54, 50)
        await at(8, 1)
        await seq()
        await tap('PLAY')
        await at(8, 0)
        await tap('REC')
        await at(7, 1)
        await at(53, -1)
        await seq()
        await key(9).click()
        await at(0, 2)
        await at(1, 5)
        assert.deepEqual(errors, [])
    } catch (e) {
        console.error(
            'Noise pairs UI',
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
        'Noise pair labels, octave banks, pitch scrolling, stamping, live selection and the recording grid verified in both audio paths.',
    )
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
