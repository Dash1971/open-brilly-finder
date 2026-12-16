// SPDX-License-Identifier: AGPL-3.0-only
// Accept either await response.arrayBuffer() or a Uint8Array view.
export function unpack(input) {
  const bytes = input instanceof Uint8Array ? input : new Uint8Array(input)
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const size = view.getUint32(5, true)
  const splits = view.getUint32(9, true)
  const length = view.getUint32(13, true)
  const count = view.getUint32(17, true)
  const full = bytes[4]
  const features = 21 + size
  const magic = view.getUint32(0)
  const width = magic === 0x4f424632 ? 2 : 1
  let pos = features + splits * width
  const end = pos + length
  if ((magic !== 0x4f424631 && magic !== 0x4f424632) || full > 1 || splits > Math.min(count, 32767)
      || end + 8 * count !== bytes.length) throw new Error('Invalid model header or length')
  const meta = JSON.parse(new TextDecoder().decode(bytes.subarray(21, features)))
  const numbers = new Uint8Array(count * 8)
  for (let i = 0, at = end; i < 8; i++)
    for (let j = i; j < numbers.length; j += 8) numbers[j] = bytes[at++]
  const values = new DataView(numbers.buffer)
  let next = splits
  function readTree() {
    const t = { f: [], t: [], l: [], r: [], v: [], leaf: [] }
    function node() {
      const i = t.leaf.length
      let code = bytes[pos++]
      if (code >= 128) code = ((code & 127) << 8) | bytes[pos++]
      if (pos > end || code > splits) throw new Error('Invalid split')
      t.leaf.push(code ? 0 : 1)
      const offset = features + (code - 1) * width
      t.f.push(code ? (width === 2 ? view.getUint16(offset, true) : bytes[offset]) : 0)
      t.t.push(code ? values.getFloat64(8 * (code - 1), true) : 0)
      t.v.push(full || !code ? values.getFloat64(8 * next++, true) : 0)
      t.l.push(0)
      t.r.push(0)
      if (code) {
        t.l[i] = node()
        t.r[i] = node()
      }
      return i
    }
    node()
    return t
  }
  function restore(x) {
    if (x === null || typeof x !== 'object') return x
    if (Object.hasOwn(x, '$trees')) {
      if (!Number.isInteger(x.$trees) || x.$trees < 1 || x.$trees > end - pos)
        throw new Error('Invalid tree count')
      return Array.from({length: x.$trees}, readTree)
    }
    for (const key of Object.keys(x)) x[key] = restore(x[key])
    return x
  }
  const model = restore(meta)
  if (pos !== end || next !== count) throw new Error('Trailing data')
  return model
}
