import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import DeviceStatusGrid from '../src/components/workbench/DeviceStatusGrid.vue'
import { makeEnergyState } from '../src/mocks/energyConsole'
import { makeOverviewDemoFleet, extendOverviewDemoFrame } from '../src/mocks/deviceOverviewFleet'
import { latestOutstandingEvents, deviceMonitorReading } from '../src/domain/deviceOverview'
import { sampleEnergyFrame } from '../src/domain/energyTelemetry'

const at = 1_790_000_000_000
const mountGrid = () => {
  const state = makeEnergyState(at)
  const demo = makeOverviewDemoFleet(at)
  const frame = extendOverviewDemoFrame(sampleEnergyFrame(state.telemetry, at), demo)
  return mount(DeviceStatusGrid, {
    props: { units: [...demo.devices, ...state.devices].reverse(), frame, initialAt: at },
    global: {
      stubs: { ElIcon: true, ElButton: { template: '<button><slot /></button>' } },
    },
  })
}
afterEach(() => {
  vi.useRealTimers()
})

describe('设备总览机组轮播', () => {
  it('按类别及编号排序，单位直接显示，不使用 tooltip', async () => {
    const grid = mountGrid()
    await grid.vm.$nextTick()
    expect(
      grid
        .findAll('.heat-device-id')
        .map((node) => node.text())
        .slice(0, 2),
    ).toEqual(['WTG-06', 'WTG-13'])
    expect(grid.findAll('.device-status-tile')).toHaveLength(9)
    expect(grid.get('.device-status-tile').attributes('data-heat')).toBe('fault')
    expect(grid.get('.device-status-tile').findAll('.heat-indicator')).toHaveLength(5)
    expect(grid.get('.device-status-tile').findAll('.heat-reading')).toHaveLength(7)
    expect(grid.get('.device-status-tile [aria-label="未恢复故障 2 条"]').exists()).toBe(true)
    expect(grid.get('.device-status-tile').text()).toContain('kvar')
    expect(grid.get('.device-status-tile').text()).toContain('m/s')
    expect(grid.find('[role="tooltip"]').exists()).toBe(false)
    await grid.get('.device-status-tile').trigger('click')
    expect(grid.emitted('select')).toEqual([['WTG-06']])
    grid.unmount()
  })

  it('卡片图标全部有图例，汇总不把失联机组算作并网或限功率', async () => {
    const grid = mountGrid()
    const [seed] = makeEnergyState(at).devices
    const unit = (
      id: string,
      communicating: boolean,
      gridConnected: boolean,
      limitKw: number | null,
    ) => ({
      ...seed,
      id,
      communicating,
      monitor: { ...seed.monitor, gridConnected, limitKw },
    })
    await grid.setProps({
      units: [
        unit('WTG-01', true, true, 1000),
        unit('WTG-02', true, true, null),
        unit('WTG-03', true, false, null),
        unit('WTG-04', false, true, 500),
      ],
    })
    const legend = grid.get('[aria-label="卡片状态图标"]')
    expect(legend.findAll('li').map((entry) => entry.text())).toEqual([
      '就地控制',
      '跟随全场',
      '中央监控',
      '模式未知',
      '并网2',
      '限功率1',
      '故障数',
      '告警数',
    ])
    expect(grid.get('.heat-tile-head').find('.heat-readings').exists()).toBe(false)
    grid.unmount()
  })

  it('5 秒循环、手动切换后完整停留 30 秒，悬停和抽屉打开时不翻页', async () => {
    vi.useFakeTimers()
    const grid = mountGrid()
    const current = () => grid.get('[aria-label="当前页"]').text().split(' / ')[0]
    const click = (label: string) => grid.get(`button[aria-label="${label}"]`).trigger('click')
    await grid.vm.$nextTick()
    expect(current()).toBe('1')
    await vi.advanceTimersByTimeAsync(5000)
    expect(current()).toBe('2')
    await click('上一页机组')
    expect(current()).toBe('1')
    await vi.advanceTimersByTimeAsync(29_999)
    expect(current()).toBe('1')
    await vi.advanceTimersByTimeAsync(1)
    expect(current()).toBe('2')
    expect(grid.find('[aria-label="暂停自动轮播"]').exists()).toBe(false)
    await grid.get('.device-status-board').trigger('pointerenter', { pointerType: 'mouse' })
    await vi.advanceTimersByTimeAsync(35_000)
    expect(current()).toBe('2')
    await click('下一页机组')
    expect(current()).toBe('3')
    await grid.get('.device-status-board').trigger('pointerleave', { pointerType: 'mouse' })
    await grid.setProps({ suspended: true })
    await vi.advanceTimersByTimeAsync(10_000)
    expect(current()).toBe('3')
    await grid.setProps({ suspended: false })
    await vi.advanceTimersByTimeAsync(5000)
    expect(current()).toBe('3')
    await vi.advanceTimersByTimeAsync(15_000)
    expect(current()).toBe('4')
    expect(grid.findAll('.device-status-tile')).toHaveLength(5)
    await vi.advanceTimersByTimeAsync(5000)
    expect(current()).toBe('1')
    grid.unmount()
  })

  it('额外机组只读、故障告警均可溢出，失联读数仍为空', () => {
    const base = makeEnergyState(at)
    const demo = makeOverviewDemoFleet(at)
    const frame = extendOverviewDemoFrame(base.telemetry.initial, demo)
    expect(base.devices).toHaveLength(5)
    expect(
      demo.devices.every((unit) => !unit.ready && !unit.authorized.P && !unit.authorized.Q),
    ).toBe(true)
    expect(Object.keys(frame.units)).toHaveLength(32)
    expect(frame.farm[0]).toBe(
      (base.telemetry.initial.farm[0] ?? 0) + (demo.telemetry.initial.farm[0] ?? 0),
    )
    const allEvents = latestOutstandingEvents([...base.devices, ...demo.devices])
    expect(allEvents.faults.length).toBeGreaterThan(5)
    expect(allEvents.alarms.length).toBeGreaterThan(5)
    const offline = demo.devices.find((unit) => !unit.communicating)!
    expect(deviceMonitorReading(frame, offline.id, at, offline)).toMatchObject({
      powerKw: null,
      reactiveKvar: null,
      windSpeed: null,
      rotorRpm: null,
    })
  })
})
