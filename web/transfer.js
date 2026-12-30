// SPDX-License-Identifier: MPL-2.0
// The player never probes a MIDI device. Only the selected output receives
// HELLO, then only a matching Nibble file service gets file requests.
let usbBusy = false
const usbNames = ['A.nib', 'B.nib', 'C.nib', 'D.nib', 'user.nbk']
const usbSize = i => (i === 4 ? 16392 : 32536)
class SongPort extends NibbleCompanion {
    async inventory() {
        this.budget = 6
        const h = await this.hello()
        if (
            h.identity !== 'FM-1_74200' ||
            h.name !== 'NIBBLE' ||
            h.extras.format !== 'nib1' ||
            h.extras.kit !== 'nbk2' ||
            h.files !== 5
        )
            throw Error('These ports did not identify a compatible Nibble FM-1.')
        const list = await this.files()
        if (
            list.length !== 5 ||
            list.some(
                (f, i) =>
                    f.index !== i ||
                    f.name !== usbNames[i] ||
                    f.kind !== (i === 4 ? 'sample' : 'project') ||
                    f.flags !== 3 ||
                    f.room !== usbSize(i) ||
                    (f.size !== 0 && f.size !== f.room),
            )
        )
            throw Error('The FM-1 reported an incompatible file layout.')
        return list
    }
    request(...args) {
        if (--this.budget < 0) throw Error('Transfer stalled. Check the connection and try again.')
        return super.request(...args)
    }
    async sum(i) {
        const meta = await super.sum(i)
        if (meta.size !== usbSize(i)) throw Error('Unexpected file size. Read the slots again.')
        return meta
    }
    async receive(i, progress) {
        this.budget = 140
        const data = await this.read(i, progress)
        if (new NibbleMachine(wasm, null).open(data, i === 4) !== 1)
            throw Error('The received file failed Nibble’s format check.')
        return data
    }
}
function transferMenu() {
    const available = typeof navigator.requestMIDIAccess === 'function'
    dialog(
        'FM-1 transfer',
        `<p>For an FM-1 already running Nibble. This transfers songs and kits only. Stop the instrument, release the keys and connect it over USB.</p>
          ${
              available
                  ? `<p class="fine">Allow MIDI with System Exclusive messages, then select the FM-1 input and output. Keep the instrument idle until transfer finishes.</p>
          <button id="usb-choose" class="wide primary">Choose MIDI ports <span>USB</span></button>`
                  : `<p>This browser can’t use Web MIDI here. Use Chrome or Edge where supported, or export a project file.</p>`
          }`,
    )
    if (!available) return
    const button = $('usb-choose')
    button.onclick = async () => {
        button.disabled = true
        try {
            const ports = await navigator.requestMIDIAccess({ sysex: true })
            if (!button.isConnected || !modal.open) return
            if (ports.sysexEnabled === false)
                throw Error('System Exclusive permission is required for file transfer.')
            showUsbPorts(ports)
        } catch (err) {
            if (button.isConnected && modal.open)
                fail(
                    Error(
                        'Couldn’t access MIDI. Check System Exclusive permission in your browser. No files were sent.',
                    ),
                )
        }
    }
}
function showUsbPorts(ports) {
    dialog(
        'Choose FM-1 ports',
        `<p>Choose the matching USB pair. Read slots checks the firmware before requesting a file list.</p>
            <label>Input<select id="usb-in"></select></label><label>Output<select id="usb-out"></select></label>
            <div class="end"><button id="usb-retry">Refresh</button><button id="usb-read" class="primary" disabled>Read slots</button></div>`,
    )
    const input = $('usb-in'),
        output = $('usb-out'),
        read = $('usb-read')
    const enable = () => (read.disabled = !input.value || !output.value)
    for (const [sel, map] of [
        [input, ports.inputs],
        [output, ports.outputs],
    ]) {
        const list = Array.from(map.values()).filter(p => p.state !== 'disconnected')
        sel.add(new Option(list.length ? 'Select a port' : 'No ports available', ''))
        for (const p of list) sel.add(new Option(p.name || p.id, p.id))
        const likely = list.filter(p => /nibble\s*fm-?1/i.test(p.name))
        if (likely.length === 1) sel.value = likely[0].id
        sel.onchange = enable
    }
    enable()
    $('usb-retry').onclick = () => showUsbPorts(ports)
    read.onclick = () =>
        usbTask('Reading slots', async () => {
            const client = new SongPort(ports.inputs.get(input.value), ports.outputs.get(output.value), {
                timeout: 2000,
                tries: 2,
            })
            modal.addEventListener('close', () => client.close(), { once: true })
            try {
                showUsbFiles(client, await client.inventory())
            } catch (error) {
                client.close()
                throw error
            }
        })
}
async function usbTask(title, func) {
    if (usbBusy) return
    usbBusy = $('close-dialog').disabled = true
    dialog(
        title,
        '<p id="usb-report">Keep the FM-1 connected and idle.</p><progress id="usb-progress" aria-label="Transfer progress"></progress>',
    )
    const progress = $('usb-progress')
    try {
        await func((at, n) => {
            progress.max = n
            progress.value = at
        })
    } catch (err) {
        fail(
            Error(
                err.code === 'silent'
                    ? 'No reply from Nibble. Check the selected USB ports and reconnect to confirm the slot contents.'
                    : err.message,
            ),
        )
    } finally {
        usbBusy = $('close-dialog').disabled = false
    }
}
function showUsbFiles(client, files, pick = 0, message = '') {
    dialog(
        'FM-1 files',
        `<p id="usb-status"></p><label>File<select id="usb-slot"></select></label>
            <button id="usb-backup" class="wide">Download backup <span>FM-1 → file</span></button>
            <button id="usb-open" class="wide">Open in browser <span>FM-1 → here</span></button>
            <button id="usb-send" class="wide primary">Send current song <span>Here → FM-1</span></button>
            <p class="fine" id="usb-note"></p>`,
    )
    $('usb-status').textContent = message || 'Connected to Nibble. These slots are on the FM-1.'
    const sel = $('usb-slot'),
        backup = $('usb-backup'),
        open = $('usb-open'),
        send = $('usb-send')
    for (const f of files) sel.add(new Option(`${f.name} · ${f.size ? 'In use' : 'Empty'}`, f.index))
    sel.selectedIndex = pick
    sel.onchange = () => {
        const i = sel.selectedIndex
        backup.disabled = open.disabled = !files[i].size
        send.firstChild.nodeValue = i === 4 ? 'Send user kit ' : 'Send current song '
        send.disabled = i === 4 && !state?.[30]
        $('usb-note').textContent = send.disabled
            ? 'No user kit here. Build or open one first.'
            : 'Back up files you want to keep before replacing them. Sending requires confirmation.'
    }
    sel.onchange()
    backup.onclick = () =>
        usbTask('Reading backup', async progress => {
            const i = sel.selectedIndex,
                data = await client.receive(i, progress)
            download(
                i === 4 ? 'FM1-user.nbk' : `FM1-${usbNames[i][0]}-${safeName(textAt(data, 8, 8))}.nib`,
                data,
            )
            showUsbFiles(client, files, i, 'Backup checked and sent to your downloads.')
        })
    open.onclick = () =>
        usbTask('Reading from FM-1', async progress => {
            const i = sel.selectedIndex,
                data = await client.receive(i, progress)
            client.close()
            await confirmFile(data, i === 4, [`Read from ${usbNames[i]} on the FM-1.`])
        })
    send.onclick = () =>
        usbTask('Checking slot', async () => {
            const i = sel.selectedIndex,
                latest = await client.inventory()
            client.budget = 1
            const crc = latest[i].size ? (await client.sum(i)).crc : null
            const { project, kit } = await query({ type: 'dump' })
            const data = i === 4 ? kit : project
            if (data?.length !== usbSize(i)) throw Error('No transferable file available.')
            const name = i === 4 ? 'the shared user kit' : textAt(data, 8, 8) || 'Untitled'
            dialog(
                'Send to FM-1',
                `<p id="usb-target"></p>
                <p><strong>${crc === null ? 'This slot is empty.' : 'This will replace the existing file on the FM-1.'}</strong></p>
                <p class="fine">${i === 4 ? 'Changing the shared kit affects every song that uses it.' : 'The song in the FM-1 editor will stay open. This sends the project only. Send the shared kit separately.'}</p>
                <div class="end"><button id="usb-cancel">Back</button><button id="usb-confirm" class="primary">${crc === null ? 'Send file' : 'Replace file'}</button></div>`,
            )
            $('usb-target').textContent = `Send ${name} to ${usbNames[i]}?`
            $('usb-cancel').onclick = () => showUsbFiles(client, latest, i)
            $('usb-confirm').onclick = () =>
                usbTask('Sending to FM-1', async progress => {
                    const current = await client.inventory()
                    client.budget = 80
                    if ((current[i].size ? (await client.sum(i)).crc : null) !== crc)
                        throw Error('The destination changed. Nothing sent. Read the slots again.')
                    await client.write(i, data, progress)
                    $('usb-report').textContent = 'Reading back to verify every byte…'
                    const saved = await client.receive(i, progress)
                    if (!saved.every((v, k) => data[k] === v))
                        throw Error('The FM-1 copy did not match. Check your connection before trying again.')
                    showUsbFiles(
                        client,
                        await client.inventory(),
                        i,
                        `${usbNames[i]} verified. ` +
                            (i === 4
                                ? 'The shared kit is active.'
                                : `Use SEL + SAVE on the FM-1, choose slot ${usbNames[i][0]} and LOAD, then press SAVE.`),
                    )
                })
        })
}
