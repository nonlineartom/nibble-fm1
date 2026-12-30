// SPDX-License-Identifier: MPL-2.0
class NibbleSound extends AudioWorkletProcessor {
    constructor({ processorOptions: init }) {
        super()
        this.send = data => this.port.postMessage(data, data.pixels ? [data.pixels.buffer] : [])
        this.machine = new NibbleMachine(init.wasm, init.flash, init.master)
        this.port.onmessage = ({ data }) => this.machine.put(data)
        this.send({ type: 'ready' })
    }
    process(inputs, outputs) {
        const [left, right] = outputs[0]
        try {
            if (left && right) this.machine.process(left, right, sampleRate, this.send)
        } catch (error) {
            this.port.postMessage({
                type: 'error',
                reason: error.message,
                stack: error.stack?.replace(/data:text\/javascript;base64,[a-z0-9+/=]+/gi, 'worklet'),
            })
            return false
        }
        return true
    }
}
registerProcessor('nibble-fm1', NibbleSound)
