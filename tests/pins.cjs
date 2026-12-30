// SPDX-License-Identifier: MPL-2.0
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const root = path.resolve(__dirname, '..')
const out = path.join(root, 'build/browser')
const source = path.join(root, process.argv.includes('--preview') ? 'build/gates' : 'release', 'Compare.html')
const results = JSON.parse(fs.readFileSync(path.join(root, 'docs/gates.json')))
const probes = JSON.parse(fs.readFileSync(path.join(root, 'tests/gates/dmg.json'))).traces
const checks = results.tests
async function measure(p, r) {
    assert(await p.locator('#pinbox').isVisible())
    if (!(await p.locator('#pinbox').evaluate(b => b.open))) await p.click('#pinbox summary')
    await p.waitForFunction(() => $('pina').hasAttribute('d'))
    assert(await p.locator('#pinlines').isVisible())
    const attrs = await p.locator('#pinlines path').evaluateAll(nodes => nodes.map(n => n.getAttribute('d')))
    assert(attrs.every(x => x && !/NaN|undefined|Infinity/.test(x)))
    const slider = p.locator('#pinseek')
    assert.equal(await slider.getAttribute('max'), String(r.transitions - 1))
    await p.click('#pinworst')
    assert.equal(+(await slider.inputValue()), r.worst_index)
    assert(Math.abs(Math.abs(parseFloat(await p.textContent('#pindiff'))) - r.worst_us) < 0.000052)
    assert.equal(await p.textContent('#pinspan'), '8 clocks · 1.907 µs')
    const edge = async id => Number((await p.getAttribute(id, 'd')).match(/H([.\d]+)V/)[1])
    assert.equal(await edge('#pina'), 400)
    const expected = 400 + (parseFloat(await p.textContent('#pindiff')) * 4194304) / 10000
    assert(Math.abs((await edge('#pinb')) - expected) < 0.022)
    await p.click('#pinzoom')
    assert.equal(await p.getAttribute('#pinzoom', 'aria-pressed'), 'false')
    const download = p.waitForEvent('download')
    await p.click('#getpins')
    const file = await download
    assert.equal(file.suggestedFilename(), `DMG-B-${r.name.replaceAll(' ', '-')}-levels.csv`)
    const rows = fs
        .readFileSync(await file.path(), 'utf8')
        .trim()
        .split(/\r?\n/)
    assert(rows.shift().includes('4194304Hz,nibble_ticks_1411200Hz'))
    assert.equal(rows.length, r.transitions)
    const codes = Buffer.from(probes[r.name].u16_delta_u8_level, 'base64')
    let time = 0,
        last = -1,
        peak = 0
    for (let i = 0; i < rows.length; i++) {
        const [num, dmg, nb, u, v, delta] = rows[i].split(',').map(Number)
        time += codes.readUInt16LE(3 * i)
        assert.equal(dmg, time)
        assert.equal(u, codes[3 * i + 2])
        assert.equal(num, i + 1)
        assert.equal(u, v)
        assert(nb > last)
        assert(Math.abs(delta - 1e6 * (nb / 1411200 - dmg / 4194304)) < 0.000000052)
        peak = Math.max(peak, Math.abs(delta))
        last = nb
    }
    assert.equal(peak, r.worst_us)
    await slider.press('Home')
    assert(await p.locator('#pinprev').isDisabled())
    await slider.press('ArrowRight')
    assert.equal(await slider.inputValue(), '1')
    await p.click('#pinprev')
    assert.equal(await slider.inputValue(), '0')
    await p.click('#pinnext')
    assert.equal(await slider.inputValue(), '1')
    await slider.press('End')
    assert(await p.locator('#pinnext').isDisabled())
    await p.click('#pinlines', { position: { x: 25, y: 40 } })
    assert(+(await slider.inputValue()) < r.transitions - 1)
    await p.click('#pinworst')
}
;(async () => {
    fs.mkdirSync(out, { recursive: true })
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const p = await browser.newPage({ viewport: { width: 1360, height: 1010 } })
    const errors = []
    p.on('pageerror', e => errors.push(String(e)))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) errors.push(r.url())
    })
    p.setDefaultTimeout(5600)
    try {
        await p.goto(pathToFileURL(source).href)
        const lib = p.locator('#library button')
        const modes = p.locator('#path button')
        const box = p.locator('#pinbox')
        assert(await box.isHidden())
        let total = 0
        for (let i = 0; i < 7; i++) {
            await lib.nth(i + 1).click()
            await modes.nth(0).click()
            assert.equal(await p.textContent('#name'), checks[i].name)
            assert(await p.locator('#pinpair').isHidden())
            await measure(p, checks[i])
            total += checks[i].transitions
            const index = await p.inputValue('#pinseek')
            await modes.nth(1).click()
            assert(await box.isVisible())
            assert.equal(await p.inputValue('#pinseek'), index)
            if (i === 3 || i === 6) {
                await box.scrollIntoViewIfNeeded()
                await p.waitForTimeout(80)
                if (i === 6) await box.screenshot({ path: path.join(out, 'pins-edge.png') })
                await p.click('#pinzoom')
                await box.screenshot({ path: path.join(out, i === 3 ? 'pins.png' : 'pins-noise.png') })
            }
            for (const j of [2, 3]) {
                await modes.nth(j).click()
                assert(await box.isHidden())
            }
        }
        await lib.nth(8).click()
        assert(await box.isHidden())
        await lib.nth(17).click()
        await measure(p, checks[7])
        total += checks[7].transitions
        const shape = p.locator('#pinpair button').nth(1)
        await shape.click()
        assert.equal(await shape.getAttribute('aria-pressed'), 'true')
        await measure(p, checks[8])
        total += checks[8].transitions
        assert.equal(total, results.total)
        await p.locator('#pinseek').fill('106')
        await p.locator('#play').click()
        await p.waitForFunction(() => sources.length === 2 && position() > 0.05)
        await p.click('#nb')
        await p.click('#pinworst')
        assert(await p.evaluate(() => sources.length === 2 && ab === 1))
        await p.click('#play')
        await box.scrollIntoViewIfNeeded()
        await p.waitForTimeout(80)
        await p.click('#pinzoom')
        await p.screenshot({ path: path.join(out, 'pins-keys.png') })
        for (const width of [768, 375, 320]) {
            await p.setViewportSize({ width, height: 860 })
            await p.waitForTimeout(80)
            assert(
                await p.evaluate(
                    () =>
                        document.documentElement.scrollWidth <= innerWidth + 1 &&
                        $('pinbox').scrollWidth <= $('pinbox').clientWidth + 1,
                ),
                String(width),
            )
            if (width === 375) await box.screenshot({ path: path.join(out, 'pins-phone.png') })
        }
        await p.locator('#retrigger button').nth(1).click()
        assert(await box.isHidden())
        await lib.first().click()
        assert(await box.isHidden())
        assert.deepEqual(errors, [])
        console.log(
            total,
            'DMG transitions and CSV values checked, including two wave frames. Desktop, phone, seeking, playback, model and keyboard controls passed.',
        )
    } catch (error) {
        console.error(errors)
        await p.screenshot({ path: path.join(out, 'pins-failure.png') })
        throw error
    } finally {
        await browser.close()
    }
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
