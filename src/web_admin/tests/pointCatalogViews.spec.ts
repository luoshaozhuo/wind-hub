import { describe, expect, it } from 'vitest'
import { emptyDraftRows } from '../src/domain/configDraftSchema'
import { emptyPointCatalog } from '../src/domain/pointCatalog'
import { pointCatalogViews } from '../src/native-config/pointCatalogViews'
import { resolveAdminPreviewLocation, previewRoute } from '../src/domain/workspaces'

describe('configuration graph with a selected compatible DB', () => {
  it('does not mistake a task reference or an unreadable table for a configured entity', () => {
    const rows = emptyDraftRows()
    rows.delivery_tasks = [{ id: 'custom_export', kind: 'redis', target: 'redis.test' }]
    const saved = {
      ...emptyPointCatalog(),
      business: [{ id: 'qa_business', unit: 'qa_units', dtype: 'f32' }],
    }
    const result = pointCatalogViews(rows, saved)
    expect(result.counts).toEqual({ pt_business_point: 1 })
    expect(result.byEntity.brokers?.[0]?.source).toBe('unavailable')
    expect(result.byEntity.outputs?.[0]).toMatchObject({
      source: 'observed',
      rows: [{ id: 'custom_export', target_type: 'redis', target: 'redis.test' }],
    })
    expect(pointCatalogViews(rows, saved, { inst_broker: [], inst_sink: [] }).counts).toMatchObject(
      { inst_broker: 0, inst_sink: 0 },
    )
  })

  it('keeps complete release types selectable after one legacy IEC point is added', () => {
    const rows = emptyDraftRows()
    const release = {
      meta_iec104_type: [
        { code: 1, name: 'M_SP_NA_1' },
        { code: 13, name: 'M_ME_NC_1' },
      ],
      meta_iec104_cot: [{ code: 1, name: 'periodic' }],
    }
    rows.point_tables = [{ id: 'iec', protocol: 'iec104' }]
    rows.points = [{ id: 'p', table_id: 'iec', address: '{"type":"M_ME_NC_1"}' }]
    const result = pointCatalogViews(rows, undefined, {}, release)
    expect(result.byEntity.standards?.map((v) => v.title)).toEqual([
      '数据类型',
      '协议',
      '协议原始类型',
      'IEC 104 TYPE',
      'IEC 104 COT',
      '当前测点已用类型',
    ])
    expect(result.byEntity.standards?.find((v) => v.key === 'meta_iec104_type')).toMatchObject({
      source: 'release',
      fields: ['code', 'name', 'description'],
      rows: release.meta_iec104_type,
    })
    expect(result.counts.meta_iec104_type).toBeUndefined()
    const current = pointCatalogViews(rows, undefined, { meta_iec104_type: [] }, release)
    expect(current.byEntity.standards?.find((v) => v.key === 'meta_iec104_type')).toMatchObject({
      source: 'current',
      rows: [],
    })
    expect(current.counts.meta_iec104_type).toBe(0)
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

it.each([false, true])(
  'redirects the retired resources tab to project settings (hasFarm=%s)',
  (hasFarm) => {
    const path = '#/admin/Config/resources'
    const result = previewRoute(path, hasFarm)
    expect(result).toMatchObject({ redirect: true, target: { page: 'Config' } })
    expect(result.target.configurationTab).toBeUndefined()
    expect(resolveAdminPreviewLocation(path).configurationTab).toBeUndefined()
  },
)
