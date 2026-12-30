// SPDX-License-Identifier: MPL-2.0
// Run explicitly with a local LSDj 9.4.2 file. No tracker, boot ROM, stems or
// kit recordings are stored by the page. The test exports only our Bit Test.
const { chromium } = require('playwright')
const path = require('node:path'),
    fs = require('node:fs'),
    assert = require('node:assert/strict')
const { pathToFileURL } = require('node:url')
const { create, offsets, root, seal } = require('./fixture.cjs')
const out = path.join(root, 'build/duet'),
    pics = path.join(root, 'build/browser')
const cache = process.env.NIBBLE_CACHE || path.resolve(root, '../.cache/nibble')
const rom = process.env.LSDJ_ROM || path.join(cache, 'ref/lsdj9_4_2.gb')
const file = ext => path.join(root, 'build/ref/output.' + ext)
const binary = (name, buffer) => ({ name, buffer, mimeType: 'application/octet-stream' })
async function save(p, chip) {
    for (const stream of ['A', 'B', 'bus']) {
        const str = await p.evaluate(name => {
            const t = currentTake()
            let buf = t.events
            if (name !== 'bus') {
                const side = t.samples[name === 'A' ? 0 : 1]
                buf = Int16Array.from({ length: side[0].length * 2 }, (_, i) => side[i % 2][i >> 1] * 32768)
            }
            const bytes = new Uint8Array(buf.buffer)
            let text = ''
            for (let i = 0; i < bytes.length; i += 16384)
                text += String.fromCharCode(...bytes.subarray(i, i + 16384))
            return btoa(text)
        }, stream)
        fs.writeFileSync(path.join(out, `${chip}-${stream}.bin`), Buffer.from(str, 'base64'))
    }
}
;(async () => {
    fs.mkdirSync(pics, { recursive: true })
    fs.mkdirSync(out, { recursive: true })
    const browser = await chromium.launch({
        channel: process.env.PW_CHANNEL || 'chrome',
        headless: true,
        args: ['--mute-audio'],
    })
    const p = await browser.newPage({ viewport: { width: 1440, height: 980 } })
    p.setDefaultTimeout(12000)
    const errors = [],
        network = []
    p.on('pageerror', e => errors.push(String(e)))
    p.on('request', r => {
        if (/^https?:/.test(r.url())) network.push(r.url())
    })
    const click = id => p.click('#' + id)
    const select = (id, which) => p.setInputFiles('#' + id, which)
    const bench = async (expected = null) => {
        await click('run-song')
        await p.waitForFunction(
            () => !$('songwindow').open || $('song-status').dataset.failed === 'true',
            null,
            { timeout: 60000 },
        )
        const msg = await p.textContent('#song-status')
        if (expected) {
            assert.match(msg, expected)
            return
        }
        assert.equal(await p.evaluate(() => $('songwindow').open), false, msg)
        return await p.evaluate(() => {
            const { name, privateSong, score, db, raw, writes, skipped, strikes, tag, samples, events } =
                currentTake()
            return {
                name,
                privateSong,
                score,
                db,
                raw,
                writes,
                skipped,
                strikes,
                tag,
                frames: samples[0][0].length,
                first: events[0],
                last: events[events.length - 2],
            }
        })
    }
    const fit = () =>
        p.evaluate(
            () =>
                $('songwindow').scrollWidth <= $('songwindow').clientWidth + 1 &&
                document.documentElement.scrollWidth <= innerWidth + 1,
        )
    try {
        await p.goto(pathToFileURL(path.join(root, 'release/Compare.html')).href)
        const count = await p.locator('#library button').count()
        await click('compare-song')
        assert(await p.isDisabled('#run-song'))
        await select('program', binary('wrong.gb', Buffer.alloc(1 << 20)))
        await bench(/differs/)
        await select('program', rom)
        const bad = fs.readFileSync(file('nib'))
        bad[33] ^= 1
        await select('project', binary('bad.nib', bad))
        await bench(/checksum/)
        await select('project', binary('bad.sav', Buffer.alloc(19)))
        await bench(/import failed/)
        await select('project', binary('blank.nib', Buffer.from(create().template())))
        await bench(/No Nibble notes|Start your song/)
        await click('use-default')
        await click('run-song')
        await p.waitForFunction(() => comparisonJob !== null)
        await p.keyboard.press('Escape')
        await p.waitForFunction(() => comparisonJob === null)
        assert.equal(await p.locator('#library button').count(), count)
        await click('compare-song')
        await p.screenshot({ path: path.join(pics, 'own-dialog.png') })
        for (const chip of ['dmg', 'cgb']) {
            if (chip === 'cgb') {
                await click('compare-song')
                await select('project', file('nib'))
                await p.selectOption('#chip', chip)
            }
            const q = await bench()
            console.log(chip, q)
            assert(q.privateSong && q.name === 'BIT TEST' && q.frames === 338688)
            assert(q.score > 0.97 && Math.abs(q.db) < 0.17 && q.raw > 0.45)
            assert(q.writes > 6500 && q.strikes.every(k => k > 0))
            assert(q.first <= 0 && q.last > 325000)
            await save(p, chip)
            fs.writeFileSync(path.join(out, chip + '.json'), JSON.stringify(q) + '\n')
            await click('songinfo summary')
            const download = p.waitForEvent('download')
            await click('trace')
            const log = await download
            assert.equal(log.suggestedFilename(), 'Nibble-BIT_TEST-LSDj.csv')
            const rows = fs
                .readFileSync(await log.path(), 'utf8')
                .trimEnd()
                .split('\r\n')
            assert.equal(rows.length, q.writes + 1)
            assert(rows.slice(1).every(s => /^-?\d+,0xFF[123][0-9A-F],0x[0-9A-F]{2}$/.test(s)))
            fs.writeFileSync(path.join(out, chip + '.csv'), rows.join('\n') + '\n')
            if (chip === 'dmg') {
                await p.evaluate(() => scrollTo(0, 0))
                await p.screenshot({ path: path.join(pics, 'own-song.png'), fullPage: true })
            }
            await click('play')
            await click('nb')
            await click('right')
            await click('frequency')
            await p.waitForFunction(
                () =>
                    Math.abs(gains[1].gain.value - 0.68) < 0.001 &&
                    gains[0].gain.value < 0.001 &&
                    frequencyView &&
                    displayChannel === 1,
            )
            await click('blind')
            await click('unknown')
            await p.waitForFunction(() => blind && ab === 2)
            await click('blind')
            await click('timeview')
        }
        await click('compare-song')
        assert.equal(await p.evaluate(() => !!sources.length), false)
        await p.selectOption('#duration', '176400')
        for (const ext of ['lsdsng', 'sav']) {
            await select('project', file(ext))
            const r = await bench()
            assert(r.frames === 176400 && r.score > 0.97 && r.tag === 'CGB-E · 125 BPM')
            assert.match(await p.textContent('#unit'), /4\.00 s/)
            await click('compare-song')
        }
        const edited = fs.readFileSync(file('nib'))
        edited.write('REVISED ', 8)
        edited[16] = 117
        edited[offsets.phrase] += 3
        seal(edited)
        await p.setViewportSize({ width: 390, height: 844 })
        await select('project', binary('x'.repeat(181) + '<b>.nib', edited))
        assert(await fit())
        assert.equal(await p.locator('#project-name b').count(), 0)
        await p.screenshot({ path: path.join(pics, 'own-phone.png') })
        await p.setViewportSize({ width: 320, height: 620 })
        assert(await fit())
        await p.setViewportSize({ width: 1440, height: 980 })
        await p.selectOption('#duration', '705600')
        const result = await bench()
        assert.equal(result.frames, 705600)
        assert.equal(result.name, 'REVISED')
        assert.match(result.tag, /117 BPM/)
        assert(result.score > 0.95)
        const wav = path.join(pics, 'four.wav')
        await select('takefile', wav)
        await p.waitForFunction(() => !!currentTake().local)
        assert.equal(await p.locator('#library button').count(), count + 2)
        await click('project-entry')
        await click('remove')
        assert.equal(await p.evaluate(() => currentTake().name), 'REVISED')
        await select('takefile', wav)
        await p.waitForFunction(() => !!currentTake().local)
        await click('compare-song')
        await click('forget')
        assert(await p.isDisabled('#run-song'))
        assert(
            await p.evaluate(
                () => currentTake().local && !selectedProgram && !selectedSong && !songButton.isConnected,
            ),
        )
        await click('dismiss-song')
        await click('compare-song')
        await select('program', rom)
        assert(await p.isHidden('#use-default'))
        await p.selectOption('#duration', '352800')
        assert.equal((await bench()).frames, 352800)
        await click('remove')
        assert(
            await p.evaluate(
                () => currentTake().privateSong && currentTake() === takes[libraryIndex(songButton)],
            ),
        )
        await click('songinfo summary')
        await click('song-remove')
        assert.equal(await p.locator('#library button').count(), count)
        assert(
            await p.evaluate(
                () => testIndex === 0 && !selectedProgram && !selectedSong && !$('songfacts').textContent,
            ),
        )
        assert.deepEqual(errors, [])
        assert.deepEqual(network, [])
        console.log(
            'Local song comparison, CSV, WAV, cancel, model selection, 4–16 seconds, validation, clear and offline playback passed.',
        )
    } catch (e) {
        console.error(errors, network, await p.textContent('#song-status').catch(() => null))
        throw e
    } finally {
        await browser.close()
    }
})().catch(e => {
    console.error(e)
    process.exitCode = 1
})
