// SPDX-License-Identifier: MPL-2.0
const $ = id => document.getElementById(id)
const canvas = $('view'),
    ctx = canvas.getContext('2d')
let audio,
    channels = [],
    sources = [],
    gains = [],
    testIndex = 0,
    ab = 0,
    origin = 0,
    offset = 0,
    length = 0,
    raf = 0
let changing = 0,
    drag = null
let stem = 0,
    variantIndex = 0,
    toneChoice = 0
function currentTake() {
    if (!testIndex) return stem ? exercise().voices[stem - 1] : exercise()
    const t = takes[testIndex]
    if (variantIndex && t.alternates) return t.alternates[variantIndex - 1]
    return t
}
const colors = ['#ffaf81', '#d2f974']
const playIcon = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 3v18l15-9Z"/></svg>'
const pauseIcon = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M5 4h5v16H5zM14 4h5v16h-5z"/></svg>'
function state() {
    $('play').innerHTML = sources.length ? pauseIcon : playIcon
    $('play').setAttribute('aria-label', sources.length ? 'Pause' : 'Play')
}
function decode(t) {
    return t.data.map((str, side) => {
        const data = Uint8Array.from(atob(str), c => c.charCodeAt(0))
        const raw = new DataView(data.buffer)
        const frames = raw.byteLength / (2 * t.channels)
        const scale = side === 1 && t.stem ? 65536 : 32768
        return Array.from({ length: t.channels }, (_, c) => {
            const ch = new Float32Array(frames)
            for (let i = 0; i < frames; i++) ch[i] = raw.getInt16(2 * (i * t.channels + c), true) / scale
            return ch
        })
    })
}
function position() {
    if (!sources.length) return offset
    const time = Math.max(0, audio.currentTime - origin)
    if (repeatFrom >= 0) return barPosition(time)
    if (keyLoop) return keyPosition(time)
    return $('loop').checked ? time % length : Math.min(time, length)
}
function iconLoop() {
    markTrial()
    if (sources.length && !$('loop').checked && position() >= length) {
        pause()
        offset = 0
        draw()
        return
    }
    draw()
    if (sources.length) raf = requestAnimationFrame(iconLoop)
}
function stop() {
    changing++
    cancelAnimationFrame(raf)
    for (let i = 0; i < sources.length; i++) {
        const end = audio.currentTime + 0.008
        const env = gains[i].gain
        env.cancelScheduledValues(audio.currentTime)
        env.setValueAtTime(env.value, audio.currentTime)
        env.linearRampToValueAtTime(0, end)
        sources[i].stop(end)
    }
    sources = []
    gains = []
    state()
}
function pause() {
    offset = position()
    stop()
    draw()
}
function playbackGain(side) {
    if (side !== playingSide()) return 0
    return 0.68 * ($('match').checked ? currentTake().trim[side] : 1)
}
async function play() {
    const token = ++changing
    audio ??= new AudioContext()
    if (audio.state !== 'running') await audio.resume()
    if (token !== changing) return
    if (repeatFrom >= 0) offset = barPosition(offset)
    else if (keyLoop) offset = keyPosition(offset)
    else if (offset >= length) offset = 0
    const when = audio.currentTime + 0.02
    origin = when - offset
    if (ab === 2) xSince = when
    for (let side = 0; side < 2; side++) {
        const data = channels[side]
        const buf = audio.createBuffer(data.length, data[0].length, takes[testIndex].rate)
        data.forEach((ch, i) => buf.copyToChannel(ch, i))
        const src = audio.createBufferSource()
        const gain = audio.createGain()
        src.buffer = buf
        src.loop = $('loop').checked
        if (repeatFrom >= 0 || keyLoop) {
            const [start, end] = keyLoop ? keyWindow(currentTake()) : repeatBoundary()
            src.loopStart = start
            src.loopEnd = end
        }
        gain.gain.setValueAtTime(0, when)
        gain.gain.linearRampToValueAtTime(playbackGain(side), when + 0.006)
        src.connect(gain).connect(audio.destination)
        src.start(when, offset)
        sources.push(src)
        gains.push(gain)
    }
    state()
    iconLoop()
}
function switchTo(value) {
    if (value === 2 && !blind) return
    ab = value
    if (ab === 2 && audio) xSince = audio.currentTime
    $('unknown').setAttribute('aria-pressed', ab === 2)
    $('ref').setAttribute('aria-pressed', ab === 0)
    $('nb').setAttribute('aria-pressed', ab === 1)
    for (let i = 0; i < gains.length; i++) {
        const gain = gains[i].gain
        gain.cancelScheduledValues(audio.currentTime)
        gain.setValueAtTime(gain.value, audio.currentTime)
        if (blind) gain.linearRampToValueAtTime(0, audio.currentTime + 0.006)
        gain.linearRampToValueAtTime(playbackGain(i), audio.currentTime + 0.012)
    }
    draw()
}
function wavePair(t) {
    const area = $('wavepair')
    area.hidden = t.mode !== 'wavepair'
    if (area.hidden) return
    // Draw the exact levels written into the cartridge, independent
    // of the DAC level and A/B choice. The buttons seek within the clip.
    const levels = Array.from(t.frames, digit => parseInt(digit, 16))
    Array.from(area.children).forEach((button, i) => {
        const points = levels.slice(i * 32, i * 32 + 32)
        const path = points.map((v, j) => (j ? 'V' : 'M1 ') + (35 - 2 * v) + 'h4').join('')
        button.querySelector('path').setAttribute('d', path)
        button.setAttribute(
            'aria-label',
            'Seek to ' + (i ? 'ramp, frame 01' : 'triangle, frame 00') + ', levels ' + points.join(' '),
        )
        button.onclick = () => seek((t.frameAt / t.rate + (i ? 0.18 : -0.18)) / length)
    })
    $('laghead').textContent = 'RAM match'
    $('lag').innerHTML = '64 <small>/ 64</small>'
    $('help').textContent =
        'A plays the exported save in LSDj on ' +
        t.profile +
        '. B is ' +
        (t.usb ? 'the compiled FM-1 image over simulated USB.' : 'Nibble on the same chip setting.') +
        ' All 64 four-bit levels matched the tracker’s wave RAM writes. The score uses the whole second with no timing adjustment between shapes.'
}
function showFrame(t, p) {
    if (t.mode !== 'wavepair') return
    const index = +(p * t.rate >= t.frameAt)
    const keys = $('wavepair').children
    if (keys[index].getAttribute('aria-current') === 'true') return
    keys[index].setAttribute('aria-current', 'true')
    keys[1 - index].removeAttribute('aria-current')
}
function draw() {
    const t = currentTake()
    const { width: w, height: h } = canvas.getBoundingClientRect(),
        dpr = window.devicePixelRatio || 1
    if (!w || !h || !channels.length) return
    const pixels = Math.round(w * dpr),
        height = Math.round(h * dpr)
    if (canvas.width !== pixels || canvas.height !== height) {
        canvas.width = pixels
        canvas.height = height
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, w, h)
    const p = position(),
        perc = p / length
    refreshRows(p)
    showFrame(t, p)
    showKey(t, p)
    showSweepTime(t, p)
    $('time').textContent = p.toFixed(2) + ' / ' + length.toFixed(2)
    if (document.activeElement !== $('seek') || sources.length) $('seek').value = perc
    const hit = t.mode === 'pairs' ? (keyNumber(t, p) * t.slot + t.lead) / t.rate : null
    const anchor = t.mode === 'banks' ? shapeTime(t, p) : p
    if (frequencyView) return drawSpectrum(w, h, hit === null ? anchor : hit + t.window / 2 / t.rate)
    const mix = t.mode === 'mix'
    const span = mix ? length : hit !== null ? 0.042 : t.amp ? 0.032 : 0.012
    const from = mix
        ? 0
        : hit !== null
          ? hit - 0.003
          : Math.max(0, Math.min(length - span, anchor - span * 0.5))
    ctx.lineWidth = 1
    for (let x = 0; x <= 32; x++) {
        ctx.strokeStyle = x % 4 ? '#17201a' : '#283129'
        ctx.beginPath()
        ctx.moveTo((w * x) / 32, 0)
        ctx.lineTo((w * x) / 32, h)
        ctx.stroke()
    }
    ctx.strokeStyle = '#354137'
    for (let i = 1; i <= 3; i++) {
        ctx.beginPath()
        ctx.moveTo(0, (h * i) / 4)
        ctx.lineTo(w, (h * i) / 4)
        ctx.stroke()
    }
    for (let side = 0; side < 2; side++) {
        const data = channels[side][displayChannel]
        const y = h * (0.25 + 0.5 * side)
        const scale = (h * 0.207) / t.fullScale
        ctx.beginPath()
        ctx.globalAlpha = ab === 2 || side === ab ? 1 : 0.68
        ctx.lineWidth = mix ? 1.05 : 1.65
        ctx.strokeStyle = colors[side]
        if (mix) {
            for (let x = 0; x < w; x++) {
                const start = Math.floor((data.length * x) / w),
                    end = Math.min(data.length, Math.floor((data.length * (x + 1)) / w))
                let lo = 0,
                    hi = 0
                for (let j = start; j < end; j++) {
                    if (data[j] < lo) lo = data[j]
                    if (data[j] > hi) hi = data[j]
                }
                ctx.moveTo(x, y - lo * scale)
                ctx.lineTo(x, y - hi * scale)
            }
        } else {
            const n = Math.floor(span * t.rate),
                base = Math.floor(from * t.rate)
            for (let i = 0; i < n; i++) {
                const v = y - data[base + i] * scale
                if (i === 0) ctx.moveTo(0, v)
                else ctx.lineTo((w * i) / (n - 1), v)
            }
        }
        ctx.stroke()
        ctx.globalAlpha = 1
    }
    if (repeatFrom >= 0) {
        const [start, end] = repeatBoundary()
        ctx.fillStyle = 'rgba(5,9,7,.62)'
        ctx.fillRect(0, 0, (start * w) / span, h)
        ctx.fillRect((end * w) / span, 0, w - (end * w) / span, h)
    }
    ctx.fillStyle = '#e7eee4'
    ctx.fillRect(((p - from) * w) / span, 0, 1.5, h)
}
// Temporary comparisons can coexist with a microphone or USB recording.
// Use the live button position so removing one entry leaves the other intact.
function libraryIndex(button) {
    return Array.from($('library').children).indexOf(button)
}
function addTake(button, t) {
    pause()
    if (!button.isConnected) {
        button.onclick = () => load(libraryIndex(button))
        $('library').appendChild(button)
    }
    const index = libraryIndex(button)
    takes[index] = t
    load(index)
    switchTo(0)
}
function removeTake(button) {
    const index = libraryIndex(button)
    if (index < 0) return
    if (testIndex === index) {
        pause()
        load(0)
        switchTo(0)
    } else if (testIndex > index) testIndex--
    takes.splice(index, 1)
    button.remove()
}
function load(i, solo = 0, at = 0, variant) {
    displayChannel = hoverBin = 0
    if (blind) endTrial()
    const playing = !!sources.length
    stop()
    offset = at
    testIndex = (i + takes.length) % takes.length
    stem = testIndex ? 0 : solo
    const tone = takes[testIndex].mode === 'tone'
    variantIndex = variant ?? (tone ? toneChoice : 0)
    if (tone) toneChoice = variantIndex
    $('path').hidden = !tone
    $('amps').hidden = !takes[testIndex].amp
    $('pitch').hidden = !takes[testIndex].pitch
    const change = ['wavepair', 'sweep', 'pairs', 'banks'].includes(takes[testIndex].mode)
        ? 'model'
        : takes[testIndex].restart
    $('retrigger').hidden = !change
    if (change) {
        const timing = change === 'start'
        $('retrigger').setAttribute(
            'aria-label',
            timing ? 'Play timing in LSDj' : 'Game Boy model on both sides',
        )
        const labels = timing ? ['PLAY NOW', 'WAIT 6 FRAMES'] : ['DMG-B', 'CGB-E']
        Array.from($('retrigger').children).forEach((b, k) => (b.textContent = labels[k]))
    }
    for (const id of ['amps', 'pitch', 'path', 'retrigger'])
        Array.from($(id).children).forEach((b, k) => b.setAttribute('aria-pressed', k === variantIndex))
    setRows()
    $('stems').hidden = testIndex !== 0
    Array.from($('stems').children).forEach((b, k) => b.setAttribute('aria-pressed', k === stem))
    const t = currentTake(),
        mix = t.mode === 'mix'
    Array.from($('library').children).forEach((b, k) => b.setAttribute('aria-pressed', k === testIndex))
    channels = t.samples || decode(t)
    const names = t.local
        ? [t.reference, 'Yours']
        : [t.source === 'direct' ? 'Chip' : 'LSDj', t.usb ? 'FM-1 USB' : t.board ? 'FM-1 sim' : 'Nibble']
    $('alabel').textContent = 'A   ' + names[0]
    $('blabel').textContent = 'B   ' + names[1]
    $('ref').lastChild.textContent = names[0]
    $('nb').lastChild.textContent = names[1]
    length = channels[0][0].length / t.rate
    t.fullScale = 0.001
    // Both sides have the same length and channel count. A common stereo
    // trim preserves panning. Use total power without aligning phases.
    const power = [0, 0]
    for (let side = 0; side < 2; side++)
        for (const signal of channels[side])
            for (const v of signal) {
                t.fullScale = Math.max(t.fullScale, Math.abs(v))
                power[side] += v * v
            }
    const quiet = Math.min(...power)
    t.trim = power.map(p => (quiet > 0 ? Math.sqrt(quiet / p) : 1))
    $('match').disabled = quiet === 0
    $('name').textContent = t.name
    $('tag').textContent = t.tag
    $('detail').textContent = t.desc
    $('metric').textContent = t.metric
    $('score').textContent = t.score === null ? '—' : t.score.toFixed(5)
    $('db').innerHTML = t.db === null ? '—' : (t.db > 0 ? '+' : '') + t.db.toFixed(3) + ' <small>dB</small>'
    $('laghead').textContent = mix ? 'Note timers' : 'Best offset'
    $('lag').innerHTML = mix ? '104 <small>/ 104</small>' : t.lag.toFixed(2) + ' <small>samples</small>'
    $('unit').textContent = mix ? '7.68 s · left' : '12 ms · mono'
    $('help').textContent = mix
        ? 'The score compares the loudness pattern across 64 rows, using the lower of the two stereo correlations. It doesn’t measure phase or timbre. The level difference averages both channels.'
        : 'The score compares the shape of the sustained sound after a single timing adjustment. The player keeps the original timing. Drag the slider to inspect another part of the note.'
    if (tone) {
        const direct = t.source === 'direct'
        $('help').textContent =
            (direct
                ? 'A runs Chip Check on the ' +
                  t.profile +
                  ' emulator. It writes the sound registers directly. '
                : 'A runs LSDj 9.4.2 on the ' + t.profile + ' emulator. ') +
            'B uses Nibble. Without timing adjustment the score is ' +
            t.raw.toFixed(5) +
            '. For comparison, LSDj and Chip Check score ' +
            t.control.toFixed(5) +
            ' after alignment. Playback stays unshifted.'
    }
    if (t.stem) {
        $('laghead').textContent = 'Register events'
        $('lag').innerHTML = t.events + ' <small>/ ' + t.events + '</small>'
        $('help').textContent =
            'The score compares changing frequency content across the full exercise. Row energy correlation is ' +
            t.energy.toFixed(4) +
            '. Waveform correlation at the same start is ' +
            t.raw.toFixed(4) +
            '. Oscillator phase and small timing differences affect the waveform.'
    }
    if (t.board) {
        $('laghead').textContent = 'Spectrum'
        $('lag').textContent = t.spectrum.toFixed(5)
        $('help').textContent =
            'Lower of the two stereo scores over 64 rows. Waveform correlation is ' +
            t.raw.map(v => v.toFixed(4)).join(' / ') +
            ' (L / R). The simulated volume control accounts for most of the level difference.'
    }
    if (t.local) {
        $('laghead').textContent = 'Start'
        $('lag').innerHTML = (t.lag / 44100).toFixed(3) + ' <small>s</small>'
        $('unit').textContent = t.channels === 1 ? '7.68 s · mono' : '7.68 s · left'
        $('help').textContent = t.help
    }
    $('chipmeasure').hidden = !t.calibration
    if (t.calibration) {
        $('laghead').textContent = t.hz ? 'Input pitch' : 'Start'
        if (t.hz) $('lag').innerHTML = t.hz.toFixed(3) + ' <small>Hz</small>'
        $('help').textContent = t.help
    }
    $('songinfo').hidden = !t.privateSong
    if (t.privateSong) {
        $('laghead').textContent = 'Waveform'
        $('lag').textContent = t.raw === null ? '—' : t.raw.toFixed(5)
        $('help').textContent = t.help
        $('songfacts').textContent = t.facts
        $('songinfo').open = false
    }
    if (t.amp) {
        $('laghead').textContent = 'B output'
        $('lag').textContent = t.amp
        $('help').textContent =
            'A is the DMG-B reference for all three settings. Correlation and level use the sustained pulse at the original time. The Pocket and Color filters intentionally change its shape.'
    }
    if (t.mode === 'motion') {
        $('laghead').textContent = 'Windows'
        $('lag').textContent = t.windows
        $('help').textContent =
            'The score compares the changing frequency content over one second, ignoring phase. Switch to Spectrum to inspect individual moments. Playback keeps the original timing.'
    }
    if (t.restart) {
        $('laghead').textContent = 'Peak A / B'
        $('lag').innerHTML = t.peak.join(' / ') + ' <small>Hz</small>'
        $('help').textContent =
            (t.restart === 'start'
                ? 'A runs LSDj 9.4.2 on DMG-B. ' +
                  (t.delay ? 'Play starts six video frames later. ' : 'Play starts immediately. ') +
                  'Both takes start at the first trigger. The same Nibble audio plays on B.'
                : 'A runs LSDj 9.4.2 on ' +
                  t.profile +
                  '. B uses the same chip setting. The peak is the strongest frequency early in the note.') +
            ' Spectrum compares the full second, ignoring phase.'
    }
    if (t.pitch) {
        $('laghead').textContent = 'Noise pitch'
        $('lag').textContent = t.pitch
        $('help').textContent =
            'This switch changes both instruments. FREE lets the shift register continue. SAFE restarts it when the pitch changes. The comparison uses ' +
            t.profile +
            ' and the same C37 command in both modes.'
    }
    wavePair(t)
    setupSweep(t)
    setupKeys(t)
    digitalScope.show(t)
    scopeText()
    $('seek').value = offset / length
    if (playing) play()
    else draw()
}
function seek(x) {
    const running = sources.length > 0
    if (running) stop()
    offset = Math.max(0, Math.min(1, x)) * length
    if (repeatFrom >= 0) moveRepeat(rowAt(offset) & 48)
    if (keyLoop) newKeyRange(currentTake(), offset)
    $('seek').value = offset / length
    if (running) play()
    else draw()
}
function dragTo(e) {
    if (!drag) return
    const rect = canvas.getBoundingClientRect()
    const pct = (e.clientX - rect.left) / rect.width
    seek(takes[testIndex].mode === 'mix' ? pct : drag.p + pct - drag.x)
}
canvas.addEventListener('pointerdown', e => {
    if (frequencyView) {
        showBin(e)
        return
    }
    const rect = canvas.getBoundingClientRect()
    drag = { wasRunning: !!sources.length, x: (e.clientX - rect.left) / rect.width, p: position() / length }
    pause()
    canvas.setPointerCapture(e.pointerId)
    dragTo(e)
})
canvas.addEventListener('pointermove', dragTo)
canvas.addEventListener('lostpointercapture', () => {
    if (drag?.wasRunning) play()
    drag = null
})
$('match').onchange = () => switchTo(ab)
$('loop').onchange = () => {
    if (keyLoop) return selectKeys(0, position(), false)
    if (repeatFrom >= 0) {
        const running = !!sources.length
        offset = position()
        if (running) stop()
        moveRepeat(-1)
        if (running) play()
        else draw()
        return
    }
    if (sources.length) {
        if (!$('loop').checked) {
            const elapsed = Math.max(0, audio.currentTime - origin)
            origin = audio.currentTime - (elapsed % length)
        }
        for (const s of sources) s.loop = $('loop').checked
    }
}
$('seek').oninput = e => seek(+e.target.value)
$('play').onclick = () => (sources.length ? pause() : play())
$('restart').onclick = () => {
    stop()
    offset = repeatFrom >= 0 ? timeOfRow(repeatFrom) : keyLoop ? keyWindow(currentTake())[0] : 0
    play()
}
$('ref').onclick = () => switchTo(0)
$('nb').onclick = () => switchTo(1)
window.addEventListener('keydown', e => {
    if (
        $('songwindow').open ||
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        e.repeat ||
        e.target.matches('input,select,#local button,#chipmeasure button') ||
        (e.code === 'Space' &&
            e.target.matches(
                'summary,#rowbox button,#pinbox button,#revision button,#sweepview button,#contactpanel button',
            ))
    )
        return
    switch (e.code) {
        case 'Space':
            $('play').click()
            break
        case 'KeyA':
            switchTo(0)
            break
        case 'KeyX':
            if (blind) $('unknown').click()
            break
        case 'KeyB':
            switchTo(1)
            break
        case 'ArrowRight':
        case 'ArrowLeft':
            load(testIndex + (e.code === 'ArrowLeft' ? -1 : 1))
            $('library').children[testIndex].scrollIntoView({ block: 'nearest', inline: 'nearest' })
            break
        default:
            return
    }
    e.preventDefault()
})
window.addEventListener('resize', draw)
window.addEventListener('pagehide', pause)
takes.forEach((t, i) => {
    const b = document.createElement('button')
    b.innerHTML = `<b>${t.lane}</b><span>${t.name}<small>${t.tag}</small></span>`
    b.onclick = () => load(i)
    $('library').appendChild(b)
})
const [real, model] = hardware.cases[0].frequency_hz,
    noise = hardware.noise.map(n => n.full_correlation)
$('hardware').innerHTML = `
<div><div class="n">${real.toFixed(3)} <small>Hz</small></div><p>Steady pulse on a recorded Game Boy. Nibble measured ${model.toFixed(3)} Hz at the same timer setting.</p></div>
<div><div class="n">${hardware.cases[2].median_relative_error_pct}% / ${hardware.cases[3].median_relative_error_pct}%</div><p>Median frequency error on upward and downward pitch sweeps.</p></div>
<div><div class="n">${Math.min(...noise).toFixed(3)} – ${Math.max(...noise).toFixed(3)}</div><p>Correlation across three noise tests. Fast rising noise differed most.</p></div>`
$('pulses').href = hardware.source
$('noise').href = hardware.noise_source
if (boardExample) {
    boardExample.data[0] = takes[0].data[0]
    takes[0].voices.push(boardExample)
    if (boardExample.color) {
        boardExample.color.data[0] = takes[0].color.data[0]
        takes[0].color.voices.push(boardExample.color)
    }
    for (const [mode, index] of [
        ['wavepair', 'keywaves'],
        ['sweep', 'pulsesweep'],
        ['pairs', 'noise_pairs'],
        ['banks', 'wave_keys'],
    ]) {
        const pair = takes.find(t => t.mode === mode)
        if (!pair || !boardExample[index]) continue
        for (const t of [pair, ...pair.alternates]) {
            const usb = boardExample[index][t.profile]
            t.data[1] = usb.data
            t.usb = true
            t.score = usb.score
            t.db = usb.db
            if (mode === 'banks') {
                t.frameScores = usb.frame_scores
                t.raw = usb.raw
            }
            if (mode === 'pairs' || mode === 'banks') {
                t.cosine = usb.cosine
                t.levels = usb.change_db
            }
        }
    }
    $('device').hidden = false
}
Array.from($('stems').children).forEach((button, index) => {
    button.onclick = () => {
        if (index !== stem) load(0, index, position())
    }
})
for (const t of takes) for (const variant of t.alternates || []) variant.data[0] ??= t.data[0]
// A direct take shares its B with the matching tracker take, including the
// noise counter model. Keep one copy of that buffer per chip in the file.
for (const t of takes) {
    if (t.mode !== 'tone') continue
    const versions = [t, ...t.alternates]
    for (const v of versions)
        if (v.source === 'direct')
            v.data[1] = versions.find(ref => ref.source === 'tracker' && ref.profile === v.profile).data[1]
}
for (const id of ['amps', 'pitch', 'path', 'retrigger']) {
    Array.from($(id).children).forEach((button, index) => {
        button.onclick = () => {
            if (index !== variantIndex) load(testIndex, 0, position(), index)
        }
    })
}
const digitalScope = createDigitalScope(BUILT_GATES)
setupInspection()
setUpRows()
// Guide links address only built-in exercises. A local recording
// or a song can never put a user-supplied title in the URL.
const bookmarks = takes.map(t => '#' + t.name.toLowerCase().replace(/[^a-z0-9]+/g, '-'))
function openExercise() {
    const index = bookmarks.indexOf(location.hash)
    load(Math.max(0, index))
    if (index > 0) $('library').children[index].scrollIntoView({ block: 'nearest', inline: 'center' })
}
window.addEventListener('hashchange', openExercise)
openExercise()
