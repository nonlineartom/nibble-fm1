// SPDX-License-Identifier: MPL-2.0
const { chromium } = require('playwright')
const path = require('node:path')
const assert = require('node:assert/strict')
const { pathToFileURL } = require('node:url')
const root = path.join(__dirname, '..'),
    target = path.join(root, 'build/browser')
async function verify() {
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const p = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
    const errors = [],
        network = []
    p.on('pageerror', e => errors.push(String(e)))
    p.on('request', q => {
        if (/^https?:/.test(q.url())) network.push(q.url())
    })
    try {
        await p.goto(pathToFileURL(path.join(root, 'release/Compare.html')).href)
        await p.evaluate(() => document.fonts.ready)
        const result = await p.evaluate(() => {
            const test = Float32Array.from(
                { length: 2048 },
                (_, i) => 0.5 * Math.sin((2 * Math.PI * 97 * i) / 1024),
            )
            const fft = transform(test, 1024)
            let peak = 1
            for (let i = 2; i <= 512; i++) if (fft[i] > fft[peak]) peak = i
            return [peak, fft[peak]]
        })
        assert.equal(result[0], 97)
        assert(Math.abs(result[1] + 6.0206) < 0.001)
        await p.click('#frequency')
        await p.click('#right')
        assert.equal(await p.getAttribute('#right', 'aria-pressed'), 'true')
        assert(await p.evaluate(() => frequencyView && displayChannel === 1))
        await p.locator('#library button').nth(10).click()
        assert(await p.evaluate(() => frequencyView && displayChannel === 0 && $('channelpair').hidden))
        assert.equal(await p.textContent('#lag'), '169')
        assert.equal(await p.textContent('#name'), 'Wave morph')
        await p.evaluate(() => seek(0.189))
        await p.locator('#view').hover({ position: { x: 300, y: 100 } })
        assert(await p.evaluate(() => hoverBin > 1))
        await p.screenshot({ path: path.join(target, 'spectrum.png'), fullPage: true })
        await p.click('#blind')
        await p.waitForFunction(() => blind && heard && ab === 2)
        // In both views an identical position must render the same plot for X
        // regardless of the choice. Compare the complete pixels, not just the labels.
        for (const freq of [true, false]) {
            assert(
                await p.evaluate(freq => {
                    pause()
                    setView(freq)
                    const before = canvas.toDataURL(),
                        s = secret
                    secret = 1 - s
                    draw()
                    const equal = canvas.toDataURL() === before
                    secret = s
                    return (
                        equal &&
                        $('unknown').getAttribute('aria-pressed') === 'true' &&
                        $('ref').getAttribute('aria-pressed') === 'false' &&
                        $('nb').getAttribute('aria-pressed') === 'false'
                    )
                }, freq),
            )
        }
        await p.click('#unknown')
        await p.waitForFunction(() => sources.length && gains[secret].gain.value > 0.6)
        await p.keyboard.press('a')
        await p.waitForFunction(() => gains[0].gain.value > 0.6 && gains[1].gain.value === 0)
        await p.keyboard.press('b')
        await p.waitForFunction(() => gains[1].gain.value > 0.6 && gains[0].gain.value === 0)
        await p.keyboard.press('x')
        for (let i = 0; i < 8; i++) {
            await p.waitForFunction(
                () =>
                    heard &&
                    !answered &&
                    ab === 2 &&
                    gains[secret].gain.value > 0.6 &&
                    gains[1 - secret].gain.value === 0,
            )
            const choice = await p.evaluate(() => secret)
            assert(choice === 0 || choice === 1)
            await p.click((choice ^ (i % 2)) === 0 ? '#answerA' : '#answerB')
            assert.deepEqual(
                await p.evaluate(() => {
                    guess(1)
                    return [trials, correct]
                }),
                [i + 1, Math.ceil((i + 1) / 2)],
            )
            if (i === 3) {
                await p.setViewportSize({ width: 360, height: 776 })
                assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
                await p.screenshot({ path: path.join(target, 'trial-phone.png'), fullPage: true })
            }
            await p.click('#next')
        }
        await p.waitForFunction(() => heard && trials === 0 && correct === 0)
        await p.keyboard.press('ArrowLeft')
        assert(await p.evaluate(() => !blind && ab !== 2 && $('trial').hidden))
        assert.deepEqual(errors, [])
        assert.deepEqual(network, [])
        console.log(
            'Verified FFT bin and level, stereo view, hidden-source playback, equal plots, all 8 trials, score reset and narrow layout.',
        )
    } finally {
        await browser.close()
    }
}
verify().catch(e => {
    console.error(e)
    process.exitCode = 1
})
