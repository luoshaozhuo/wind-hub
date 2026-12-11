import { describe, expect, it } from 'vitest'
import { defaultPage, resolveLocation, workspaces } from '../src/domain/workspaces'

describe('device monitoring navigation', () => {
  it('opens the monitor directly from a top-level workspace', () => {
    const monitoring = workspaces.find(({ id }) => id === 'monitoring')!
    expect(monitoring.label).toBe('设备监控')
    expect(defaultPage(monitoring)).toBe('DeviceMonitor')
    expect(resolveLocation('#/monitoring/DeviceMonitor')).toEqual({
      workspace: monitoring,
      page: 'DeviceMonitor',
    })
  })

  it('keeps old bookmarks but removes the duplicate entry in tasks', () => {
    expect(resolveLocation('#/tasks/DeviceMonitor')).toEqual(
      resolveLocation('#/monitoring/DeviceMonitor'),
    )
    const { workspace, page } = resolveLocation('#/tasks')
    expect(page).toBe('Pipeline')
    expect(workspace.id).toBe('admin')
    expect(resolveLocation('#/tasks/Sinks')).toEqual(resolveLocation('#/admin/Sinks'))
    expect(resolveLocation('#/analysis').workspace.label).toBe('数据探索')
    expect(resolveLocation('#/benefits/BenefitRisk').page).toBe('BenefitRisk')
    expect(
      workspace.sections.some(({ pages }) => pages.some(([id]) => id === 'DeviceMonitor')),
    ).toBe(false)
  })
})
