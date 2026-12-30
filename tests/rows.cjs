// SPDX-License-Identifier: MPL-2.0
// Read the measurements shown by the offline page and inspect every downloaded CSV cell.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require('playwright')
const root = path.resolve(__dirname, '..')
const out = path.join(root, 'build/browser')
fs.mkdirSync(out, { recursive: true })
const board = process.argv.includes('--native')
const bench = path.join(root, 'release/Compare.html')
const lanes = ['PU1', 'PU2', 'WAV', 'NOI']
const hex = (v, n = 2) => v.toString(16).toUpperCase().padStart(n, '0')
const report = name => JSON.parse(fs.readFileSync(path.join(root, 'docs', name + '.json')))
async function csv(page, chip, ref) {
    const done = page.waitForEvent('download')
    await page.click('#getrows')
    const file = await done
    assert.equal(file.suggestedFilename(), 'Bit-Test-' + chip + '-notes.csv')
    const lines = fs
        .readFileSync(await file.path(), 'utf8')
        .trim()
        .split(/\r?\n/)
    assert.equal(lines.length, 105)
    assert.equal(lines[0].split(',').length, 14)
    let at = 1
    for (const [i, row] of ref.entries())
        for (const [ch, c] of row.cells.entries()) {
            if (!c.note) continue
            const word = n => (ch === 3 ? hex(n) : hex(2048 - n, 3))
            const cells = lines[at++].split(',')
            const diff = c.scheduled_start - c.tracker_start
            assert.deepEqual(
                cells,
                [
                    chip,
                    hex(i),
                    lanes[ch],
                    hex(c.phrase),
                    c.note,
                    hex(c.instrument),
                    c.command,
                    row.grid,
                    word(c.tracker_value),
                    word(c.nibble_value),
                    c.tracker_start,
                    c.scheduled_start,
                    diff,
                    c.writes,
                ].map(String),
            )
            assert.equal(cells[8], cells[9])
        }
    assert.equal(at, 105)
}
async function run() {
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const p = await browser.newPage({ viewport: { width: 1440, height: 1080 } })
    const issues = []
    p.on('pageerror', e => issues.push(String(e)))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) issues.push(r.url())
    })
    const state = () =>
        p.evaluate(() => [exercise().profile, rowAt(position()), repeatFrom, stem, !!channels[0].length, ab])
    const shot = name => p.locator('.viewer').screenshot({ path: path.join(out, name + '.png') })
    try {
        await p.goto(pathToFileURL(bench).href)
        await p.click('#rowbox summary')
        assert.deepEqual(await state(), ['DMG-B', 0, -1, 0, true, 0])
        await p.click('#rowkeys button:nth-child(3)')
        await p.click('#repeat16')
        await p.click('#rowdata tbody tr:nth-child(2) button')
        assert.deepEqual(await state(), ['DMG-B', 2, 0, 2, true, 0])
        assert((await p.innerText('#rowdata')).includes('C35'))
        await p.keyboard.press('b')
        assert.equal((await state())[5], 1)
        await p.keyboard.press('a')
        assert.equal((await state())[5], 0)
        await shot('rows')
        await p.click('#rowdata tbody tr:nth-child(2) button')
        assert.equal((await state())[3], 0)
        for (const [name, chip, btn] of [
            ['dmg', 'DMG-B', 'onmono'],
            ['cgb', 'CGB-E', 'oncolor'],
        ]) {
            const m = report('mix-' + name)
            await p.click('#' + btn)
            assert.deepEqual(await state(), [chip, 2, 0, 0, true, 0])
            assert.deepEqual(await p.evaluate(() => exercise().rows), m.event_log.rows)
            assert.equal(
                (await p.textContent('#score')).trim(),
                Math.min(...m.row_rms_correlation_lr).toFixed(5),
            )
            assert.equal(await p.locator('#rowdata tbody tr').count(), 4)
            await csv(p, chip, m.event_log.rows)
            for (const [i, k] of lanes.entries()) {
                await p
                    .locator('#stems button')
                    .nth(i + 1)
                    .click()
                assert.equal(await p.evaluate(() => currentTake().stem), k)
                assert.equal(
                    await p.evaluate(() => currentTake().raw),
                    m.voices.tracks[k].waveform_correlation,
                )
            }
            if (board) {
                await p.click('#device')
                const a = report('native')
                const n = name === 'dmg' ? a : a.color
                const score = n.lsdj_to_fm1
                const info = await p.evaluate(() => [
                    currentTake().board,
                    currentTake().package,
                    currentTake().raw,
                    currentTake().score,
                    position(),
                ])
                assert.deepEqual(info.slice(0, 4), [
                    true,
                    n.package_sha256,
                    score.raw_waveform_correlation,
                    Math.min(...score.rms_correlation_by_row),
                ])
                assert(Math.abs(info[4] - m.event_log.rows[2].grid / 44100) < 0.0001)
            }
            await p.click('#stems button:first-child')
        }
        await p.click('#blocks button:nth-child(3)')
        assert.deepEqual(await state(), ['CGB-E', 32, 32, 0, true, 0])
        await p.evaluate(() => seek((timeOfRow(48) - 0.04) / length))
        await p.click('#play')
        await p.waitForFunction(
            () => sources.length === 2 && rowAt(position()) >= 32 && rowAt(position()) < 43,
        )
        const loop = await p.evaluate(() => ({
            ends: [timeOfRow(32), timeOfRow(48)],
            live: sources.map(x => [x.loopStart, x.loopEnd, x.loop]),
        }))
        for (const values of loop.live) assert.deepEqual(values, [...loop.ends, true])
        await p.click('#nb')
        await p.click('#onmono')
        assert.equal((await state())[5], 1)
        await p.waitForFunction(() => sources.length === 2)
        await p.click('#play')
        const stopped = await p.evaluate(() => position())
        await p.click('#oncolor')
        assert.equal(await p.evaluate(() => position()), stopped)
        await p.click('#frequency')
        await p.check('#match')
        await p.click('#blind')
        await p.waitForFunction(() => heard)
        await p.click('#onmono')
        assert.equal(await p.evaluate(() => blind), false)
        await p.click('#play')
        await p.uncheck('#loop')
        assert.equal((await state())[2], -1)
        await p.click('#timeview')
        await p.click('#blocks button:nth-child(4)')
        await p.click('#rowkeys button:last-child')
        assert.equal((await state())[1], 63)
        await p.click('#repeat16')
        await p.click('#rowbox summary')
        await p.waitForFunction(() => repeatFrom === -1)
        await p.click('#library button:nth-child(3)')
        assert(await p.isHidden('#revision'))
        assert(await p.isHidden('#rowbox'))
        await p.click('#library button:first-child')
        await p.click('#rowbox summary')
        await p.click('#oncolor')
        await p.click('#blocks button:nth-child(2)')
        await p.click('#repeat16')
        assert.deepEqual(await state(), ['CGB-E', 16, 16, 0, true, 0])
        for (const w of [412, 360, 320]) {
            await p.setViewportSize({ width: w, height: 820 })
            assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth))
            const box = await p.locator('#rowdata').boundingBox()
            assert(box.x + box.width <= w)
            if (w === 360) await shot('rows-phone')
        }
        await p.setViewportSize({ width: 1120, height: 850 })
        await p.click('#local summary')
        await p.selectOption('#target', '3')
        await p.setInputFiles('#takefile', path.join(out, 'color.wav'))
        await p.waitForFunction(() => recording?.channels === 2 && currentTake().local)
        const measure = () =>
            p.evaluate(() => {
                const { lag, score, db, reference } = currentTake()
                return { lag, score, db, reference }
            })
        const own = await measure()
        assert.equal(own.reference, 'Nibble CGB')
        assert.equal(own.lag, 0)
        assert(own.score > 0.99999 && Math.abs(own.db) < 0.0001)
        await p.selectOption('#target', '2')
        const other = await measure(),
            m = report('mix-cgb')
        assert.equal(other.reference, 'LSDj CGB')
        assert.equal(other.lag, 0)
        assert(Math.abs(other.score - Math.min(...m.row_rms_correlation_lr)) < 0.0001)
        assert(Math.abs(other.db - (m.level_difference_db_lr[0] + m.level_difference_db_lr[1]) / 2) < 0.0001)
        await p.click('#remove')
        assert(await p.isVisible('#revision'))
        assert.deepEqual(issues, [])
        console.log('Checked 208 note timings, both models, all solos, CSV, loop and blind playback.', {
            board,
        })
    } finally {
        if (issues.length) console.error(issues)
        await browser.close()
    }
}
run().catch(e => {
    console.error(e)
    process.exitCode = 1
})
