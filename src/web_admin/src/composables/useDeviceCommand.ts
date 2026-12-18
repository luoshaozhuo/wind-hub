// 设备即时命令 feature：控制点选择、目标值构造、显式确认、写入与结果/回读。
// 成败判定、readback、Data/Trend 联动与日志全部在 backend service（§6）；
// 写操作后无论成败都刷新即时值与日志（与旧 sendDeviceCommand 一致）。
import { computed, ref, watch, type ComputedRef, type Ref } from 'vue'
import { feedback } from '../composables/feedback'
import { confirmChange } from './useEditGuard'
import { useConfigStore } from '../stores/config'
import { ApiError } from '../api/client'
import { onScopeDispose, shallowReactive } from 'vue'

const unresolved = shallowReactive(new Set<string>())
import { sendDeviceCommand } from '../api/devices'
import { queryClient } from '../api/queryClient'
import { qk } from '../api/queryKeys'
import { EMPTY } from '../utils/format'
import type { DataRow } from '../domain/deviceData'
import type { DeviceInst, PointDef } from '../domain/types'

export interface CommandOutcome {
  requested: number | boolean
  readback: string | number | boolean
  sentAt: string
  latency: number
  success: boolean
  error: string
  error_code: string
}

export function formatCommandValue(v: string | number | boolean) {
  return typeof v === 'boolean' ? (v ? 'true' : 'false') : v
}

export function useDeviceCommand(
  device: Ref<DeviceInst | null>,
  dataRows: ComputedRef<DataRow[]>,
  resolvedPoints: ComputedRef<PointDef[]>,
  options: { onSent?: () => void } = {},
) {
  const store = useConfigStore()
  let active = true
  onScopeDispose(() => {
    active = false
  })
  const cmdPoint = ref('')
  const cmdValue = ref(0)
  const cmdBool = ref(false)
  const sending = ref(false)
  const commandResult = ref<CommandOutcome | null>(null)

  const controlCandidates = computed(() =>
    dataRows.value.filter((r) => r.groups.includes('control')),
  )
  const currentControlRow = computed(() =>
    controlCandidates.value.find((r) => r.point_id === cmdPoint.value),
  )
  const cmdIsBool = computed(() => currentControlRow.value?.data_type === 'bool')

  watch(
    controlCandidates,
    (rows) => {
      if (!cmdPoint.value || !rows.some((r) => r.point_id === cmdPoint.value)) {
        cmdPoint.value = rows[0]?.point_id || ''
        cmdValue.value = Number(rows[0]?.value) || 0
        cmdBool.value = rows[0]?.value === true
      }
    },
    { immediate: true },
  )

  watch(cmdPoint, (id) => {
    const row = controlCandidates.value.find((r) => r.point_id === id)
    if (row) {
      cmdValue.value = Number(row.value) || 0
      cmdBool.value = row.value === true
    }
    commandResult.value = null
  })

  const identity = computed(() =>
    JSON.stringify([store.systemInfo.siteId, device.value?.device_id, cmdPoint.value]),
  )
  const blocked = computed(() => unresolved.has(identity.value))
  watch(
    identity,
    () => {
      commandResult.value = null
    },
    { flush: 'sync' },
  )
  function currentDefinition() {
    const point = resolvedPoints.value.find((p) => p.point_id === cmdPoint.value)
    return point
      ? JSON.stringify([device.value?.host, device.value?.port, device.value?.model, point])
      : undefined
  }
  async function sendCommand() {
    if (sending.value || blocked.value) return
    const row = currentControlRow.value
    const id = device.value?.device_id
    const key = identity.value
    const definition = currentDefinition()
    const target = cmdIsBool.value ? cmdBool.value : cmdValue.value
    if (
      !id ||
      !definition ||
      !row ||
      row.read_state !== 'success' ||
      !store.systemInfo.siteId ||
      store.dirty ||
      (typeof target !== 'boolean' && !Number.isFinite(target))
    ) {
      feedback.warning('请先核对风场、已生效配置、测点反馈和目标值。')
      return
    }
    const object = id + ' / ' + row.point_id
    sending.value = true
    try {
      const ok = await confirmChange(
        '下发指令至 ' + object,
        store.systemInfo.siteId +
          ' · ' +
          (row.variable_name || row.point_id) +
          '。当前反馈 ' +
          formatCommandValue(row.value) +
          ' ' +
          row.unit +
          '（' +
          row.updated_at +
          '），目标 ' +
          formatCommandValue(target) +
          ' ' +
          row.unit +
          '。将写入设备并请求回读。',
        '下发指令',
      )
      if (!ok || !active) return
      if (
        identity.value !== key ||
        currentDefinition() !== definition ||
        store.dirty ||
        blocked.value ||
        currentControlRow.value?.read_state !== 'success' ||
        currentControlRow.value.value !== row.value ||
        target !== (cmdIsBool.value ? cmdBool.value : cmdValue.value)
      ) {
        feedback.warning('控制对象、配置或反馈已改变，请重新核对。')
        return
      }
      commandResult.value = null
      unresolved.add(key)
      try {
        const outcome = await sendDeviceCommand(id, row.point_id, target)
        unresolved.delete(key)
        if (active && identity.value === key)
          commandResult.value = {
            requested: target,
            readback:
              typeof outcome.readback === 'string' ||
              typeof outcome.readback === 'boolean' ||
              (typeof outcome.readback === 'number' && Number.isFinite(outcome.readback))
                ? outcome.readback
                : EMPTY,
            sentAt: outcome.sent_at,
            latency: Math.round(outcome.latency_ms),
            success: outcome.success,
            error: outcome.error || outcome.readback_error || '',
            error_code: outcome.success ? '' : 'COMMAND_FAILED',
          }
        if (outcome.success) {
          feedback.success(object + ' 指令执行成功。回读结果请单独核对。')
          if (active && identity.value === key) options.onSent?.()
        } else feedback.error(object + ' 指令执行失败')
      } catch (error) {
        if (error instanceof ApiError && [400, 401, 403, 404, 422].includes(error.status)) {
          unresolved.delete(key)
          feedback.error(object + ' 指令被拒绝，请核对权限和参数。')
        } else feedback.warning(object + ' 执行结果未知，请核查运行日志及设备反馈，禁止重复下发。')
      } finally {
        void queryClient.invalidateQueries({ queryKey: qk.deviceData(id) })
        void queryClient.invalidateQueries({ queryKey: ['logs'] })
      }
    } finally {
      sending.value = false
    }
  }

  return {
    cmdPoint,
    cmdValue,
    cmdBool,
    sending,
    blocked,
    commandResult,
    controlCandidates,
    currentControlRow,
    cmdIsBool,
    sendCommand,
    formatCommandValue,
  }
}

export type DeviceCommandFeature = ReturnType<typeof useDeviceCommand>
