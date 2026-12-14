import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import DeviceStatusGrid from '../src/components/workbench/DeviceStatusGrid.vue'
import GenerationBoltIcon from '../src/components/workbench/GenerationBoltIcon.vue'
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
    attachTo: document.body,
    props: { units: [...demo.devices, ...state.devices].reverse(), frame, initialAt: at },
    global: {
      stubs: {
        ElIcon: { template: '<i><slot /></i>' },
        ElButton: { template: '<button><slot /></button>' },
        ElCard: { template: '<section><header><slot name="header" /></header><slot /></section>' },
      },
    },
  })
}
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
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
    expect(grid.get('.device-status-tile').findAll('.heat-indicator')).toHaveLength(3)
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
        unit('WTG-01', true, true, 0),
        unit('WTG-02', true, true, null),
        unit('WTG-03', true, false, null),
        unit('WTG-04', false, true, 500),
      ],
    })
    const summary = grid.get('header [aria-label="全场机组统计"]')
    expect(summary.findAll('li').map((entry) => entry.text())).toEqual([
      '故障0',
      '告警0',
      '失联1',
      '正常3',
      '并网2',
      '限功率1',
      '全场4台',
    ])
    const legend = grid.get('[aria-label="卡片状态图标"]')
    expect(legend.findAll('li').map((entry) => entry.text())).toEqual([
      '就地控制',
      '跟随全场',
      '中央监控',
      '并网',
      '停机',
      '发电',
      '限功率',
      '故障数',
      '告警数',
    ])
    const limitLamps = grid.findAll('.device-status-tile .heat-indicator-limit')
    expect(limitLamps).toHaveLength(1)
    expect(limitLamps[0]?.attributes('aria-label')).toBe('限功率')
    expect(grid.find('[aria-label="不限功率"]').exists()).toBe(false)
    const offline = grid.get('.device-status-tile[data-heat="offline"]')
    expect(offline.findAll('.heat-indicator')).toHaveLength(0)
    expect(grid.get('.heat-tile-head').find('.heat-readings').exists()).toBe(false)
    grid.unmount()
  })

  it('并网与运行状态独立，零事件与失联均不显示对应指示灯', async () => {
    const grid = mountGrid()
    const state = makeEnergyState(at)
    const seed = state.devices[0]!
    const makeUnit = (
      id: string,
      communicating: boolean,
      gridConnected: boolean,
      running: boolean,
      alarms: typeof seed.monitor.alarms = [],
    ) => ({
      ...seed,
      id,
      communicating,
      monitor: { ...seed.monitor, gridConnected, running, alarms },
    })
    await grid.setProps({
      units: [
        makeUnit('STOP', true, false, false),
        makeUnit('GEN', true, true, true, [
          { id: 'alarm', level: 'warning', message: '告警', at, acknowledgedAt: null },
        ]),
        makeUnit('ISLAND', true, false, true),
        makeUnit('LINK', true, true, false),
        makeUnit('OFF', false, true, true, [
          { id: 'fault', level: 'error', message: '故障', at, recoveredAt: null },
          { id: 'alarm', level: 'warning', message: '告警', at, acknowledgedAt: null },
        ]),
      ],
      frame: null,
    })
    const labels = (id: string) =>
      grid
        .findAll('.device-status-tile')
        .find((tile) => tile.get('.heat-device-id').text() === id)!
        .findAll('.heat-indicator')
        .map((icon) => icon.attributes('aria-label'))
    const statuses = (id: string) =>
      labels(id).filter((label) =>
        ['已并网', '未并网', '并网状态未知', '停机', '发电'].includes(label ?? ''),
      )
    expect(statuses('STOP')).toEqual(['停机'])
    expect(statuses('GEN')).toEqual(['已并网', '发电'])
    expect(statuses('ISLAND')).toEqual(['发电'])
    expect(statuses('LINK')).toEqual(['已并网', '停机'])
    expect(labels('STOP').some((label) => /故障|告警/.test(label))).toBe(false)
    expect(labels('GEN').filter((label) => /故障|告警/.test(label))).toEqual(['未确认告警 1 条'])
    expect(labels('OFF')).toEqual([])
    expect(grid.get('header [aria-label="全场机组统计"]').text()).toContain('失联1')
    grid.unmount()
  })

  it('宽屏显示四列十二台，缩窄后恢复三列九台', async () => {
    let width = 573
    let measure = () => {}
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
    vi.stubGlobal(
      'ResizeObserver',
      class {
        constructor(callback: () => void) {
          measure = callback
        }
        observe() {}
        disconnect() {}
      },
    )
    const grid = mountGrid()
    await grid.vm.$nextTick()
    const viewport = grid.get('.heat-viewport')
    expect(viewport.attributes('data-columns')).toBe('4')
    expect(viewport.findAll('.device-status-tile')).toHaveLength(12)
    expect(grid.get('[aria-label="当前页"]').text()).toBe('1 / 3')
    const generationLegend = grid.findAll('.heat-legend li').find((item) => item.text() === '发电')
    expect(generationLegend?.findComponent(GenerationBoltIcon).exists()).toBe(true)
    expect(grid.get('[aria-label="发电"]').findComponent(GenerationBoltIcon).exists()).toBe(true)
    width = 475
    measure()
    await grid.vm.$nextTick()
    expect(viewport.attributes('data-columns')).toBe('3')
    expect(viewport.findAll('.device-status-tile')).toHaveLength(9)
    expect(grid.get('[aria-label="当前页"]').text()).toBe('1 / 4')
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

  it('键盘焦点留在机组卡时不翻页，离开后继续自动播放', async () => {
    vi.useFakeTimers()
    const grid = mountGrid()
    const page = () => grid.get('[aria-label="当前页"]').text()
    const tile = grid.get<HTMLButtonElement>('.device-status-tile')
    tile.element.focus()
    await tile.trigger('keydown', { key: 'Tab' })
    await vi.advanceTimersByTimeAsync(35_000)
    expect(page()).toBe('1 / 4')
    expect(document.activeElement).toBe(tile.element)
    await tile.trigger('click')
    expect(grid.emitted('select')).toEqual([['WTG-06']])
    const next = grid.get<HTMLButtonElement>('button[aria-label="下一页机组"]')
    next.element.focus()
    await next.trigger('keydown', { key: 'Enter' })
    await next.trigger('click')
    expect(page()).toBe('2 / 4')
    await vi.advanceTimersByTimeAsync(35_000)
    expect(page()).toBe('2 / 4')
    next.element.blur()
    await vi.advanceTimersByTimeAsync(5000)
    expect(page()).toBe('3 / 4')
    grid.unmount()
  })

  it('额外机组不参与全场调度、故障告警均可溢出，失联读数仍为空', () => {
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
