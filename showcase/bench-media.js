// SPDX-License-Identifier: MPL-2.0
// Only the site uses this adapter. Offline copies already contain every sample.
// The first mix stays in the HTML. All requests below use content IDs from
// the published recording list. No names or bytes from user files are inputs.
const mediaClips = (() => {
  const pending = new Map()
  const ready = new Map()
  const dlg = document.getElementById('load-media')
  const label = document.getElementById('load-label')
  const retry = document.getElementById('retry-media')
  const cancel = document.getElementById('cancel-media')
  const external = id => typeof id === 'string' && /^@[a-f0-9]{64}$/.test(id)
  const missing = t => (t?.data || []).filter(id => external(id) && !ready.has(id))
  const tasks = items => [...new Set(items.flatMap(missing))]
  async function unpack(id) {
    const sum = id.slice(1)
    const res = await fetch('audio/' + sum + '.bin', {
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      mode: 'same-origin',
    })
    if (!res.ok) throw new Error('Audio request failed (' + res.status + ').')
    let bytes = new Uint8Array(await res.arrayBuffer())
    if (bytes[0] === 31 && bytes[1] === 139) {
      if (!window.DecompressionStream) throw new Error('Try a recent browser or the offline copy.')
      const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
      bytes = new Uint8Array(await new Response(stream).arrayBuffer())
    }
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
    const hex = [...digest].map(n => n.toString(16).padStart(2, '0')).join('')
    if (hex !== sum) throw new Error('Downloaded audio is incomplete. Try again.')
    ready.set(id, bytes)
  }
  function ensure(items) {
    return Promise.all(
      tasks(items).map(id => {
        if (!pending.has(id))
          pending.set(
            id,
            unpack(id).finally(() => pending.delete(id)),
          )
        return pending.get(id)
      }),
    )
  }
  let generation = 0
  dlg.oncancel = () => {
    generation++
  }
  cancel.onclick = () => {
    generation++
    dlg.close()
  }
  // The shortcut listeners for a running comparison must not change takes
  // while the user is interacting with the loading dialog.
  window.addEventListener(
    'keydown',
    e => {
      if (dlg.open) e.stopImmediatePropagation()
    },
    true,
  )
  function request(take, action) {
    const seq = ++generation
    if (!missing(take).length) {
      if (dlg.open) dlg.close()
      return false
    }
    retry.hidden = true
    label.textContent = 'Loading ' + take.name + '…'
    dlg.dataset.state = 'busy'
    if (!dlg.open) dlg.showModal()
    ensure([take]).then(
      () => {
        if (generation !== seq) return
        dlg.close()
        action()
      },
      err => {
        if (generation !== seq) return
        dlg.dataset.state = 'error'
        label.textContent = 'Could not load this example. ' + err.message
        retry.hidden = false
        retry.onclick = () => {
          if (!request(take, action)) action()
        }
      },
    )
    return true
  }
  function before(i, solo, at, variant) {
    let t = takes[(i + takes.length) % takes.length]
    if (t === takes[0]) t = solo ? exercise().voices[solo - 1] : exercise()
    else {
      const v = variant ?? (t.mode === 'tone' ? toneChoice : 0)
      if (v && t.alternates) t = t.alternates[v - 1]
    }
    return request(t, () => load(i, solo, at && sources.length ? position() : at, variant))
  }
  function chip(color) {
    let t = color ? takes[0].color : takes[0]
    if (stem) t = t.voices[stem - 1] || t
    return request(t, () => document.getElementById(color ? 'oncolor' : 'onmono').click())
  }
  async function references(chipCheck) {
    const refs = chipCheck
      ? takes.slice(1, 8).flatMap(t => [t, ...t.alternates])
      : [takes[0], takes[0].color]
    if (!tasks(refs).length) return
    $('notice').textContent = 'Loading the reference signals…'
    await ensure(refs)
  }
  return { before, chip, references, get: id => ready.get(id) }
})()
