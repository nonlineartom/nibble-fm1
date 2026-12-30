// SPDX-License-Identifier: MPL-2.0
function writeAscii(a, p, s) {
    for (let i = 0; i < s.length; i++) a[p + i] = s.charCodeAt(i)
}
function seal(a) {
    let crc = 0xffffffff
    for (let i = 8; i < a.length; i++) {
        crc ^= a[i]
        for (let j = 0; j < 8; j++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0)
    }
    new DataView(a.buffer, a.byteOffset, a.byteLength).setUint32(4, ~crc >>> 0, true)
    return a
}
function textAt(a, pos, n) {
    return String.fromCharCode(...a.slice(pos, pos + n))
        .replace(/\0/g, ' ')
        .trim()
}
