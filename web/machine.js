// SPDX-License-Identifier: MPL-2.0
// One runtime for the synchronous preview, the AudioWorklet, its compatibility
// fallback and the offline WAV writer. All of them use the exact same wasm bytes.
class NibbleMachine {
    static wasi(buffer) {
        // The file store asks libc for host configuration on its first write.
        // WASI success must initialize *both* outputs, even in an empty
        // environment. Otherwise leftovers on the Wasm stack can make the
        // first sample-bank import allocate an arbitrary number of strings.
        const absent = () => 8 // WASI EBADF. This simulator has no host files.
        return {
            environ_sizes_get(count, size) {
                const view = new DataView(buffer())
                view.setUint32(count, 0, true)
                view.setUint32(size, 0, true)
                return 0
            },
            environ_get() {
                return 0
            },
            clock_time_get(clock, precision, addr) {
                new DataView(buffer()).setBigUint64(addr, 0n, true)
                return 0
            },
            fd_write: absent,
            fd_close: absent,
            fd_fdstat_get: absent,
            fd_seek: absent,
            proc_exit(status) {
                throw Error('Simulator stopped with status ' + status)
            },
        }
    }
    constructor(source, flash, master = 3090) {
        const mod = source instanceof WebAssembly.Module ? source : new WebAssembly.Module(source)
        const e = (this.e = new WebAssembly.Instance(mod, {
            wasi_snapshot_preview1: NibbleMachine.wasi(() => this.e.memory.buffer),
        }).exports)
        if (e._initialize) e._initialize()
        const area = e.web_data(),
            size = e.web_data_len()
        if (flash && flash.area && flash.area.length === size) {
            this.bytes(area, size).set(flash.area)
            for (let i = 0; i < e.web_nobj(); i++) {
                const obj = flash.objects?.[i]
                if (obj && obj.length > 0 && obj.length <= e.web_store_max()) {
                    this.bytes(e.web_store(i), obj.length).set(obj)
                    e.web_store_set_len(i, obj.length)
                }
            }
        }
        e.web_master(master)
        e.web_boot()
        this.blits = -1
        this.serial = -1
        this.writes = this.writeCount()
        this.checkIn = 0
        this.remain = 0
        this.fromL = this.fromR = this.toL = this.toR = 0
        this.queue = []
        this.delay = 0
        this.held = 0
        this.refreshOutputs()
    }
    // Allocating a stored sample kit can grow Wasm memory. Even a zero-page
    // memory.grow detaches existing typed arrays in some JS engines.
    refreshOutputs() {
        const e = this.e
        if (this.l && this.l.buffer === e.memory.buffer) return
        this.l = new Float32Array(e.memory.buffer, e.web_out_l(), 1024)
        this.r = new Float32Array(e.memory.buffer, e.web_out_r(), 1024)
    }
    render(count) {
        this.e.web_render(count)
        this.refreshOutputs()
    }
    bytes(ptr, n) {
        return new Uint8Array(this.e.memory.buffer, ptr, n)
    }
    string(ptr, n = 32) {
        if (!ptr) return ''
        const a = this.bytes(ptr, n)
        let out = ''
        for (const byte of a) {
            if (!byte) break
            out += String.fromCharCode(byte)
        }
        return out.trim()
    }
    bank() {
        const e = this.e,
            objects = []
        for (let i = 0; i < e.web_nobj(); i++) {
            const n = e.web_store_len(i)
            objects.push(n > 0 ? this.bytes(e.web_store(i), n).slice() : null)
        }
        return { area: this.bytes(e.web_data(), e.web_data_len()).slice(), objects }
    }
    project() {
        const e = this.e
        return this.bytes(e.nb_web_export(), e.nb_web_size()).slice()
    }
    slot(i) {
        const e = this.e,
            p = e.nb_web_slot(i)
        return p ? this.bytes(p, e.nb_web_size()).slice() : null
    }
    kit() {
        const e = this.e,
            p = e.nb_web_kit()
        return p ? this.bytes(p, e.nb_web_kit_size()).slice() : null
    }
    template(demo = 0) {
        const e = this.e
        return this.bytes(e.nb_web_template(demo), e.nb_web_size()).slice()
    }
    open(bytes, kit = false) {
        const e = this.e
        if (bytes?.length !== (kit ? e.nb_web_kit_size() : e.nb_web_size())) return 0
        this.bytes(e.nb_web_scratch(), bytes.length).set(bytes)
        const rc = kit ? e.nb_web_install_kit(bytes.length) : e.nb_web_open(bytes.length)
        this.blits = -1
        return rc
    }
    view() {
        return new Int32Array(this.e.memory.buffer, this.e.nb_web_view(), 77)
    }
    writeCount() {
        return this.e.web_store_writes() + this.view()[31]
    }
    snapshot(force = false) {
        const e = this.e,
            blits = e.web_blits(),
            state = this.view()
        const writes = e.web_store_writes() + state[31]
        const changed = force || this.blits !== blits
        const buttons = e.web_lit_buttons(),
            keys = e.web_lit_keys(),
            dim = e.web_dim_keys()
        const serial = [...state, buttons, keys, dim].join(',')
        if (!changed && serial === this.serial && writes === this.writes) return
        const result = {
            type: 'screen',
            state: state.slice(),
            buttons,
            keys,
            dim,
            light: e.web_backlight(),
            song: this.string(e.nb_web_title(), 8),
            description: this.string(e.nb_web_description(), 233),
            labels: [],
            time: e.web_now(),
        }
        for (let i = 0; i < 7; i++) result.labels.push(this.string(e.nb_web_caption(i), i === 6 ? 5 : 38))
        if (changed) result.pixels = this.bytes(e.web_fb(), 240 * 240 * 2).slice()
        if (writes !== this.writes) result.flash = this.bank()
        this.blits = blits
        this.serial = serial
        this.writes = writes
        return result
    }
    // The FM-1 reader lives entirely inside the virtual board. Only SAY
    // text crosses into the UI. HELLO never causes a dictionary download.
    readPanel(send) {
        const e = this.e
        const n = e.web_said_len()
        if (!n) return
        const bytes = this.bytes(e.web_said_buf(), n)
        for (let i = 0; i < n; ) {
            const end = bytes.indexOf(0xf7, i)
            if (end < 0) break
            if (
                end - i > 6 &&
                bytes[i] === 0xf0 &&
                bytes[i + 1] === 0x7d &&
                bytes[i + 2] === 0x53 &&
                bytes[i + 3] === 0x52 &&
                bytes[i + 4] === 16
            ) {
                const text = String.fromCharCode(...bytes.subarray(i + 6, end)).trim()
                if (text) send({ type: 'announcement', text })
            }
            i = end + 1
        }
        e.web_said_clear()
    }
    receive(m, send) {
        const e = this.e
        switch (m.type) {
            case 'reader':
                this.reader = !!m.on
                e.web_said_clear()
                e.web_reader(+this.reader)
                break
            case 'b':
                this.held = m.on ? this.held | (1 << m.id) : this.held & ~(1 << m.id)
                e.web_buttons(this.held)
                e.nb_web_input()
                break
            case 'dial':
                e.web_enc(m.id, m.n)
                e.nb_web_input()
                break
            case 'k':
                e.web_key(m.id, m.v, m.p || 0)
                break
            case 'master':
                e.web_master(m.value)
                break
            case 'midi':
                e.web_midi_in(m.port || 0, m.packet)
                e.nb_web_input()
                break
            case 'panic':
                this.held = 0
                e.web_buttons(0)
                for (let i = 0; i < 27; i++) e.web_key(i, 0, 0)
                e.nb_web_input()
                e.nb_web_panic()
                break
            case 'dump':
                send({
                    type: 'dump',
                    request: m.request,
                    project: this.project(),
                    kit: this.kit(),
                    state: this.view().slice(),
                })
                break
            case 'open':
                send({ type: 'opened', request: m.request, result: this.open(m.bytes, m.kit) })
                break
            case 'refresh':
                this.blits = -1
                break
        }
        this.checkIn = 0
    }
    // A rapid down/up from a mouse still has to cross a simulated touch scan.
    put(m) {
        if (m.type === 'panic') {
            this.queue.length = 0
            this.delay = 0
        }
        if (m.type === 'dial' && this.queue.length) {
            const last = this.queue[this.queue.length - 1]
            if (last.type === 'dial' && last.id === m.id && last.n * m.n > 0) {
                last.n += m.n
                return
            }
        }
        this.queue.push(m)
    }
    pump(n, send) {
        while (this.queue.length && this.delay <= 0) {
            const m = this.queue.shift()
            this.receive(m, send)
            if (m.type === 'k' && !m.pressure) this.delay = m.v ? 1050 : 800
        }
        this.delay = Math.max(0, this.delay - n)
    }
    process(left, right, rate, send) {
        const e = this.e,
            len = left.length,
            step = 44100 / rate
        let offset = 0
        while (offset < len) {
            const n = Math.min(128, len - offset)
            this.pump(n * step, send)
            if (rate === 44100) {
                this.render(n)
                left.set(this.l.subarray(0, n), offset)
                right.set(this.r.subarray(0, n), offset)
            } else {
                // Some audio devices only accept their native sample rate.
                const count = Math.floor(this.remain + step * n)
                this.render(count)
                let read = 0
                for (let i = 0; i < n; i++) {
                    this.remain += step
                    while (this.remain >= 1 && read < count) {
                        this.fromL = this.toL
                        this.fromR = this.toR
                        this.toL = this.l[read]
                        this.toR = this.r[read++]
                        this.remain--
                    }
                    left[offset + i] = this.fromL + (this.toL - this.fromL) * this.remain
                    right[offset + i] = this.fromR + (this.toR - this.fromR) * this.remain
                }
            }
            offset += n
        }
        if (e.web_out_n()) e.web_out_clear()
        this.checkIn -= len
        if (this.checkIn <= 0) {
            this.checkIn = rate / 30
            const frame = this.snapshot()
            if (frame) send(frame)
            if (this.reader) this.readPanel(send)
        }
    }
}
