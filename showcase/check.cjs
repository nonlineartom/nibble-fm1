// SPDX-License-Identifier: MPL-2.0
// Run against build/pages or provide a live HTTPS project URL.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const { createHash } = require('node:crypto')
const http = require('node:http')
const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const build = path.join(root, 'build', 'pages')
const remote = process.argv[2]
const shotDir = path.resolve(root, 'build', 'showcase', remote ? 'public' : 'local')
const expected = JSON.parse(fs.readFileSync(path.join(root, 'docs', 'build.json'))).sha256
const firmware = 'Nibble-FM1-1.0-rc1.fwsc'
fs.mkdirSync(shotDir, { recursive: true })

async function serve() {
  const site = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://localhost').pathname
    if (!/^\/nibble-fm1\/(audio\/)?[A-Za-z.0-9-]*$/.test(u)) return res.writeHead(404).end()
    const name = u.slice('/nibble-fm1/'.length) || 'index.html'
    if (name !== firmware && !/^(?:[A-Za-z0-9-]+\.(html|svg|gb|png)|audio\/[a-f0-9]{64}\.bin)$/.test(name))
      return res.writeHead(404).end()
    fs.readFile(path.join(build, name), (error, bytes) => {
      if (error) return res.writeHead(404).end()
      const mime = { html: 'text/html; charset=utf-8', svg: 'image/svg+xml', png: 'image/png' }
      if (name === firmware) res.setHeader('Access-Control-Allow-Origin', '*')
      res.setHeader('Content-Type', mime[name.split('.').pop()] || 'application/octet-stream')
      res.end(bytes)
    })
  })
  await new Promise(resolve => site.listen(0, '127.0.0.1', resolve))
  return site
}

// Exercise missing or corrupt responses on loopback. Do not send intentionally
// failed requests to the public host. The existing pair must remain playable.
async function testRecovery(browser, url) {
  const p = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const errors = []
  p.on('pageerror', e => errors.push(e.message))
  p.setDefaultTimeout(10000)
  let responses = 0
  const clips = '**/audio/*.bin'
  await p.route(clips, route => {
    responses++
    return route.fulfill({ status: 404, body: '' })
  })
  await p.goto(url + 'Compare.html#pulse-sweep')
  const dialog = p.locator('#load-media[data-state=error]')
  await dialog.waitFor()
  assert.match(await dialog.textContent(), /Audio request failed \(404\)/)
  assert(await dialog.locator('a').isVisible())
  assert.equal(await p.evaluate(() => testIndex), 0)
  assert(responses > 0)
  await p.click('#cancel-media')
  await p.click('#play')
  await p.waitForFunction(() => audio.state === 'running' && position() > 0.1)
  await p.click('#play')
  await p.unroute(clips)
  await p.route(clips, route => route.fulfill({ status: 200, body: 'incomplete' }))
  await p.locator('#library button').nth(19).click()
  await dialog.waitFor()
  assert.match(await dialog.textContent(), /Downloaded audio is incomplete/)
  await p.unroute(clips)
  await p.click('#retry-media')
  await p.waitForFunction(() => testIndex === 19 && !document.getElementById('load-media').open)
  assert.deepEqual(errors, [])
  await p.close()
  console.log('Missing and damaged audio, cancel, fallback playback and retry passed.')
}

async function test(browser, url) {
  const failures = [],
    requests = []
  const context = await browser.newContext({
    viewport: { width: 1440, height: 920 },
    acceptDownloads: true,
  })
  context.setDefaultTimeout(remote ? 45000 : 8000)
  context.on('weberror', e => {
    console.error(e.error())
    failures.push(e.error().message)
  })
  context.on('request', r => {
    if (!/^https?:/.test(r.url())) return
    requests.push(r.url().slice(url.length))
    if (!r.url().startsWith(url) || r.method() !== 'GET') failures.push(r.url())
  })
  context.on('response', r => {
    if (r.status() >= 400) console.error('HTTP', r.status(), r.url().slice(0, 160))
  })
  context.on('console', m => {
    if (m.type() === 'error' && !m.text().includes('Failed to load resource')) {
      console.error(m.text().slice(0, 220))
      failures.push(m.text().slice(0, 160))
    }
  })
  const origin = 'https://joakimeriksson.github.io'
  const pkg = await context.request.get(url + firmware, { headers: { Origin: origin }, maxRedirects: 0 })
  assert.equal(pkg.status(), 200)
  assert(['*', origin].includes(pkg.headers()['access-control-allow-origin']))
  assert.equal(createHash('sha256').update(await pkg.body()).digest('hex'), expected)
  await pkg.dispose()
  console.log('The emulator package is readable across origins and matches the release SHA-256.')
  const p = await context.newPage()
  const shot = (page, name) =>
    page.screenshot({ path: path.join(shotDir, name + '.png'), fullPage: true })
  const fits = page => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)
  const landing = await p.goto(url)
  assert(landing?.ok(), `Simulator returned HTTP ${landing?.status()} at ${url}`)
  await p.waitForFunction(() => state?.[0] === 2)
  assert.equal(await p.locator('#song').textContent(), 'BIT TEST')
  assert.deepEqual(
    requests.filter(s => s.startsWith('audio/')),
    [],
  )
  await p.keyboard.press('Space')
  await p.waitForFunction(() => state?.[8] === 1 && context.state === 'running')
  assert.equal(await p.evaluate(() => mode), 'AudioWorklet')
  await shot(p, 'editor')
  await p.keyboard.press('Space')
  await p.waitForFunction(() => state?.[8] === 0)
  await p.click('#new')
  await p.click('#blank')
  await p.waitForFunction(() => state[5] === 255)
  await p.keyboard.press('Enter')
  await p.waitForFunction(() => state[7] === 1)
  await p.keyboard.press('b')
  await p.waitForFunction(() => state[1] === 1)
  await p.keyboard.press('Enter')
  await p.waitForFunction(() => state[7] === 0)
  await p.click('[data-button=SAVE]')
  await p.waitForFunction(() => localStorage.getItem('nibble.fm1.v1')?.length > 500000)
  await p.reload()
  await p.waitForFunction(() => state?.[15] === 0)
  await p.click('#export')
  const save = p.waitForEvent('download')
  await p.click('#exp-project')
  const bytes = fs.readFileSync(await (await save).path())
  assert.equal(bytes.length, 32536)
  assert.equal(bytes[5216], 25)
  assert.equal(bytes.toString('ascii', 0, 4), 'NIB1')
  for (const width of [1024, 790, 600, 430, 390, 360, 320]) {
    await p.setViewportSize({ width, height: 844 })
    assert(await fits(p), 'Instrument exceeds ' + width + 'px')
    if ([390, 320].includes(width)) await shot(p, 'editor-' + width)
    assert(await p.locator('#host-links a.github').isVisible())
  }
  console.log('Editor started the AudioWorklet, recorded and saved a note, reloaded and exported it.')
  const next = context.waitForEvent('page')
  await p.click('.compare-link')
  const q = await next
  await q.waitForURL(url + 'Compare.html')
  await q.waitForFunction(() => typeof channels !== 'undefined' && channels.length === 2)
  assert.equal(await q.locator('#library button').count(), 22)
  assert.equal(requests.filter(s => s.startsWith('audio/')).length, 0)
  const idle = async () => {
    await q.waitForFunction(
      () =>
        !document.querySelector('#load-media').open ||
        document.querySelector('#load-media').dataset.state === 'error',
    )
    assert(!(await q.locator('#load-media').isVisible()), await q.locator('#load-label').textContent())
  }
  const click = async loc => {
    await loc.click()
    await idle()
  }
  await q.click('#play')
  await q.waitForFunction(() => audio.state === 'running' && position() > 0.1)
  await click(q.locator('#device'))
  assert.equal(await q.evaluate(() => currentTake().package), expected)
  await q.check('#match')
  await q.click('#nb')
  assert.equal(await q.evaluate(() => ab), 1)
  await click(q.locator('#oncolor'))
  assert.equal(await q.evaluate(() => playColor), true)
  assert.equal(await q.evaluate(() => currentTake().package), expected)
  await q.click('#frequency')
  await shot(q, 'bench')
  await q.click('#blind')
  await q.click('#unknown')
  await q.waitForFunction(() => blind && ab === 2)
  await q.click('#blind')
  await q.click('#play')
  await q.waitForFunction(() => !sources.length)
  console.log('A/B, native package identity, blind mode, chip switch and spectrum passed.')
  const openBtn = i => click(q.locator('#library button').nth(i))
  for (const chip of ['onmono', 'oncolor']) {
    await click(q.locator('#' + chip))
    for (let j = 0; j < 6; j++) {
      await click(q.locator('#stems button').nth(j))
      assert.equal(await q.evaluate(() => stem), j)
    }
  }
  for (let i = 1; i < 22; i++) {
    await openBtn(i)
    assert.equal(await q.evaluate(() => testIndex), i)
    const alternate = await q.evaluate(() => takes[testIndex].alternates?.length || 0)
    for (let j = 0; j <= alternate; j++) {
      if (alternate) {
        const row = await q.evaluate(() => {
          const t = takes[testIndex]
          return t.mode === 'tone' ? 'path' : t.amp ? 'amps' : t.pitch ? 'pitch' : 'retrigger'
        })
        const ctl = q.locator('#' + row + ' button').nth(j)
        if (await ctl.isVisible()) await click(ctl)
      }
      const lengths = await q.evaluate(() => channels.map(c => c[0].length))
      assert.equal(lengths[0], lengths[1])
      assert(lengths[0] >= 44100)
    }
  }
  // A few software-only clips in the original export are replaced at startup
  // by the USB captures from the compiled package. Check all reachable IDs.
  const reachable = await q.evaluate(() => {
    const ids = new Set()
    for (const t of takes) {
      const variants = [t, ...(t.alternates || []), ...(t.voices || [])]
      if (t.color) variants.push(t.color, ...(t.color.voices || []))
      for (const take of variants) {
        for (const id of take?.data || []) {
          if (id?.startsWith('@')) ids.add('audio/' + id.slice(1) + '.bin')
        }
      }
    }
    return [...ids]
  })
  assert.deepEqual(
    reachable.filter(name => !requests.includes(name)),
    [],
  )
  console.log('All 22 listening examples, both groups of solo stems and all alternate controls passed.')
  const beforeImport = requests.length
  await q.click('#local summary')
  await q.selectOption('#target', '1')
  await q.setInputFiles('#takefile', path.join(root, 'release', 'Bit-Test-6ch.wav'))
  await q.waitForFunction(() => recording?.channels === 6 && currentTake().local)
  assert(await q.evaluate(() => currentTake().score > 0.99999 && currentTake().lag === 0))
  await q.click('#remove')
  assert.equal(await q.locator('#library button').count(), 22)
  assert.equal(requests.length, beforeImport, 'Local reference test caused network traffic')
  console.log('Imported and aligned six channels without uploading the WAV.')
  await q.goto(url + 'Compare.html#pulse-sweep')
  await q.waitForFunction(() => typeof testIndex !== 'undefined' && testIndex === 19)
  await idle()
  await q.setViewportSize({ width: 375, height: 850 })
  assert(await fits(q))
  await shot(q, 'sweep-phone')
  await q.click('a[href="./"]')
  await q.waitForURL(url)
  await q.waitForFunction(() => state?.[15] === 0)
  assert.equal(await q.evaluate(() => state[5]), 0)
  console.log('Direct bookmarks, compact layout and return to the saved note passed.')
  const unique = new Set(requests.filter(s => s.startsWith('audio/')))
  console.log(
    'Fetched',
    unique.size,
    'unique audio files. All browser requests stayed on the project origin.',
  )
  assert(unique.size > 90)
  assert.deepEqual(failures, [])
  await context.close()
}

;(async () => {
  let host, browser
  try {
    if (!remote) host = await serve()
    const url = remote || 'http://127.0.0.1:' + host.address().port + '/nibble-fm1/'
    browser = await chromium.launch({
      channel: process.env.PW_CHANNEL || 'chrome',
      headless: true,
      args: ['--mute-audio'],
    })
    if (!remote) await testRecovery(browser, url)
    await test(browser, url)
  } finally {
    if (browser) await browser.close()
    if (host) host.close()
  }
})().catch(e => {
  console.error(e)
  process.exitCode = 1
})
