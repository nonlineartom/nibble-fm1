// SPDX-License-Identifier: MPL-2.0
const { chromium } = require('playwright')
const path = require('node:path'),
    fs = require('node:fs'),
    assert = require('node:assert/strict')
const { pathToFileURL } = require('node:url')
const root = path.resolve(__dirname, '..')
const out = path.join(root, 'build/browser')
fs.mkdirSync(out, { recursive: true })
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
    try {
        await p.goto(pathToFileURL(path.join(root, process.env.NIBBLE_BENCH || 'release/Compare.html')).href)
        await p.evaluate(() => document.fonts.ready)
        assert.equal(await p.locator('#library button').count(), 22)
        await p.screenshot({ path: path.join(out, 'compare.png'), fullPage: true })
        await p.click('#play')
        await p.waitForFunction(() => audio.state === 'running' && position() > 0.16)
        await p.keyboard.press('b')
        await p.waitForFunction(() => gains[1].gain.value > 0.6 && gains[0].gain.value === 0)
        assert.equal(await p.getAttribute('#nb', 'aria-pressed'), 'true')
        for (const [i, voice] of ['PU1', 'PU2', 'WAV', 'NOI'].entries()) {
            const prior = await p.evaluate(() => position())
            const button = p.locator('#stems button').nth(i + 1)
            await button.click()
            await p.waitForFunction(() => sources.length === 2 && gains[1].gain.value > 0.6)
            const state = await p.evaluate(() => [
                position(),
                currentTake().stem,
                channels[1].length,
                length,
                ab,
                $('channelpair').hidden,
                channels.every(([a]) => a.some(v => Math.abs(v) > 0.03)),
            ])
            assert(state[0] >= prior && state[0] < prior + 1)
            assert.deepEqual(state.slice(1), [voice, 1, 7.68, 1, true, true])
            assert.equal(await button.getAttribute('aria-pressed'), 'true')
        }
        await p.screenshot({ path: path.join(out, 'solo.png'), fullPage: true })
        await p.locator('#stems button').first().click()
        assert.equal(await p.evaluate(() => channels[1].length), 2)
        if (await p.isVisible('#device')) {
            const prior = await p.evaluate(() => position())
            await p.click('#device')
            const stats = await p.evaluate(() => [
                position(),
                currentTake().package,
                currentTake().trim,
                currentTake().db,
                length,
                $('nb').textContent,
                channels[1].length,
                $('channelpair').hidden,
            ])
            const report = JSON.parse(fs.readFileSync(path.join(root, 'docs/native.json')))
            assert(stats[0] >= prior && stats[0] < prior + 1)
            assert.equal(stats[1], report.package_sha256)
            assert(stats[2][0] > 0.67 && stats[2][0] < 0.7 && stats[2][1] === 1)
            // A timing change can affect the mix against LSDj. The volume
            // setting in the CPU capture is independent of that comparison.
            const difference = report.lsdj_to_fm1.relative_db
            assert(Math.abs(stats[3] - (difference[0] + difference[1]) / 2) < 1e-6)
            assert(report.host_to_fm1.relative_db.every(db => Math.abs(db + 3.24845) < 0.001))
            const measured = await p.evaluate(() => {
                const rms = a => {
                    const mean = a.reduce((s, v) => s + v, 0) / a.length
                    return Math.sqrt(a.reduce((s, v) => s + (v - mean) ** 2, 0) / a.length)
                }
                return channels[0].map((v, c) => 20 * Math.log10(rms(channels[1][c]) / rms(v)))
            })
            assert(measured.every((db, i) => Math.abs(db - difference[i]) < 0.00001))
            assert.deepEqual(stats.slice(4), [7.68, 'BFM-1 sim', 2, false])
            await p.check('#match')
            await p.click('#ref')
            await p.waitForFunction(() => Math.abs(gains[0].gain.value - 0.68 * currentTake().trim[0]) < 1e-6)
            const levels = await p.evaluate(() =>
                channels.map((pair, i) => {
                    const sum = pair.reduce((s, a) => a.reduce((n, v) => n + v * v, s), 0)
                    return sum * currentTake().trim[i] ** 2
                }),
            )
            assert(Math.abs(levels[0] / levels[1] - 1) < 1e-7)
            await p.screenshot({
                path: path.join(out, 'board-audio.png'),
                fullPage: true,
                animations: 'disabled',
            })
            await p.click('#blind')
            await p.click('#unknown')
            await p.waitForFunction(
                () =>
                    Math.abs(gains[secret].gain.value - 0.68 * currentTake().trim[secret]) < 1e-6 &&
                    gains[1 - secret].gain.value === 0,
            )
            await p.click('#blind')
            await p.click('#ref')
            await p.uncheck('#match')
            await p.waitForFunction(() => Math.abs(gains[0].gain.value - 0.68) < 1e-6)
            await p.locator('#stems button').first().click()
            console.log('Verified compiled FM-1 pair and level matching in direct and blind modes.')
        } else {
            assert(!process.argv.includes('--require-board'), 'Missing FM-1 bench recording')
        }
        await p.click('#ref')
        await p.keyboard.press('Space')
        assert.equal(await p.getAttribute('#play', 'aria-label'), 'Play')
        for (let i = 1; i < 19; i++) {
            await p.locator('#library button').nth(i).click()
            assert.equal(await p.evaluate(() => length), 1)
            assert(await p.evaluate(() => channels.every(pair => pair[0].some(n => Math.abs(n) > 0.05))))
            assert.equal(await p.locator('#path').isVisible(), i <= 7)
            if (i <= 7) {
                await p.evaluate(() => seek(0.45))
                for (const [v, expected] of [
                    ['tracker', 'DMG-B'],
                    ['direct', 'DMG-B'],
                    ['tracker', 'CGB-E'],
                    ['direct', 'CGB-E'],
                ].entries()) {
                    const b = p.locator('#path button').nth(v)
                    await b.click()
                    assert.equal(await b.getAttribute('aria-pressed'), 'true')
                    const values = await p.evaluate(() => {
                        const t = currentTake()
                        const alt = [takes[testIndex], ...takes[testIndex].alternates]
                        const other = alt[variantIndex ^ 1]
                        return [
                            t.source,
                            t.profile,
                            t.score > 0.97,
                            t.control > 0.99,
                            t.data[0] !== other.data[0],
                            t.data[1] === other.data[1],
                            channels.every(s => s[0].length === 44100),
                            Math.abs(position() - 0.45) < 1e-5,
                            $('help').textContent.includes(t.raw.toFixed(5)),
                        ]
                    })
                    assert.deepEqual(values, [...expected, true, true, true, true, true, true, true])
                }
                if (i === 4) {
                    await p.mouse.move(1, 1)
                    await p.screenshot({
                        path: path.join(out, 'direct.png'),
                        fullPage: true,
                        animations: 'disabled',
                    })
                    await p.click('#blind')
                    await p.click('#unknown')
                    await p.waitForFunction(() => sources.length === 2)
                    await p.locator('#path button').nth(1).click()
                    assert(
                        await p.evaluate(
                            () => !blind && sources.length === 2 && currentTake().profile === 'DMG-B',
                        ),
                    )
                    await p.click('#play')
                }
                if (i === 7) await p.locator('#path button').first().click()
            }
            assert.equal(await p.locator('#retrigger').isVisible(), i >= 14 && i <= 17)
            if (i >= 14 && i < 17) {
                const tests = [
                    [90, 90, 134, 134],
                    [215, 215, 143, 143],
                    [717, 358, 358, 358],
                ][i - 14]
                const selector = p.locator('#retrigger button')
                await p.evaluate(() => seek(0.28))
                for (let k = 0; k < 2; ++k) {
                    await selector.nth(k).click()
                    const state = await p.evaluate(() => {
                        const t = currentTake(),
                            base = takes[testIndex]
                        return [
                            ...t.peak,
                            t.data[0] === base.data[0],
                            t.data[1] === base.data[1],
                            position(),
                            $('lag').textContent,
                            $('help').textContent.includes(t.profile),
                        ]
                    })
                    const values = tests.slice(2 * k, 2 * k + 2)
                    assert.deepEqual(state, [
                        ...values,
                        k === 0,
                        k === 0 || i === 16,
                        0.28,
                        values.join(' / ') + ' Hz',
                        true,
                    ])
                }
                if (i === 16) {
                    await selector.first().click()
                    await p.mouse.move(2, 2)
                    await p.waitForTimeout(160)
                    await p.screenshot({ path: path.join(out, 'restart.png'), fullPage: true })
                }
            }
            const waves = p.locator('#wavepair button')
            assert.equal(await p.locator('#wavepair').isVisible(), i === 17)
            if (i === 17) {
                assert.equal(await p.textContent('#name'), 'Key Waves')
                for (const [v, profile] of ['DMG-B', 'CGB-E'].entries()) {
                    await p.locator('#retrigger button').nth(v).click()
                    for (const [id, where] of [
                        [0, 0.32],
                        [1, 0.68],
                    ]) {
                        await waves.nth(id).click()
                        assert.equal(await waves.nth(id).getAttribute('aria-current'), 'true')
                        const line = await waves.nth(id).locator('path').getAttribute('d')
                        assert.equal(line.match(/h4/g).length, 32)
                        assert(Math.abs((await p.evaluate(() => position())) - where) < 0.001)
                    }
                    const scores = await p.evaluate(() => [
                        currentTake().profile,
                        currentTake().score,
                        currentTake().usb || false,
                        $('nb').textContent.trim(),
                    ])
                    assert.equal(scores[0], profile)
                    assert(scores[1] > 0.999)
                    assert.equal(
                        scores[2],
                        (await p.isVisible('#device')) || (await p.evaluate(() => !!boardExample)),
                    )
                    if (scores[2]) assert.match(scores[3], /FM-1 USB/)
                    await p.evaluate(() => seek(0.498))
                    assert.equal(await waves.first().getAttribute('aria-current'), 'true')
                }
                await p.mouse.move(2, 2)
                await p.waitForTimeout(160)
                await p.screenshot({ path: path.join(out, 'keywaves.png'), fullPage: true })
            }
            if (i >= 12 && i < 14) {
                const short = await p.evaluate(() => [
                    currentTake().profile,
                    ...channels.map(pair => pair[0].subarray(33075).some(value => Math.abs(value) > 0.01)),
                ])
                assert.deepEqual(short, i === 12 ? ['DMG-B', false, false] : ['CGB-E', true, true])
                await p.evaluate(() => seek(0.68))
                assert.equal(await p.evaluate(() => currentTake().pitch), 'FREE')
                await p.locator('#pitch button').last().click()
                const alternate = await p.evaluate(() => [
                    currentTake().pitch,
                    position(),
                    currentTake().data[0] !== takes[testIndex].data[0],
                    currentTake().data[1] !== takes[testIndex].data[1],
                    currentTake().score > 0.95,
                    ...channels.map(pair => pair[0].subarray(33075).some(value => Math.abs(value) > 0.01)),
                ])
                assert.deepEqual(alternate, ['SAFE', 0.68, true, true, true, true, true])
                if (i === 12) {
                    await p.mouse.move(2, 2)
                    await p.waitForTimeout(170)
                    await p.screenshot({ path: path.join(out, 'safe.png'), fullPage: true })
                }
                await p.locator('#pitch button').first().click()
                assert.equal(await p.evaluate(() => currentTake().pitch), 'FREE')
            }
        }
        assert(await p.locator('#pitch').isHidden())
        const amps = p.locator('#amps button')
        assert.equal(await amps.count(), 3)
        await p.evaluate(() => seek(0.36))
        const bass = []
        for (let i = 0; i < 3; i++) {
            await amps.nth(i).click()
            assert.equal(await amps.nth(i).getAttribute('aria-pressed'), 'true')
            assert.equal(await p.evaluate(() => currentTake().amp), ['DMG', 'Pocket', 'Color'][i])
            assert.equal(await p.evaluate(() => position()), 0.36)
            assert.match(await p.textContent('#unit'), /32 ms/i)
            const [a, b, db] = await p.evaluate(() => [
                currentTake().data[0] === takes[testIndex].data[0],
                currentTake().data[1] === takes[testIndex].data[1],
                currentTake().db,
            ])
            assert(a && b === (i === 0))
            bass.push(db)
        }
        assert(bass[0] > bass[1] && bass[1] > bass[2])
        await p.mouse.move(2, 2)
        await p.waitForTimeout(180)
        await p.screenshot({ path: path.join(out, 'amps.png'), fullPage: true })
        await p.click('#nb')
        await p.click('#play')
        await p.waitForFunction(() => sources.length && position() > 0.4)
        await amps.first().click()
        await p.waitForFunction(() => sources.length && currentTake().amp === 'DMG')
        await p.click('#play')
        await p.evaluate(() => (location.hash = 'pulse-sweep'))
        await p.waitForFunction(() => currentTake().name === 'Pulse Sweep')
        const cmds = p.locator('#sweeprows button')
        assert.equal(await cmds.count(), 4)
        assert.equal(await p.locator('#wavepair').isVisible(), false)
        assert(await p.isVisible('#sweepview'))
        assert(await p.isVisible('#retrigger'))
        assert.equal(await p.evaluate(() => length), 82000 / 44100)
        for (const [v, profile] of ['DMG-B', 'CGB-E'].entries()) {
            await p.locator('#retrigger button').nth(v).click()
            const [reading, sim, device, raw] = await p.evaluate(() => [
                currentTake().profile,
                !!currentTake().usb,
                !!boardExample,
                currentTake().score,
            ])
            assert.equal(reading, profile)
            assert.equal(sim, device)
            assert(raw > 0.98)
            if (sim) assert.match(await p.textContent('#nb'), /FM-1 USB/)
            for (const [row, reg] of ['27', '2F', '27', '00'].entries()) {
                const ctl = cmds.nth(row)
                await ctl.click()
                assert.equal(await ctl.getAttribute('aria-current'), 'true')
                assert.equal(await p.textContent('#sweepcode'), 'NR10 ' + reg)
                assert.equal(await p.textContent('#sweepHzA'), 'A 261.6 Hz')
                assert.equal(await p.textContent('#sweepHzB'), 'B 261.6 Hz')
                const [a, b] = await p.evaluate(
                    i => [Math.round(position() * 44100), currentTake().trace.rows[i].start],
                    row,
                )
                assert.equal(a, b + 24)
            }
            const pending = p.waitForEvent('download')
            await p.click('#sweepcsv')
            const csv = await pending
            assert.equal(csv.suggestedFilename(), 'Pulse-Sweep-' + profile + '-timers.csv')
            const data = fs
                .readFileSync(await csv.path(), 'utf8')
                .trim()
                .split('\r\n')
            assert(data.length > 96)
            assert(data[0].includes('lsdj_divisor,nibble_divisor'))
            assert(data[1].startsWith('0,0.0000000,00,,3C,501,501,'))
            assert(data.some(x => x.includes(',04,S08,2F,')))
            await csv.delete()
        }
        await p.locator('#retrigger button').first().click()
        await p.locator('#sweepseek').fill('12')
        assert.equal(await p.textContent('#sweepHzA'), 'A gate off')
        assert.equal(await p.textContent('#sweepHzB'), 'B 261.6 Hz')
        await p.keyboard.press('ArrowRight')
        assert.equal(await p.textContent('#sweepHzB'), 'B gate off')
        await p.locator('#sweepseek').fill('30128')
        assert.equal(await cmds.nth(1).getAttribute('aria-current'), 'true')
        assert(+(await p.textContent('#sweepHzA')).split(' ')[1] < 240)
        await p.mouse.move(1, 1)
        await p.waitForTimeout(160)
        await p.screenshot({ path: path.join(out, 'pulse-sweep.png'), fullPage: true })
        await p.click('#play')
        await p.waitForFunction(() => sources.length === 2 && position() > 0.72)
        await cmds.nth(2).click()
        await p.waitForFunction(() => position() > 0.97 && sources.length === 2)
        await p.click('#play')
        await p.setViewportSize({ width: 360, height: 804 })
        await cmds.nth(3).click()
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await p.screenshot({ path: path.join(out, 'sweep-phone.png'), fullPage: true })
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await p.evaluate(() => (location.hash = 'noise-pairs'))
        await p.waitForFunction(() => currentTake().mode === 'pairs')
        await p.setViewportSize({ width: 1350, height: 1040 })
        const pads = p.locator('#keypads button')
        assert.equal(await pads.count(), 16)
        assert.equal(await p.locator('#library button').nth(20).locator('b').textContent(), 'NOI')
        assert.equal(await p.evaluate(() => length), 5.12)
        for (const [i, profile] of ['DMG-B', 'CGB-E'].entries()) {
            await p.locator('#retrigger button').nth(i).click()
            const [model, score, usb] = await p.evaluate(() => [
                currentTake().profile,
                currentTake().score,
                !!currentTake().usb,
            ])
            assert.equal(model, profile)
            assert.ok(score > 0.92)
            if (process.argv.includes('--require-board')) assert(usb)
            const labels = JSON.parse(
                fs.readFileSync(path.join(root, 'docs/labels-' + (i ? 'cgb' : 'dmg') + '.json')),
            ).tests.NOI.labels
            for (let k = 0; k < 16; k++) {
                const name = await pads.nth(k).getAttribute('aria-label')
                const label = labels[48 + (k >> 1) + (k & 1) * 60].replaceAll(' ', '')
                assert(name.includes((k & 1 ? '7' : '15') + '-bit noise ' + label + ' · NR43'))
            }
        }
        await p.click('#keychoices [data-loop="2"]')
        await pads.nth(6).click()
        await p.waitForFunction(() => sources.length === 2 && firstKey === 6 && position() > 1.93)
        const closed = await p.evaluate(() =>
            sources.every(
                s => s.loop && Math.abs(s.loopStart - 1.92) < 0.001 && Math.abs(s.loopEnd - 2.56) < 0.001,
            ),
        )
        assert(closed)
        await p.click('#keychoices [data-loop="1"]')
        await pads.nth(15).click()
        await p.waitForFunction(() => sources.length === 2 && firstKey === 15 && position() >= 4.8)
        await p.click('#ref')
        await p.waitForTimeout(368)
        assert(await p.evaluate(() => position() >= 4.8 && position() < 5.12))
        await p.locator('#retrigger button').first().click()
        await p.waitForFunction(
            () => sources.length === 2 && keyLoop === 1 && currentTake().profile === 'DMG-B',
        )
        await p.click('#nb')
        await p.click('#play')
        await p.click('#restart')
        await p.waitForFunction(() => sources.length === 2 && position() >= 4.8)
        await p.click('#play')
        assert((await p.locator('#keynote').textContent()).includes('KEY 16 · 7 BIT · NR43 38'))
        const file = await Promise.all([p.waitForEvent('download'), p.click('#keycsv')])
        const data = fs
            .readFileSync(await file[0].path(), 'utf8')
            .trim()
            .split(/\r?\n/)
        assert.equal(data.length, 17)
        assert(data[1].includes(',1,30,17,15,') && data[16].includes(',16,C 5,38,7,'))
        await p.click('#loop')
        assert(await p.evaluate(() => keyLoop === 0 && !sources.length))
        await p.click('#loop')
        await p.click('#keychoices [data-loop="0"]')
        await p.mouse.move(2, 2)
        await p.locator('#name').evaluate(el => window.scrollBy(0, el.getBoundingClientRect().top - 20))
        await p.screenshot({ path: path.join(out, 'noise-bench.png'), animations: 'disabled' })
        await p.setViewportSize({ width: 360, height: 804 })
        await p.locator('#contactpanel').scrollIntoViewIfNeeded()
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await p.evaluate(() => (location.hash = 'synth-keys'))
        await p.waitForFunction(() => currentTake().mode === 'banks' && !sources.length)
        await p.setViewportSize({ width: 1336, height: 1068 })
        assert.equal(await pads.count(), 16)
        assert.equal(await p.locator('#library button').last().locator('b').textContent(), 'WAV')
        assert.equal(await p.evaluate(() => length), 24)
        assert(await p.isHidden('#keychoices [data-loop="2"]'))
        assert.equal(await p.locator('#bankbars rect').count(), 32)
        for (const [i, profile] of ['DMG-B', 'CGB-E'].entries()) {
            await p.locator('#retrigger button').nth(i).click()
            assert.equal(await p.evaluate(() => currentTake().profile), profile)
            const meta = JSON.parse(
                fs.readFileSync(path.join(root, 'docs/wave-keys-' + (i ? 'cgb' : 'dmg') + '.json')),
            )
            assert.equal(meta.exact_levels, 8704)
            assert.deepEqual(await p.evaluate(() => currentTake().keys), meta.contacts)
            if (process.argv.includes('--require-board')) {
                assert(await p.evaluate(() => currentTake().usb))
                const report = JSON.parse(fs.readFileSync(path.join(root, 'docs/native.json'))).wave_keys[
                    i ? 'cgb' : 'dmg'
                ].tracker_to_usb
                assert.deepEqual(await p.evaluate(() => currentTake().raw), report.raw)
            }
            const [csv] = await Promise.all([p.waitForEvent('download'), p.click('#keycsv')])
            assert.equal(csv.suggestedFilename(), 'Synth-Keys-' + profile + '.csv')
            const table = fs
                .readFileSync(await csv.path(), 'utf8')
                .trim()
                .split(/\r?\n/)
            assert.equal(table.length, 513)
            for (let index = 0; index < 512; index++) {
                const bank = index >> 5,
                    j = index & 31,
                    k = meta.contacts[bank],
                    f = meta.order[j]
                const line = table[index + 1].split(',')
                assert.equal(line[0], profile)
                assert.equal(+line[2], bank + 1)
                assert.equal(parseInt(line[5], 16), k.frame + f)
                assert.equal(+line[8], k.player[j] - k.tracker[j])
                assert(+line[9] > 0.998)
                assert.equal(line[12].toLowerCase(), k.levels.slice(32 * f, 32 * f + 32))
            }
        }
        await p.click('#keychoices [data-loop="1"]')
        await pads.nth(15).click()
        await p.waitForFunction(() => sources.length === 2 && firstKey === 15 && shownStep > 1)
        assert(await p.evaluate(() => sources.every(s => s.loop && s.loopStart === 22.5 && s.loopEnd === 24)))
        await p.locator('#retrigger button').first().click()
        await p.waitForFunction(
            () => sources.length === 2 && currentTake().profile === 'DMG-B' && firstKey === 15,
        )
        await p.click('#play')
        await p.locator('#bankseek').fill('15')
        assert((await p.textContent('#bankid')).startsWith('WFF'))
        await p.locator('#bankseek').focus()
        await p.keyboard.press('ArrowRight')
        assert((await p.textContent('#bankid')).startsWith('WFE'))
        await pads.nth(8).click()
        await p.waitForFunction(() => sources.length === 2 && firstKey === 8)
        await p.click('#play')
        await p.locator('#bankseek').fill('11')
        assert((await p.textContent('#bankid')).startsWith('W8B'))
        await p.locator('#bankseek').blur()
        await p.mouse.move(3, 3)
        await p.locator('#name').evaluate(el => window.scrollBy(0, el.getBoundingClientRect().top - 20))
        await p.screenshot({ path: path.join(out, 'synth-bench.png'), animations: 'disabled' })
        for (const width of [1024, 768, 390, 360, 320]) {
            await p.setViewportSize({ width, height: 810 })
            await p.locator('#contactpanel').scrollIntoViewIfNeeded()
            assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
            if (width === 360)
                await p.screenshot({ path: path.join(out, 'synth-phone.png'), animations: 'disabled' })
        }
        await p.evaluate(() => (location.hash = 'noise-pairs'))
        await p.waitForFunction(() => currentTake().mode === 'pairs')
        assert(await p.isHidden('#bankread'))
        assert(await p.isVisible('#keychoices [data-loop="2"]'))
        await p.locator('#library button').first().click()
        assert(await p.isHidden('#contactpanel'))
        assert(await p.evaluate(() => keyLoop === 0 && repeatFrom < 0))
        await p.locator('#library button').nth(17).click()
        await p.locator('#wavepair button').last().click()
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await p.locator('#library button').nth(16).click()
        await p.locator('#retrigger button').last().click()
        assert(
            await p.evaluate(
                () => document.documentElement.scrollWidth <= innerWidth && currentTake().delay === 6,
            ),
        )
        await p.locator('#library button').nth(1).click()
        assert(await p.locator('#amps').isHidden())
        await p.click('#loop')
        await p.click('#restart')
        await p.waitForFunction(() => !sources.length, null, { timeout: 3500 })
        await p.setViewportSize({ width: 390, height: 840 })
        await p.waitForTimeout(100)
        assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        await p.screenshot({ path: path.join(out, 'compare-phone.png'), fullPage: true })
        await p.goto(pathToFileURL(path.join(root, 'release/Compare.html')).href + '#start-timing')
        await p.waitForFunction(() => currentTake().name === 'Start timing')
        await p.setViewportSize({ width: 1280, height: 850 })
        await p.locator('#library button').nth(16).scrollIntoViewIfNeeded()
        assert(
            await p.evaluate(() => {
                const r = $('view').getBoundingClientRect()
                return r.top > 0 && r.bottom < innerHeight
            }),
        )
        await p.evaluate(() => (location.hash = 'pulse-restart'))
        await p.waitForFunction(() => currentTake().name === 'Pulse restart')
        assert.deepEqual(errors, [])
        assert.deepEqual(network, [])
        console.log(
            'Offline bench verified with 22 tests, including all 16 synth banks, noise pairs, a held sweep, a keyboard drawing, three restarts, seven four-way chip comparisons, Web Audio, loop, restart and phone layout.',
        )
    } finally {
        await browser.close()
    }
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
