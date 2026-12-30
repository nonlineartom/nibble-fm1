// SPDX-License-Identifier: MPL-2.0
// Both traces come from the two sides of the offline listening bench.
// Normalize only with the same Match level gains used there.
function scopeCard() {
  load(0, 5)
  const take = currentTake()
  if (take.package !== '73b73a4c73b46db2fad8b8779dc0b8006e8e4f03274ef883e0c89579cdb04099')
    throw Error('The second recording must come from the RC1 package')
  const card = document.createElement('canvas')
  card.width = 960
  card.height = 272
  document.body.appendChild(card)
  card.style =
    'position:fixed;inset:0;z-index:99;width:960px;height:272px;display:block;background:#131814;border:none'
  const g = card.getContext('2d')
  const input = channels.map((a, i) => a[0].map(x => x * take.trim[i]))
  const scale = 31 / Math.max(...input.map(x => x.reduce((acc, k) => Math.max(acc, Math.abs(k)), 0)))
  const N = input[0].length
  if (N !== 338688 || input[1].length !== N) throw Error('Incomplete capture.')
  const w = 680,
    x0 = 236
  const wave = input.map(xs => {
    const path = new Path2D()
    for (let x = 0; x < w; x++) {
      let top = 0,
        bottom = 0
      for (let k = Math.floor((x * N) / w); k < Math.floor(((x + 1) * N) / w); k++) {
        top = Math.max(top, xs[k])
        bottom = Math.min(bottom, xs[k])
      }
      path.moveTo(x0 + x + 0.5, -top * scale)
      path.lineTo(x0 + x + 0.5, -bottom * scale)
    }
    return path
  })
  const rect = (x, y, w, h, c, r = 0) => {
    g.fillStyle = c
    g.beginPath()
    g.roundRect(x, y, w, h, r)
    g.fill()
  }
  const title = (label, x, y, font, c) => {
    g.font = font
    g.fillStyle = c
    g.fillText(label, x, y)
  }
  const mono = 'bold 14px Menlo, monospace'
  window.scopeFrame = i => {
    const pos = i / 96
    const paper = '#141916'
    const contrast = '#e6eee3'
    rect(0, 0, 960, 272, paper)
    title('BIT TEST', 36, 39, '600 22px Barlow', contrast)
    title('DMG-B     /     125 BPM     /     MATCH LEVEL', x0, 39, mono, '#a7b4a5')
    title((length * pos).toFixed(2) + ' / 7.68 s', 798, 39, mono, contrast)
    for (let n = 0; n <= 64; n++) {
      const b = x0 + Math.floor((n * w) / 64)
      rect(b, 63, 1, 180, n % 16 === 0 ? '#465044' : n % 4 === 0 ? '#333c32' : '#252e26')
      if (n % 16 === 0 && n < 64) title(String(n / 16 + 1).padStart(2, '0'), b + 6, 79, mono, '#8d9b89')
    }
    const current = Math.floor(i / 24) % 2
    for (let side = 0; side < 2; side++) {
      const color = colors[side],
        y = 114 + side * 82
      const active = side === current
      rect(34, y - 20, 40, 40, active ? color : '#313832', 8)
      title(side ? 'B' : 'A', 46, y + 8, '600 23px Barlow', active ? paper : color)
      title(side ? 'FM-1 sim' : 'LSDj 9.4.2', 92, y + 7, '600 24px Barlow', active ? color : contrast)
      rect(x0, y, w, 1, '#404a40')
      g.save()
      g.translate(0, y)
      g.strokeStyle = color
      g.lineWidth = 1.4
      g.globalAlpha = active ? 1 : 0.67
      g.stroke(wave[side])
      g.restore()
    }
    const x = Math.floor(x0 + w * pos)
    rect(x - 1, 63, 2, 180, contrast)
    rect(x - 4, 63, 8, 7, contrast, 1)
  }
}
