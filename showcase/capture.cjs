// SPDX-License-Identifier: MPL-2.0
// Capture the actual release WASM and panel on the same clock as the audio.
const { chromium } = require('playwright')
const fs = require('node:fs')
const p = require('node:path')
const { pathToFileURL } = require('node:url')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const root = p.resolve(__dirname, '..')
const work = p.join(root, 'build', 'showcase')
const media = p.join(root, 'docs', 'media')
const file = name => pathToFileURL(p.join(root, 'release', name + '.html')).href
const read = name => fs.readFileSync(p.join(__dirname, name), 'utf8')
const frameFile = (dir, n) => p.join(work, dir, String(n).padStart(3, '0') + '.png')
const ensure = dir => fs.mkdirSync(dir, { recursive: true })

function encode(dir, name, count, rate) {
  const ff = [
    '-loglevel',
    'error',
    '-y',
    '-framerate',
    String(rate),
    '-i',
    p.join(work, dir, '%03d.png'),
    '-filter_complex',
    '[0:v]split[frames][colors];[colors]palettegen=stats_mode=full[pal];[frames][pal]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle',
    '-frames:v',
    String(count),
    '-loop',
    '0',
    p.join(media, name + '.gif'),
  ]
  execFileSync('ffmpeg', ff)
  console.log(name, count + ' frames', fs.statSync(p.join(media, name + '.gif')).size, 'bytes')
}

async function machine(browser) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 640 }, offline: true })
  page.on('pageerror', err => console.error(err))
  await page.goto(file('Nibble'))
  await page.evaluate(async () => {
    await ready
    await document.fonts.ready
    window.engine = preview
    window.advance = samples => {
      engine.process(new Float32Array(samples), new Float32Array(samples), 44100, () => {})
      receive(engine.snapshot(true))
    }
    window.press = (name, on) => engine.put({ type: 'b', id: nameMap.indexOf(name), on: +on })
    window.key = (id, on) => engine.put({ type: 'k', id: whites[id], v: on ? 104 : 0 })
    window.turn = (id, n) => engine.put({ type: 'dial', id, n })
    window.tap = name => {
      press(name, true)
      advance(3528)
      press(name, false)
      advance(3528)
    }
    advance(35280)
  })
  return page
}

// Each trace is a short section of one stem of the included Bit Test recording.
function traces() {
  const bytes = fs.readFileSync(p.join(root, 'release', 'Bit-Test-6ch.wav'))
  assert.equal(bytes.readUInt16LE(22), 6)
  const data = new Int16Array(bytes.buffer, bytes.byteOffset + 68)
  assert.equal(data.length, 338688 * 6)
  const trace = (frame, voice) => {
    const origin = frame * 3528 + 520
    const pts = []
    const step = [4, 5, 8, 1][voice]
    for (let i = 0; i < 77; i++) pts.push(data[6 * (origin + i * step) + voice + 2])
    const peak = Math.max(...pts.map(Math.abs))
    const scale = 14 / Math.max(peak, 2800)
    return pts.map((a, i) => (i ? 'L' : 'M') + i + ' ' + (18 - Math.round(a * scale))).join('')
  }
  return Array.from({ length: 96 }, (_, f) => [0, 1, 2, 3].map(n => trace(f, n)))
}

async function hero(browser) {
  const page = await machine(browser)
  await page.addStyleTag({ content: read('cover.css') })
  await page.evaluate(html => {
    document.body.insertAdjacentHTML('beforeend', html)
    document.body.append($('instrument'))
    $('logotype').prepend(document.querySelector('.brand svg').cloneNode(true))
    trackNames.forEach((label, i) => {
      const line = document.createElement('div')
      line.className = 'voice'
      line.style.setProperty('--osc', colors[i])
      line.innerHTML =
        '<svg viewBox="0 0 76 37"><path class="middle" d="M0 18H76"/><path class="signal"/></svg><span>' +
        label +
        '</span>'
      $('voices').append(line)
    })
    showLetters = false
    keyCaps()
    press('PLAY', true)
    advance(1470)
    press('PLAY', false)
  }, read('cover.html'))
  await page.evaluate(() => document.fonts.ready)
  ensure(p.join(work, 'hero'))
  const signals = traces()
  const logs = []
  for (let i = 0; i < 96; i++) {
    logs.push(
      await page.evaluate(
        ({ i, signal }) => {
          if (i) advance(3528)
          document.querySelectorAll('.signal').forEach((path, c) => path.setAttribute('d', signal[c]))
          return { step: state[8], lights: current.keys, row: state[1], caption: current.description }
        },
        { i, signal: signals[i] },
      ),
    )
    await page.screenshot({ path: frameFile('hero', i) })
  }
  assert(logs.every(o => o.step === 1))
  assert(new Set(logs.map(l => l.lights)).size >= 12)
  fs.writeFileSync(p.join(work, 'timeline.json'), JSON.stringify(logs, null, 2))
  encode('hero', 'nibble', 96, '25/2')
  fs.copyFileSync(frameFile('hero', 0), p.join(media, 'nibble.png'))
  await page.close()
}

async function panels(browser) {
  const page = await machine(browser)
  await page.setViewportSize({ width: 960, height: 420 })
  await page.evaluate(read('trio.js') + '\ntrio()')
  await page.evaluate(() => document.fonts.ready)
  ensure(p.join(work, 'panels'))
  const log = []
  for (let i = 0; i < 128; i++) {
    const frame = await page.evaluate(i => window.trioFrame(i), i)
    if ([0, 16, 64, 127].includes(i))
      console.log(
        i,
        frame.map(ch => ch[4]),
      )
    log.push(frame)
    await page.screenshot({ path: frameFile('panels', i) })
  }
  fs.writeFileSync(p.join(work, 'panels.json'), JSON.stringify(log))
  assert.equal(new Set(log.map(f => f[0][1])).size, 8)
  assert.equal(new Set(log.map(f => f[1][1])).size, 32)
  assert(log.every(f => f[2][3] === 1))
  encode('panels', 'controls', 128, '25/2')
  fs.copyFileSync(frameFile('panels', 0), p.join(media, 'controls.png'))
  await page.close()
}

async function bench(browser) {
  const page = await browser.newPage({ viewport: { width: 960, height: 272 }, offline: true })
  await page.goto(file('Compare'))
  await page.evaluate(() => document.fonts.ready)
  await page.evaluate(read('bench.js') + '\nscopeCard()')
  await page.evaluate(() => document.fonts.ready)
  ensure(p.join(work, 'bench'))
  for (let i = 0; i < 96; i++) {
    await page.evaluate(i => scopeFrame(i), i)
    await page.screenshot({ path: frameFile('bench', i) })
  }
  encode('bench', 'compare', 96, '25/2')
  fs.copyFileSync(frameFile('bench', 20), p.join(media, 'compare.png'))
  await page.close()
}
async function main() {
  ensure(work)
  ensure(media)
  const browser = await chromium.launch({
    headless: true,
    channel: process.env.PW_CHANNEL || 'chrome',
    args: ['--mute-audio'],
  })
  try {
    const only = process.argv[2]
    if (!only || only === 'cover') await hero(browser)
    if (!only || only === 'panels') await panels(browser)
    if (!only || only === 'bench') await bench(browser)
  } finally {
    await browser.close()
  }
}
main().catch(err => {
  console.error(err)
  process.exitCode = 1
})
