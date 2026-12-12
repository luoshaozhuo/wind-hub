import { computed, effectScope, nextTick, ref } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { energyRecordingCsv, useEnergyRecording } from '../src/composables/useEnergyRecording'

const frameAt = (at: number) => ({
  at,
  farm: [4250, 300, 7.9, 12, null, 280],
  units: { 'WTG-01': [1500, 100, 8], 'WTG-02': [null, null, null] },
})

afterEach(() => vi.useRealTimers())

describe('全场录波', () => {
  it('保留完整录波，设定时长到期后切换为回看', async () => {
    vi.useFakeTimers()
    const scope = effectScope()
    const controls = scope.run(() => useEnergyRecording('duration-qa', frameAt, ref(true)))!
    await controls.start()
    expect(controls.recording.value).toBe(true)
    expect(controls.frames.value).toHaveLength(1)
    const renderedFrames = computed(() => controls.frames.value)
    const renderedLength = computed(() => renderedFrames.value.length)
    expect(renderedLength.value).toBe(1)
    vi.advanceTimersByTime(1000)
    expect(renderedLength.value).toBe(2)
    vi.advanceTimersByTime(59_000)
    expect(controls.recording.value).toBe(false)
    expect(controls.reviewing.value).toBe(true)
    expect(controls.frames.value).toHaveLength(60)
    expect(
      controls.frames.value[controls.frames.value.length - 1]!.at - controls.frames.value[0]!.at,
    ).toBe(59_000)
    scope.stop()
  })

  it('离开页面停止录波，只在同一风场回看', async () => {
    vi.useFakeTimers()
    const active = ref(true)
    const scope = effectScope()
    const farm = 'farm-a-qa'
    const controls = scope.run(() => useEnergyRecording(farm, frameAt, active))!
    await controls.start()
    vi.advanceTimersByTime(2000)
    active.value = false
    await nextTick()
    expect(controls.recording.value).toBe(false)
    const next = effectScope()
    const [same, other] = next.run(() => [
      useEnergyRecording(farm, frameAt, ref(true)),
      useEnergyRecording('farm-b-qa', frameAt, ref(true)),
    ])!
    expect(same.frames.value).toHaveLength(3)
    expect(other.frames.value).toHaveLength(0)
    next.stop()
    scope.stop()
  })

  it('导出全场和全部机组数据，缺失值不填零', () => {
    const csv = energyRecordingCsv('farm-test', [frameAt(0)])
    expect(csv).toContain('"active_power_command","","kW","mock"')
    expect(csv).toContain('"reactive_power_command","280","kvar","mock"')
    expect(csv).toContain('"turbine","WTG-02","active_power","","kW","mock"')
    expect(csv.split('\r\n')).toHaveLength(13)
  })
})
