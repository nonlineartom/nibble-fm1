// SPDX-License-Identifier: MPL-2.0
const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const root = path.resolve(__dirname, '..')
const out = path.join(root, 'build/browser')
function delayedWave(stereo, lead, trail, stride = 4) {
    const audio = stereo.indexOf('data') + 8
    assert(audio > 8)
    const full = Buffer.alloc(stereo.length + (lead + trail) * stride)
    stereo.copy(full, 0, 0, audio)
    stereo.copy(full, audio + lead * stride, audio)
    full.writeUInt32LE(full.length - 8, 4)
    full.writeUInt32LE(full.length - audio, audio - 4)
    return full
}
;(async () => {
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const p = await browser.newPage({ viewport: { width: 1440, height: 980 } })
    const errors = [],
        network = []
    p.on('pageerror', e => errors.push(String(e)))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) network.push(r.url())
    })
    p.setDefaultTimeout(6000)
    try {
        await p.goto(pathToFileURL(path.join(root, 'release', 'Compare.html')).href)
        await p.click('#local summary')
        await p.selectOption('#target', '1')
        const stereo = fs.readFileSync(path.join(out, 'four.wav'))
        const lead = 97531,
            trail = 1977
        const setFile = buffer =>
            p.setInputFiles('#takefile', { name: 'FM-1 capture.wav', mimeType: 'audio/wav', buffer })
        await setFile(delayedWave(stereo, lead, trail))
        await p.waitForFunction(() => recording !== null)
        assert.equal(await p.locator('#library button').count(), 23)
        const r = await p.evaluate(() => ({
            lag: takes[testIndex].lag,
            score: takes[testIndex].score,
            help: $('help').textContent,
            db: takes[testIndex].db,
        }))
        console.log('Stereo lead, score, dB, detail', r)
        assert.equal(r.lag, lead)
        assert(r.score > 0.99999 && Math.abs(r.db) < 0.01)
        assert(r.help.includes('1.0000 / 1.0000'))
        await p.screenshot({ path: path.join(out, 'recording.png'), fullPage: true })
        await p.click('#play')
        await p.click('#nb')
        await p.waitForFunction(() => gains[1].gain.value > 0.6)
        await p.fill('#shift', String(lead - 4000))
        await p.press('#shift', 'Tab')
        assert.equal(await p.evaluate(() => takes[testIndex].lag), lead - 4000)
        await p.click('#realign')
        assert.equal(await p.inputValue('#shift'), String(lead))
        await p.selectOption('#target', '0')
        assert(await p.evaluate(() => takes[testIndex].score > 0.99 && takes[testIndex].reference === 'LSDj'))
        await p.selectOption('#target', '1')
        await p.setInputFiles('#takefile', path.join(out, 'six.wav'))
        await p.waitForFunction(() => recording?.channels === 6)
        assert(await p.evaluate(() => takes[testIndex].lag === 0 && takes[testIndex].score > 0.99999))
        await setFile(delayedWave(fs.readFileSync(path.join(out, 'six.wav')), lead, trail, 12))
        await p.waitForFunction(wanted => recording?.channels === 6 && takes[testIndex].lag === wanted, lead)
        assert(await p.evaluate(() => takes[testIndex].score > 0.99999))
        console.log('Six-channel padded capture matched', lead, 'samples.')
        const zero = Buffer.from(stereo)
        zero.fill(0, zero.indexOf('data') + 8)
        await setFile(zero)
        await p.waitForFunction(() => $('notice').textContent.includes('silent'))
        await setFile(stereo.subarray(0, 90))
        await p.waitForFunction(() => $('notice').textContent.includes('declared size'))
        assert.equal(await p.evaluate(() => recording.channels), 6)
        // A 48 kHz mono recording must fit in 7.68 s after conversion.
        const mono = await p.evaluate(async () => {
            const [l, r] = decode(takes[0])[0]
            const b = new ArrayBuffer(44 + 368640 * 2),
                v = new DataView(b)
            function label(off, s) {
                for (let i = 0; i < s.length; i++) v.setUint8(off + i, s.charCodeAt(i))
            }
            label(0, 'RIFF')
            label(8, 'WAVEfmt ')
            label(36, 'data')
            for (const [i, n] of [
                [4, b.byteLength - 8],
                [16, 16],
                [24, 48000],
                [28, 96000],
                [40, b.byteLength - 44],
            ])
                v.setUint32(i, n, true)
            for (const [i, n] of [
                [20, 1],
                [22, 1],
                [32, 2],
                [34, 16],
            ])
                v.setUint16(i, n, true)
            for (let i = 0; i < 368640; i++) {
                const j = Math.floor((i * 44100) / 48000)
                v.setInt16(44 + i * 2, (l[j] + r[j]) * 16384, true)
            }
            $('target').value = '0'
            await addFile(new File([b], '48k mono.wav'))
            return [
                recording.rate,
                recording.channels,
                takes[testIndex].score,
                takes[testIndex].samples[1][0].length,
            ]
        })
        assert.deepEqual(mono.slice(0, 2), [48000, 1])
        assert(mono[2] > 0.999 && mono[3] === 338688)
        await p.setViewportSize({ width: 360, height: 760 })
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await p.screenshot({ path: path.join(out, 'recording-phone.png'), fullPage: true })
        await p.click('#remove')
        assert(await p.evaluate(() => !recording && testIndex === 0 && takes.length === 22))
        if (process.argv.includes('--native')) {
            const [cpu] = JSON.parse(fs.readFileSync(path.join(root, 'docs/fm1.json'))).filter(
                t => t.model === 'uc25hq80',
            )
            await p.setViewportSize({ width: 1440, height: 980 })
            await p.selectOption('#target', '1')
            await p.setInputFiles('#takefile', path.join(root, 'build/chips/uc25hq80/device.wav'))
            await p.waitForFunction(() => recording?.channels === 2)
            const native = await p.evaluate(() => ({
                lag: takes[testIndex].lag,
                score: takes[testIndex].score,
                db: takes[testIndex].db,
            }))
            console.log('FM-1 emulator alignment', native)
            assert(Math.abs(native.lag - cpu.simulator_comparison.lag_samples) <= 1)
            assert(native.score > 0.9999)
            await p.screenshot({ path: path.join(out, 'recording-native.png'), fullPage: true })
            await p.click('#remove')
        }
        assert.deepEqual(errors, [])
        assert.deepEqual(network, [])
        console.log(
            'Local WAV comparison passed for a delayed stereo capture, six-channel export and 48 kHz mono.',
        )
    } catch (error) {
        await p.screenshot({ path: path.join(out, 'recording-error.png'), fullPage: true })
        console.log(errors)
        throw error
    } finally {
        await browser.close()
    }
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
