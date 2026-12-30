// SPDX-License-Identifier: MPL-2.0
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require('playwright')
const root = path.resolve(__dirname, '..')
const out = path.join(root, 'build/browser')
fs.mkdirSync(out, { recursive: true })
const page = path.join(root, 'release/Compare.html')
const tests = JSON.parse(fs.readFileSync(page, 'utf8').split('const takes=')[1].split(',hardware=')[0])
const spacing = (44100 * 96 * 70224) / 4194304
function wave({
    channels = 1,
    rate = 44100,
    drift = 1,
    delay = 35100,
    padding = 46000,
    silent = -1,
    skip = -1,
    cut = 0,
    model = 0,
    dc = 0,
    noise = 0,
} = {}) {
    const source = tests.slice(1, 8).map(t => Buffer.from(t.alternates[model ? 2 : 0].data[0], 'base64'))
    const n = Math.round(((delay + (6.75 * spacing) / drift + padding - cut) * rate) / 44100)
    const pcm = Buffer.alloc(44 + n * 2 * channels)
    pcm.write('RIFF')
    pcm.writeUInt32LE(pcm.length - 8, 4)
    pcm.write('WAVEfmt ', 8)
    pcm.writeUInt32LE(16, 16)
    pcm.writeUInt16LE(1, 20)
    pcm.writeUInt16LE(channels, 22)
    pcm.writeUInt32LE(rate, 24)
    pcm.writeUInt32LE(rate * 2 * channels, 28)
    pcm.writeUInt16LE(2 * channels, 32)
    pcm.writeUInt16LE(16, 34)
    pcm.write('data', 36)
    pcm.writeUInt32LE(pcm.length - 44, 40)
    let seed = 2026
    for (let i = 0; i < n; i++) {
        const at = ((i * 44100) / rate - delay) * drift,
            slot = Math.floor(at / spacing),
            here = at - slot * spacing
        const active = slot >= 0 && slot < 7 && slot !== skip && here < spacing * 0.75
        const v = active ? source[slot].readInt16LE(2 * (Math.floor(here) % 44100)) : 0
        for (let c = 0; c < channels; c++) {
            seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
            const value = c === silent ? 0 : dc + v * (c ? 0.25 : 0.5) + noise * (seed / 4294967296 - 0.5)
            pcm.writeInt16LE(Math.round(value), 44 + 2 * (channels * i + c))
        }
    }
    return pcm
}
;(async () => {
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const p = await browser.newPage({ viewport: { width: 1440, height: 1080 } })
    const issues = []
    p.setDefaultTimeout(8000)
    p.on('pageerror', e => issues.push(String(e)))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) issues.push(r.url())
    })
    try {
        await p.goto(pathToFileURL(page).href)
        await p.click('#local summary')
        await p.selectOption('#rec-kind', 'chip')
        assert(await p.locator('#chip-hint').isVisible())
        assert(await p.locator('#target').isHidden())
        let revision = 0
        const load = async (buffer, ok = true) => {
            const id = ++revision
            await p.setInputFiles('#takefile', { name: `test-${id}.wav`, mimeType: 'audio/wav', buffer })
            if (ok) await p.waitForFunction(name => recording?.name === name, `test-${id}.wav`)
            else await p.waitForFunction(() => !/Reading local/.test($('notice').textContent))
        }
        const data = () =>
            p.evaluate(() =>
                recording.check.rows.map(({ score, hz, cents, db, lag }) => ({ score, hz, cents, db, lag })),
            )
        const upload = wave({ channels: 2, model: 0 })
        await load(upload)
        await p.selectOption('#chipref', '1')
        const rows = await data()
        assert.equal(rows.length, 7)
        rows.forEach((r, i) => {
            assert(r.score > 0.995 && Math.abs(r.db + 6.0206) < 0.05, JSON.stringify(r))
            assert(Math.abs(r.lag - 35100 - spacing * i) < 220)
            if (i < 4) assert(Math.abs(r.cents) < 0.01)
            else assert.equal(r.hz, null)
        })
        assert.equal(await p.locator('#library button').count(), 23)
        await p.click('#play')
        await p.click('#nb')
        await p.locator('#chiprows button').nth(4).click()
        await p.waitForFunction(() => sources.length === 2 && ab === 1 && currentTake().name === 'Long noise')
        await p.click('#play')
        await p.selectOption('#chipchannel', '1')
        assert((await data()).every(r => Math.abs(r.db + 12.0412) < 0.05))
        await p.fill('#shift', String(rows[4].lag + 75))
        await p.locator('#shift').press('Enter')
        await p.waitForFunction(start => currentTake().lag === start, rows[4].lag + 75)
        await p.click('#realign')
        assert(Math.abs((await data())[4].lag - rows[4].lag) <= 1)
        for (let k = 0; k < 6; k++) {
            await p.selectOption('#chipref', String(k))
            assert.equal(await p.textContent('#alabel'), 'A   ' + ['Nibble', 'Chip', 'LSDj'][k % 3])
            assert((await data()).every(r => r.score > 0.92))
        }
        const [file] = await Promise.all([p.waitForEvent('download'), p.click('#chipcsv')])
        assert.equal(file.suggestedFilename(), 'Chip-Check.csv')
        const csv = fs
            .readFileSync(await file.path(), 'utf8')
            .trim()
            .split('\r\n')
        assert.equal(csv.length, 8)
        assert(csv.slice(1).every(r => r.split(',').length === 12 && r.includes('LSDj CGB,2,44100')))
        await p.selectOption('#chipref', '0')
        await load(
            wave({
                channels: 2,
                silent: 0,
                model: 1,
                rate: 48000,
                delay: 71630,
                drift: 1.005,
                dc: 1600,
                noise: 32,
            }),
        )
        assert.equal(await p.inputValue('#chipchannel'), '1')
        assert(await p.locator('#chipchannel').isDisabled())
        const shifted = await data()
        shifted.forEach((r, i) => {
            if (i < 4) assert(Math.abs(r.cents - 1200 * Math.log2(1.005)) < 0.15, JSON.stringify(r))
            assert(Math.abs(r.lag - (71630 + (i * spacing) / 1.005)) < 220)
        })
        await p.evaluate(() => window.scrollTo(0, 0))
        await p.mouse.move(3, 3)
        await p.screenshot({ path: path.join(out, 'chipfile.png'), fullPage: true, animations: 'disabled' })
        await p.setViewportSize({ width: 360, height: 812 })
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await load(wave({ delay: 0, padding: 0, drift: 0.988 }))
        assert(await p.locator('#chipchannel').isDisabled())
        assert(Math.abs((await data())[0].cents - 1200 * Math.log2(0.988)) < 0.15)
        await load(wave({ cut: 147000 }), false)
        assert.match(await p.textContent('#notice'), /11 seconds/)
        await load(wave({ skip: 5 }), false)
        assert.match(await p.textContent('#notice'), /Check|signal|test/)
        assert.equal(await p.locator('#chiprows button').count(), 7)
        await p.click('#remove')
        assert(await p.locator('#chipmeasure').isHidden())
        assert.equal(await p.locator('#library button').count(), 22)
        if (process.argv.includes('--raw')) {
            for (const [k, m] of ['dmg', 'cgb'].entries()) {
                await load(fs.readFileSync(path.join(root, `build/chipcheck/${m}-raw.wav`)))
                await p.selectOption('#chipref', String(k ? 4 : 1))
                assert((await data()).every(r => r.score > 0.998 && Math.abs(r.db) < 0.05))
            }
        }
        if (process.argv.includes('--native')) {
            for (const flash of ['p25q80', 'uc25hq80']) {
                for (const [k, m] of ['dmg', 'cgb'].entries()) {
                    await load(fs.readFileSync(path.join(root, `build/usb/${flash}/check-${m}.wav`)))
                    await p.selectOption('#chipref', String(k ? 3 : 0))
                    for (const [i, r] of (await data()).entries()) {
                        assert(r.score > 0.997 && Math.abs(r.db) < 0.09, JSON.stringify(r))
                        if (i < 4) assert(Math.abs(r.cents) < 0.01)
                    }
                }
            }
            console.log(
                'Native USB recordings from both simulated flash parts and both chip profiles passed.',
            )
        }
        await p.selectOption('#rec-kind', 'song')
        assert(await p.locator('#target').isVisible())
        assert(await p.evaluate(() => !recording))
        assert.deepEqual(issues, [])
        console.log(
            'Verified all 7 readings, six references, manipulated clocks, channel gains, mono, invalid files, offsets, CSV, playback, and narrow layout.',
        )
    } finally {
        if (issues.length) console.error(issues)
        await browser.close()
    }
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
