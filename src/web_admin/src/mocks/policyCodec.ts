import protobuf from 'protobufjs'
import schema from './policy.proto?raw'
import type { Database } from 'sql.js'
import { rows, type Row } from '../native-config/database'
import { identifiers, resourceKind, type Policy, type Kind } from '../api/policies'
const root = protobuf.parse(schema, { keepCase: true }).root.resolveAll()
const extra = {
  basis: ['BasisOptions', 'document_key', 'version'],
  rule: ['RuleOptions', 'basis_id', 'clause_id', 'algorithm_id'],
  evaluator: ['ServiceOptions', 'configuration_id', 'hostname', 'bind_host', 'port'],
  evaluation: ['TaskOptions', 'service_id', 'rule_id', 'kafka_delivery_id', 'start_on_boot'],
} as const
const options = (kind: Kind) =>
  Object.prototype.hasOwnProperty.call(extra, kind) ? extra[kind as keyof typeof extra] : undefined
function validate(t: protobuf.Type, value: Record<string, unknown>, depth = 0) {
  if (depth > 16 || !value || typeof value !== 'object' || Array.isArray(value))
    throw Error('策略参数结构无效。')
  for (const [key, item] of Object.entries(value)) {
    const field = t.fields[key]
    if (!field || !Object.prototype.hasOwnProperty.call(t.fields, key))
      throw Error('未知字段 ' + key)
    const values = field.repeated ? item : [item]
    if (!Array.isArray(values)) throw Error('字段需要列表 ' + key)
    for (const v of values) {
      if (field.resolvedType instanceof protobuf.Type) validate(field.resolvedType, v, depth + 1)
      else if (
        field.type === 'string'
          ? typeof v !== 'string'
          : field.type === 'bool'
            ? typeof v !== 'boolean'
            : field.type === 'double'
              ? !Number.isFinite(v)
              : !Number.isSafeInteger(v) ||
                (field.type.startsWith('u') && v < 0) ||
                (field.type === 'uint32' && v > 4294967295) ||
                (field.type === 'int32' && (v < -2147483648 || v > 2147483647))
      )
        throw Error('字段类型或范围无效 ' + key)
    }
  }
  for (const group of t.oneofsArray)
    if (!group.name.startsWith('_') && group.oneof.filter((k) => k in value).length !== 1)
      throw Error('请明确选择 ' + group.name)
}
function encode(name: string, v: Record<string, unknown>) {
  const t = root.lookupType(name)
  validate(t, v)
  const message = t.fromObject(v)
  const issue = t.verify(message)
  if (issue) throw Error(issue)
  return t.encode(message).finish()
}
function decode(name: string, bytes: Uint8Array) {
  const t = root.lookupType(name)
  const value = t.toObject(t.decode(bytes), { longs: Number, defaults: name === 'DomainPolicy' })
  validate(t, value)
  return value
}
export function toRow(policy: Policy): Row {
  const { spec, inputs, ...meta } = policy
  if (meta.to_ms == null) delete meta.to_ms
  const format = options(policy.kind)
  if (!format) {
    const payload = encode('DomainPolicy', { ...meta, inputs, [policy.kind + '_spec']: spec })
    return { ...meta, to_ms: policy.to_ms ?? null, enabled: Number(policy.enabled), payload }
  }
  const [type, ...keys] = format
  const data = { ...spec }
  const row: Row = { id: policy.id }
  for (const key of keys) {
    const v = data[key]
    if (
      key === 'start_on_boot'
        ? typeof v !== 'boolean'
        : key === 'port'
          ? !Number.isInteger(v)
          : typeof v !== 'string' || !v.trim()
    )
      throw Error('请核对 ' + key)
    row[key] = typeof v === 'boolean' ? Number(v) : (v as string | number)
    delete data[key]
  }
  if (policy.kind === 'basis' || policy.kind === 'evaluator') row.farm_id = policy.farm_id
  if (policy.kind === 'basis') {
    row.effective_from_ms = policy.from_ms
    row.effective_to_ms = policy.to_ms ?? null
  }
  if (policy.kind === 'evaluation' || policy.kind === 'evaluator')
    row.enabled = Number(policy.enabled)
  row.options = encode(type, data)
  return row
}
export function readAll(db: Database, farm: string) {
  const policies: Policy[] = rows(db, 'SELECT * FROM serv_domain_policy WHERE farm_id=?', [
    farm,
  ]).map((row) => {
    const v = decode('DomainPolicy', row.payload as Uint8Array)
    const spec = v[v.kind + '_spec']
    if (!spec) throw Error('策略类型不匹配。')
    const obj: Record<string, unknown> = {
      ...v,
      enabled: v.enabled ?? false,
      from_ms: v.from_ms ?? 0,
      inputs: v.inputs ?? [],
      spec,
    }
    delete obj[v.kind + '_spec']
    for (const [k, x] of Object.entries(row))
      if (k !== 'payload' && (k === 'enabled' ? Number(obj.enabled) : (obj[k] ?? null)) !== x)
        throw Error('策略列与载荷不匹配。')
    return obj as Policy
  })
  for (const kind of Object.keys(identifiers) as (keyof typeof identifiers)[]) {
    const [type, ...keys] = extra[kind]
    const where =
      kind === 'rule'
        ? 'basis_id IN (SELECT id FROM serv_evaluation_basis WHERE farm_id=?)'
        : kind === 'evaluation'
          ? 'service_id IN (SELECT id FROM serv_energy_evaluator WHERE farm_id=?)'
          : 'farm_id=?'
    for (const row of rows(db, 'SELECT * FROM ' + resourceKind(kind) + ' WHERE ' + where, [farm])) {
      const spec = decode(type, row.options as Uint8Array)
      for (const key of keys) spec[key] = key === 'start_on_boot' ? !!row[key] : row[key]
      policies.push({
        id: String(row.id),
        farm_id: farm,
        object_id: farm,
        kind,
        name: String(row.document_key ?? row.clause_id ?? row.hostname ?? row.id),
        scope: 'farm',
        revision: 1,
        enabled: !!row.enabled,
        inputs: [],
        from_ms: Number(row.effective_from_ms ?? 0),
        ...(row.effective_to_ms != null ? { to_ms: Number(row.effective_to_ms) } : {}),
        spec,
      })
    }
  }
  return policies
}
