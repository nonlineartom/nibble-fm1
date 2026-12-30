// SPDX-License-Identifier: MPL-2.0
// Stage three independent panel sessions. All edit and light changes go through
// the release WASM. Captures are silent. No audio device or MIDI API is used.
function trio() {
  const paper = document.createElement('canvas')
  paper.width = 960
  paper.height = 420
  document.body.replaceChildren(paper)
  document.body.style = 'margin:0;padding:0;width:960px;overflow:hidden'
  paper.style = 'width:960px;height:420px'
  const g = paper.getContext('2d')
  const units = [0, 1, 2].map(() => new NibbleMachine(wasm, null, 4096))
  const m0 = units[0],
    m1 = units[1],
    m2 = units[2]
  const advance = (m, frames = 3528) =>
    m.process(new Float32Array(frames), new Float32Array(frames), 44100, () => {})
  const dial = (m, id, n) => m.put({ type: 'dial', id, n })
  const push = (m, name, on) => m.put({ type: 'b', id: nameMap.indexOf(name), on: +on })
  const hit = (m, n, on) => m.put({ type: 'k', id: whites[n], v: on ? 106 : 0 })
  function tap(m, n) {
    for (const on of [1, 0]) {
      if (typeof n === 'string') push(m, n, on)
      else hit(m, n, on)
      advance(m)
    }
  }
  function rect(x, y, w, h, r, fill) {
    g.fillStyle = fill
    g.beginPath()
    g.roundRect(x, y, w, h, r)
    g.fill()
  }
  function label(x, y, t, font, color, align = 'left') {
    g.fillStyle = color
    g.font = font
    g.textAlign = align
    g.fillText(t, x, y)
  }
  const signal = Array.from({ length: 32 }, (_, i) => Math.min(i, 31 - i))
  const ramp = signal.map((_, i) => i >> 1)
  const pattern = [0, 2, 4, 7, 8, 10, 12, 14]
  for (const m of units) advance(m, 35280)
  for (const m of [m0, m1]) {
    m.open(m.template(0))
    advance(m)
  }
  tap(m0, 'REC')
  tap(m0, 4)
  tap(m0, 'REC')
  push(m0, 'SEQ', 1)
  advance(m0)
  for (let n of pattern.slice(1)) tap(m0, n)
  dial(m1, 1, 2)
  advance(m1)
  tap(m1, 'FX')
  tap(m1, 'FX')
  push(m1, 'SEQ', 1)
  advance(m1)
  for (const n of signal) tap(m1, n)
  push(m2, 'SEL', 1)
  advance(m2)
  tap(m2, 'GLO')
  push(m2, 'SEL', 0)
  advance(m2)
  push(m2, 'PLAY', true)
  advance(m2, 740)
  push(m2, 'PLAY', false)
  const levels = [15, 15, 15, 15]
  const head = ['Stamp steps', 'Draw a wave', 'Mix four channels']
  const palette = [colors[0], colors[2], colors[1]]
  const keys = [1, 2, 3, 6, 9, 10, 11, 15, 15, 11, 10, 9, 6, 3, 2, 1]
  window.trioFrame = i => {
    const index = keys[Math.floor(i / 8)]
    const level = (i < 64 ? ramp : signal)[Math.floor(i / 2) % 32]
    if (i % 8 === 0 || i % 8 === 2) hit(m0, index, i % 8 === 0)
    hit(m1, level, i % 2 === 0)
    const phase = i % 32,
      part = Math.floor(i / 32)
    const knob = [1, 3, 0, 2][part]
    if ((phase >= 2 && phase < 13) || (phase >= 18 && phase < 29)) {
      const d = phase < 16 ? -1 : 1
      dial(m2, 3 + knob, d)
      levels[knob] += d
    }
    g.fillStyle = '#222727'
    g.fillRect(0, 0, 960, 420)
    const log = []
    units.forEach((unit, c) => {
      advance(unit)
      const snap = unit.snapshot(true)
      const { state: v, pixels, keys: lamps, dim } = snap
      log.push([v[0], v[1], v[2], v[8], snap.description, lamps])
      g.save()
      g.translate(c * 320, 0)
      if (c) rect(0, 25, 1, 370, 0, '#3c4141')
      label(39, 42, '0' + (c + 1), 'bold 15px Menlo,monospace', palette[c])
      label(73, 43, head[c], '700 24px Condensed, sans-serif', '#f6f8ef')
      rect(30, 62, 260, 260, 15, '#101313')
      paint(pixels)
      g.drawImage(lcd, 40, 72, 240, 240)
      if (c === 2) {
        levels.forEach((amt, n) => {
          const hot = knob === n && phase > 1 && phase < 29
          const x = 62 + 65 * n,
            y = 364,
            color = colors[n]
          g.save()
          g.translate(x, y)
          g.fillStyle = '#121514'
          g.beginPath()
          g.arc(0, 2, 24, 0, 2 * Math.PI)
          g.fill()
          g.fillStyle = hot ? '#404740' : '#353a38'
          g.beginPath()
          g.arc(0, 0, 22, 0, 2 * Math.PI)
          g.fill()
          g.rotate(((-135 + amt * 18) * Math.PI) / 180)
          rect(-1.7, -19, 3.4, 11, 1.7, color)
          g.restore()
          label(x, 403, 'K' + (n + 1), 'bold 13px Menlo,monospace', color, 'center')
        })
      } else {
        whites.forEach((id, n) => {
          const bit = 1 << id,
            x = 25 + 17 * n
          const keyed = c === 0 ? n === index && i % 8 < 2 : n === level && i % 2 === 0
          const fill = keyed ? palette[c] : lamps & bit ? '#d2f972' : dim & bit ? '#b4c19f' : '#e7e7df'
          rect(x, 342 + 2, 14, 44, 5, '#131515')
          rect(x, 342 + (keyed ? 2 : 0), 14, 43, 5, fill)
          rect(x + 5, 349 + (keyed ? 2 : 0), 4, 4, 2, keyed ? '#171b1b' : '#999c91')
        })
        const key = c === 0 ? index : level
        label(
          160,
          405,
          'SEQ  +  ' + (c === 0 ? 'STEP  ' : 'LEVEL  ') + key.toString(16).toUpperCase(),
          'bold 14px Menlo,monospace',
          palette[c],
          'center',
        )
      }
      g.restore()
    })
    return log
  }
}
