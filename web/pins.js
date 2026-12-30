// SPDX-License-Identifier: MPL-2.0
// Two independent clocks. Time zero is a single rising transition for each
// observation. Store event times as exact ticks until converting for display.
function createDigitalScope(traces) {
    const dmghz = 4194304,
        nbhz = 44100 * 32
    const box = $('pinbox'),
        plot = $('pinlines'),
        slider = $('pinseek')
    const pairs = $('pinpair').children
    const count = n => n.toLocaleString('en-US')
    let have,
        view,
        which,
        at = 0,
        worst = 0,
        matches = 0,
        zoom = false,
        windowStart = 0,
        windowWidth = 0
    function read(value) {
        const bytes = atob(value)
        const trace = []
        let tick = 0
        for (let i = 0; i < bytes.length; i += 3) {
            tick += bytes.charCodeAt(i) + (bytes.charCodeAt(i + 1) << 8)
            trace.push({ tick, code: bytes.charCodeAt(i + 2) })
        }
        return trace
    }
    function select(row) {
        have = row
        zoom = false
        if (!row) return
        const chip = read(row.first),
            nb = read(row.second)
        view = chip.map(({ code, tick }, i) => {
            const b = nb[i]
            return {
                tick,
                code,
                b: b.tick,
                level: b.code,
                delta: ((b.tick * dmghz - tick * nbhz) * 1e6) / (dmghz * nbhz),
            }
        })
        // The last point is repeated to close the final period.
        const n = view.length - 1
        worst = 0
        matches = 0
        for (let i = 0; i < n; i++) {
            if (Math.abs(view[i].delta) > Math.abs(view[worst].delta)) worst = i
            if (view[i].code === view[i].level) matches++
        }
        slider.max = n - 1
        const noise = row.steps > 32
        const hz = dmghz / row.period
        const label = noise
            ? `${count(row.steps)} shifts · ${((hz * row.steps) / 1000).toFixed(3)} kHz`
            : `${hz.toFixed(3)} Hz · ${row.steps === 8 ? ((100 * view[1].tick) / row.period).toFixed(1).replace('.0', '') + '% duty' : '32 samples'}`
        $('pinpitch').textContent = label
        $('pinbadge').textContent = 'DMG-B · ' + count(n) + ' changes'
        $('pinresult').textContent =
            `${count(matches)} of ${count(n)} transitions reached the same level. The largest timing gap was ${Math.abs(view[worst].delta).toFixed(4)} µs.`
        for (const [i, button] of Array.from(pairs).entries())
            button.setAttribute('aria-pressed', i === which)
        move(Math.floor(n / 2))
    }
    function lower(t) {
        let start = 0,
            end = view.length
        while (start < end) {
            const mid = (start + end) >> 1
            if (view[mid].tick < t) start = mid + 1
            else end = mid
        }
        return start
    }
    function render() {
        if (!have || !box.open || box.hidden) return
        const compact = plot.clientWidth < 490
        $('pinzoom').setAttribute('aria-pressed', zoom)
        $('pinzoom').textContent = zoom ? 'Show pattern' : 'Zoom to edge'
        const step = zoom ? 1 : have.period / have.steps
        const points = zoom
            ? 8
            : have.steps === 8
              ? compact
                  ? 16
                  : 24
              : have.steps === 32
                ? 32
                : compact
                  ? 32
                  : 64
        const total = view[view.length - 1].tick
        const margin = step * (points / 36)
        windowWidth = points * step
        let target = view[at].tick - windowWidth / 2
        windowStart = zoom ? target : Math.max(-margin, Math.min(target, total - windowWidth + margin))
        const end = windowStart + windowWidth
        const x = t => +((800 * (t - windowStart)) / windowWidth).toFixed(3)
        let grid = 'M0 9H800M0 79H800M0 92H800M0 105H800M0 175H800'
        for (let i = Math.ceil(windowStart / step); i * step < end; i += points > 32 ? 2 : 1)
            grid += `M${x(i * step)} 3V181`
        $('pingrid').setAttribute('d', grid)
        const from = Math.max(0, lower(windowStart) - 2)
        const to = Math.min(view.length - 1, lower(end) + 1)
        for (const b of [false, true]) {
            const bottom = b ? 175 : 79
            if (zoom) {
                // A full-height view of the single step. At the highest
                // noise rate the next possible edge is eight clocks away.
                const event = view[at]
                const before = view[at ? at - 1 : view.length - 2]
                const rising = b ? event.level > before.level : event.code > before.code
                const when = x(b ? (event.b * dmghz) / nbhz : event.tick)
                $(b ? 'pinb' : 'pina').setAttribute(
                    'd',
                    `M0 ${rising ? bottom : bottom - 70}H${when}V${rising ? bottom - 70 : bottom}H800`,
                )
                continue
            }
            let d = `M${x(view[from].tick)} ${bottom}`
            for (let i = from; i <= to; i++) {
                const point = view[i],
                    y = bottom - (b ? point.level : point.code) * (70 / 15)
                const when = b ? (point.b * dmghz) / nbhz : point.tick
                d += `H${x(when)}V${+y.toFixed(3)}`
            }
            if (to < view.length - 1) d += 'H800'
            $(b ? 'pinb' : 'pina').setAttribute('d', d)
        }
        $('pinmark').setAttribute('d', `M${x(view[at].tick)} 0V184`)
        const ms = (1000 * windowWidth) / dmghz
        $('pinspan').textContent = zoom
            ? '8 clocks · ' + (ms * 1000).toFixed(3) + ' µs'
            : ms >= 1
              ? ms.toFixed(3) + ' ms'
              : (ms * 1000).toFixed(2) + ' µs'
    }
    function move(i) {
        at = Math.min(view.length - 2, Math.max(0, i))
        const p = view[at],
            q = view[at ? at - 1 : view.length - 2]
        slider.value = at
        const change = `${count(at + 1)} / ${count(view.length - 1)}`
        $('pinat').textContent = change
        $('pincode').textContent = `${q.code} → ${p.code}`
        $('pinclock').textContent = count(p.tick)
        $('pindiff').textContent = (p.delta > 0 ? '+' : '') + p.delta.toFixed(4) + ' µs'
        slider.setAttribute(
            'aria-valuetext',
            `Change ${change}, level ${p.code}, ${$('pindiff').textContent}`,
        )
        $('pinprev').disabled = at === 0
        $('pinnext').disabled = at === view.length - 2
        render()
    }
    function csv() {
        const lines = [
            'change,dmg_clocks_4194304Hz,nibble_ticks_1411200Hz,dmg_level,nibble_level,nibble_minus_dmg_us',
        ]
        for (let i = 0; i < view.length - 1; i++) {
            const p = view[i]
            lines.push([i + 1, p.tick, p.b, p.code, p.level, p.delta.toFixed(7)].join(','))
        }
        const a = document.createElement('a')
        a.href = URL.createObjectURL(new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/csv' }))
        a.download = 'DMG-B-' + have.name.replaceAll(' ', '-') + '-levels.csv'
        a.click()
        setTimeout(() => URL.revokeObjectURL(a.href), 1000)
    }
    plot.onclick = e => {
        if (zoom) {
            zoom = false
            render()
            return
        }
        const rect = plot.getBoundingClientRect()
        const t = windowStart + ((e.clientX - rect.left) / rect.width) * windowWidth
        const i = lower(t)
        move(i > 0 && (i === view.length || t - view[i - 1].tick < view[i].tick - t) ? i - 1 : i)
    }
    $('getpins').onclick = csv
    slider.oninput = () => move(+slider.value)
    $('pinprev').onclick = () => move(at - 1)
    $('pinnext').onclick = () => move(at + 1)
    $('pinworst').onclick = () => {
        zoom = true
        move(worst)
    }
    $('pinzoom').onclick = () => {
        zoom = !zoom
        render()
    }
    for (const [i, button] of Array.from(pairs).entries())
        button.onclick = () => {
            which = i
            select(traces[7 + i])
        }
    window.addEventListener('resize', render)
    box.addEventListener('toggle', render)
    return {
        show(t) {
            const waves = t.mode === 'wavepair'
            const ok = t.profile === 'DMG-B' && !t.local
            const tone = ok && t.mode === 'tone' && traces.find(d => d.name === t.name)
            box.hidden = !(tone || (ok && waves))
            if (box.hidden) {
                box.open = false
                have = null
                return
            }
            $('pinpair').hidden = !waves
            if (!waves) which = -1
            else if (which !== 1) which = 0
            const item = waves ? traces[7 + which] : tone
            if (have !== item) select(item)
        },
    }
}
