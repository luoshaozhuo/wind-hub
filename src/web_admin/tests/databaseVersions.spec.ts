// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { emptyDraftRows } from '../src/domain/configDraftSchema'
import type { FarmDraft } from '../src/native-config/configDraft'
import {
  archiveDatabase,
  farmVersions,
  notifyModules,
  moduleVersionStatus,
  pushCurrentDatabase,
  preserveCurrent,
  pushVersion,
  refreshDatabaseVersions,
  serviceVersion,
} from '../src/mocks/databaseVersions'

const db = (hash: string): FarmDraft => ({
  version: '当前 DB',
  hash,
  bytes: btoa(hash),
  records: 0,
  tables: 1,
  rows: emptyDraftRows(),
})
const fixture = [
  { id: 'host1/collector', host: 'host1', module: 'Collector', ready: true, reason: '已加载' },
  { id: 'host2/gateway', host: 'host2', module: 'Gateway', ready: false, reason: '主机离线' },
]
describe('versioned configuration promotion', () => {
  it('keeps edits, pushed bytes, and module confirmation distinct through restart', () => {
    const local = db('hash')
    const initial = archiveDatabase('east', local, 'initial', '当前')
    local.hash = 'changed'
    expect(initial.database.hash).toBe('hash')
    expect(() => pushVersion('east', initial.id, false)).toThrow('不可用')
    expect(serviceVersion('east')).toBeUndefined()
    expect(() => notifyModules('east', initial.id, true, fixture)).toThrow('尚未确认')
    pushVersion('east', initial.id, true)
    expect(farmVersions('east').loaded).toEqual({})
    notifyModules('east', initial.id, true, fixture)
    expect(farmVersions('east').loaded).toEqual({ 'host1/collector': 'hash' })
    const updated = archiveDatabase('east', db('updated-hash'), 'updated', '当前')
    pushVersion('east', updated.id, true)
    refreshDatabaseVersions()
    expect(serviceVersion('east')?.id).toBe(updated.id)
    expect(farmVersions('east').loaded['host1/collector']).toBe(initial.id)
    expect(farmVersions('west').loaded).toEqual({})
    expect(() => notifyModules('east', initial.id, true, fixture)).toThrow('尚未确认')
    expect(() => notifyModules('east', updated.id, false, fixture)).toThrow('不可用')
    const retried = fixture.map((t) => ({ ...t, ready: true }))
    expect(
      notifyModules('east', updated.id, true, retried).every((t) => t.state === 'confirmed'),
    ).toBe(true)
    expect(serviceVersion('east')?.database.bytes).toBe(btoa('updated-hash'))
  })
  it('protects the current DB before reselecting without updating the server version', () => {
    const initial = archiveDatabase('farm-switch', db('saved'), 'initial', '当前')
    const pending = db('pending')
    preserveCurrent('farm-switch', pending)
    expect(farmVersions('farm-switch').versions.map((v) => v.id)).toEqual(['pending', initial.id])
    expect(serviceVersion('farm-switch')).toBeUndefined()
  })
  it('separates local edits, notified versions, runtime outages and replaced instances', () => {
    const farm = 'runtime-status'
    const collector = fixture[0]!
    pushCurrentDatabase(farm, db('a'), true)
    expect(moduleVersionStatus(collector, farmVersions(farm), 'a').status).toBe('待通知加载')
    notifyModules(farm, 'a', true, [collector])
    expect(moduleVersionStatus(collector, farmVersions(farm), 'b')).toMatchObject({
      status: '沿用已发布配置',
      loaded: 'a',
      matches: true,
    })
    const stopped = { ...collector, ready: false, reason: '已停止' }
    expect(notifyModules(farm, 'a', true, [stopped])[0]?.state).toBe('unavailable')
    expect(moduleVersionStatus(stopped, farmVersions(farm), 'a')).toMatchObject({
      status: '仅上次确认',
      loaded: 'a',
      matches: false,
    })
    pushCurrentDatabase(farm, db('b'), true)
    expect(moduleVersionStatus(collector, farmVersions(farm), 'b')).toMatchObject({
      status: '待通知加载',
      loaded: 'a',
      matches: false,
    })
    const replacement = { ...collector, id: collector.id + '/new-install' }
    expect(moduleVersionStatus(replacement, farmVersions(farm), 'b').loaded).toBe('—')
    notifyModules(farm, 'b', true, [replacement])
    expect(moduleVersionStatus(replacement, farmVersions(farm), 'b').status).toBe('已确认')
  })
})
