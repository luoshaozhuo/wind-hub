import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { it, expect, vi } from 'vitest'
import { openConfig, previewDatabase } from '../src/native-config/database'
import { policyCatalog, changePolicies, checkPublication } from '../src/mocks/policies'
import { resourceKind, type Policy } from '../src/api/policies'
vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
}))
const farm = 'simulation'
const base: Policy = {
  id: 'pitch',
  kind: 'signal',
  name: '桨距',
  scope: 'device',
  object_id: 'WTG_SIM01',
  revision: 1,
  from_ms: 1,
  enabled: false,
  farm_id: farm,
  inputs: [],
  spec: { role: 'pitch', device_id: 'WTG_SIM01', point: 'blade_1_pitch_angle', unit: 'degree' },
}
function insert(values: Policy) {
  return {
    action: 'create' as const,
    key: { id: values.id },
    kind: resourceKind(values.kind),
    values,
  }
}
async function seed() {
  return previewDatabase(
    await openConfig(
      Uint8Array.from(readFileSync(resolve('../../deploy/windhub_configuration.sqlite3'))),
    ),
  )
}
it('binds approval to actual signal evidence, rejects forged reviews and prevents import trust', async () => {
  const db = await seed()
  const file = await changePolicies(db, farm, [insert(base)])
  const read = await policyCatalog(file, farm)
  expect(read.evidence.pitch?.approved).toBe(false)
  await expect(
    changePolicies(db, farm, [insert({ ...base, spec: { ...base.spec, approved_digest: 'x' } })]),
  ).rejects.toThrow('审核')
  const approve = { action: 'update' as const, key: { id: 'pitch' }, kind: 'serv_domain_policy' }
  const signed = await changePolicies(file, farm, [approve], 'reviewer')
  expect((await policyCatalog(signed, farm)).evidence.pitch?.approved).toBe(true)
  const enabled = await changePolicies(signed, farm, [
    { ...approve, values: { ...base, enabled: true } },
  ])
  await checkPublication(enabled)
  await expect(checkPublication(await openConfig(enabled.bytes))).rejects.toThrow('审核')
  await expect(
    changePolicies(enabled, farm, [
      { ...approve, values: { ...base, enabled: true, spec: { ...base.spec, role: 'other' } } },
    ]),
  ).rejects.toThrow('审核')
}, 20000)
it('persists an evaluation basis and locked parameters in one transaction', async () => {
  const db = await seed()
  const initial = (await policyCatalog(db, farm)).items
  const basis: Policy = {
    ...base,
    id: 'b1',
    kind: 'basis',
    scope: 'farm',
    object_id: farm,
    spec: { version: '1', document_key: 'doc', title: '本地评价' },
  }
  const rule: Policy = {
    ...basis,
    id: 'r1',
    kind: 'rule',
    spec: {
      basis_id: 'b1',
      clause_id: 'A',
      algorithm_id: 'response',
      algorithm_version: '1',
      parameters: [{ name: 'limit', number: 1, locked: true }],
    },
  }
  const result = await changePolicies(db, farm, [insert(basis), insert(rule)])
  const catalog = await policyCatalog(result, farm)
  expect(catalog.items.find((p) => p.id === 'r1')?.spec).toEqual(rule.spec)
  await expect(
    changePolicies(result, farm, [
      { ...insert({ ...rule, spec: { ...rule.spec, parameters: [] } }), action: 'update' },
    ]),
  ).rejects.toThrow('锁定')
  await expect(changePolicies(db, farm, [insert(basis), insert(basis)])).rejects.toThrow()
  expect((await policyCatalog(db, farm)).items).toEqual(initial)
}, 20000)
it('preserves zero bounds and false switches on parameter readback', async () => {
  const db = await seed()
  const param: Policy = {
    ...base,
    kind: 'parameter',
    spec: { value: 25, unit: 'degree', minimum: 0, maximum: 100, overridable: false },
  }
  const result = await changePolicies(db, farm, [insert(param)])
  expect((await policyCatalog(result, farm)).items.find((p) => p.id === param.id)?.spec).toEqual(
    param.spec,
  )
})

it('keeps the mock policy wire definitions aligned with both design sources', () => {
  const configuration = readFileSync(
    resolve('../../docs/design/Configuration_Service_软件设计.md'),
    'utf8',
  )
  const evaluator = readFileSync(resolve('../../docs/design/EnergyEvaluator_软件设计.md'), 'utf8')
  const start = configuration.indexOf('message DomainPolicy {')
  const service = evaluator.indexOf('message EnergyEvaluatorServiceConfig {')
  const proto =
    'syntax = "proto3";\n' +
    configuration.slice(
      start,
      configuration.indexOf('message ServiceRuntimeConfigResponse {', start),
    ) +
    evaluator.slice(
      evaluator.indexOf('message ServiceOptions {', service),
      evaluator.indexOf('message DeliverySource {', service),
    )
  expect(readFileSync(resolve('src/mocks/policy.proto'), 'utf8').trim()).toBe(proto.trim())
})
