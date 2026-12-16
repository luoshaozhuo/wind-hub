import { describe, expect, it } from 'vitest'
import { emptyDraftRows } from '../src/domain/configDraftSchema'
import { emptyPointCatalog } from '../src/domain/pointCatalog'
import { compatibleCatalog, withIec104Reference } from '../src/native-config/compatibleCatalog'
import { resolveAdminPreviewLocation, previewRoute } from '../src/domain/workspaces'

describe('configuration graph with a selected compatible DB', () => {
  it('lists the imported dictionary and current farm targets without inventing broker rows', () => {
    const rows = emptyDraftRows()
    rows.point_tables = [{ id: 'custom_point_table', protocol: 'iec104' }]
    rows.delivery_tasks = [{ id: 'custom_export', kind: 'redis', target: 'redis.test' }]
    const saved = {
      ...emptyPointCatalog(),
      units: [{ id: 'qa_units', label: 'QA unit' }],
      business: [{ id: 'qa_business', unit: 'qa_units', dtype: 'f32' }],
      rawTypes: [{ id: 'M_ME_NC_1', protocol: 'iec104' }],
      iecTypes: [{ id: 'M_ME_NC_1' }],
    }
    const result = compatibleCatalog(rows, saved)
    expect(result.counts).toMatchObject({
      meta_protocol: 1,
      meta_unit: 1,
      pt_business_point: 1,
      inst_sink: 1,
      inst_broker: 0,
    })
    expect(result.byEntity.standards?.[0]?.rows).toEqual([{ name: 'iec104' }])
    expect(result.byEntity.outputs?.[0]?.rows).toEqual([
      { name: 'custom_export', detail: 'redis · redis.test' },
    ])
    expect(compatibleCatalog(emptyDraftRows()).counts.inst_sink).toBe(0)
    expect(compatibleCatalog(emptyDraftRows()).counts.meta_protocol).toBe(0)
  })

  it('derives the visible dictionary from older records if no dedicated dictionary was saved', () => {
    const rows = emptyDraftRows()
    rows.point_tables = [{ id: 'iec', protocol: 'iec104' }]
    rows.points = [
      {
        id: 'p',
        table_id: 'iec',
        business: 'frequency',
        data_type: 'float32',
        unit: 'Hz',
        address: '{"type":"M_ME_NC_1"}',
      },
    ]
    expect(compatibleCatalog(rows).counts).toMatchObject({
      meta_protocol: 1,
      meta_datatype: 1,
      meta_protocol_datatype: 1,
      meta_iec104_type: 1,
      pt_business_point: 1,
      meta_unit: 1,
    })
  })
})

describe('task configuration previews', () => {
  it('opens the overview from the bare route; legacy paths still target their task drawer', () => {
    expect(resolveAdminPreviewLocation('#/admin/TaskConfig').taskTab).toBeUndefined()
    expect(resolveAdminPreviewLocation('#/admin/Tasks').taskTab).toBe('collect')
    expect(resolveAdminPreviewLocation('#/admin/TaskConfig/gateway').taskTab).toBe('gateway')
    expect(previewRoute('#/admin/TaskConfig/gateway', false).redirect).toBe(true)
  })
})

it('labels baseline references without replacing real IEC type data', () => {
  const type = { key: 'meta_iec104_type', title: 'IEC 104', rows: [] }
  const reference = [
    {
      key: 'meta_iec104_type',
      title: '类型参考',
      rows: [{ name: 'M_SP_NA_1' }],
      reference: true as const,
    },
    {
      key: 'meta_iec104_cot',
      title: '传送原因参考',
      rows: [{ name: 'spontaneous' }],
      reference: true as const,
    },
  ]
  expect(withIec104Reference([type], reference)).toEqual(reference)
  const saved = { ...type, rows: [{ name: 'stored_type' }] }
  expect(withIec104Reference([saved], reference)).toEqual([saved, reference[1]])
  expect(type.rows).toEqual([])
})
