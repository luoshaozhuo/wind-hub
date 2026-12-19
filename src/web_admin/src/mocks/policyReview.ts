import type { Database, Value } from 'sql.js'
import type { Evidence, Policy } from '../api/policies'
import { rows } from '../native-config/database'

const utf8 = new TextEncoder()
function join(...parts: Uint8Array[]) {
  const bytes = new Uint8Array(parts.reduce((n, v) => n + v.length, 0))
  let offset = 0
  for (const part of parts) {
    bytes.set(part, offset)
    offset += part.length
  }
  return bytes
}
function frame(payload: Uint8Array) {
  const prefix = new Uint8Array(8)
  new DataView(prefix.buffer).setBigUint64(0, BigInt(payload.length))
  return join(prefix, payload)
}
function value(v: Value, real = false) {
  if (v === null) return frame(utf8.encode('n'))
  if (v instanceof Uint8Array) return frame(join(utf8.encode('b'), frame(v)))
  if (real) {
    if (!Number.isFinite(v)) throw Error('换算系数无效。')
    const b = new Uint8Array(8)
    new DataView(b.buffer).setFloat64(0, Number(v) || 0)
    return frame(join(utf8.encode('f'), b))
  }
  return frame(join(utf8.encode(typeof v === 'string' ? 's' : 'i'), frame(utf8.encode(String(v)))))
}
export type Reviews = Record<string, { digest: string; reviewer: string; time: number }>
export async function evidenceFor(db: Database, all: Policy[], reviews: Reviews) {
  const evidence: Record<string, Evidence> = Object.create(null)
  for (const p of all) {
    if (p.kind !== 'signal' || !p.spec.point) continue
    const { point, device_id, role, unit } = p.spec
    const records = rows(
      db,
      'SELECT d.model_id,t.* FROM inst_device_view d JOIN pt_table_view t ON d.point_table_name=t.table_name AND d.protocol=t.protocol WHERE d.farm_id=? AND d.id=? AND t.business_point_name=?',
      [p.farm_id, String(device_id), String(point)],
    )
    const r = records[0]
    if (records.length !== 1 || !r || !unit || unit !== r.unit || !role || p.inputs.length) continue
    if (
      (p.scope === 'device' && device_id !== p.object_id) ||
      (p.scope === 'model' && r.model_id !== p.object_id)
    )
      continue
    const uses = new Set<string>()
    for (const other of all) {
      const s = other.spec
      if (other.kind === 'operation') {
        if (s.output_role === p.id) uses.add('control')
        if (s.feedback_role === p.id) uses.add('feedback')
        if (s.interlock_id === p.id) uses.add('interlock')
      }
      if ((s.settlement as { boundary?: string })?.boundary === p.id) uses.add('settlement')
      if (other.inputs.includes(p.id)) uses.add(other.kind)
    }
    if (!uses.size) uses.add('monitor')
    const purposes = [...uses].sort()
    const write = uses.has('control')
    const direction = write ? 'write' : 'read'
    if (
      write &&
      (uses.size > 1 ||
        ['input', 'discrete_input'].includes(String(r.register_type)) ||
        String(r.type_name).startsWith('M_'))
    )
      continue
    const keys =
      r.protocol === 'ads'
        ? ['symbol', 'index_group', 'index_offset']
        : r.protocol === 'modbus'
          ? ['register_type', 'address', 'count', 'slave_id']
          : ['ca', 'ioa', 'type_name', 'type_code', 'command_mode', 'confirmation']
    if (r[keys[0]!] === null) continue
    const address = join(...keys.map((k) => value(r[k]!)))
    const conversion = join(value(r.scale!, true), value(r.offset!, true))
    const values = [
      p.farm_id,
      r.model_id!,
      String(device_id),
      r.table_name!,
      String(point),
      address,
      direction,
      null,
      r.dtype!,
      r.unit!,
      conversion,
      String(role),
      ...purposes,
    ]
    const bytes = join(...values.map((v) => value(v)))
    const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (x) =>
      x.toString(16).padStart(2, '0'),
    ).join('')
    const signed = reviews[p.id]
    evidence[p.id] = {
      model: String(r.model_id),
      table: String(r.table_name),
      point: String(point),
      direction,
      unit: String(unit),
      purpose: purposes.join('、'),
      digest,
      approved:
        !!signed &&
        signed.digest === digest &&
        signed.reviewer === p.spec.reviewer_id &&
        signed.time === p.spec.reviewed_ms &&
        p.spec.approved_digest === digest,
    }
  }
  return evidence
}
