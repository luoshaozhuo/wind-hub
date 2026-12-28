import { computed, ref, type Ref } from 'vue'
import { resource } from '../api/resource'
import { ApiError } from '../api/client'
import {
  prepareCommand,
  type MonitorOperation,
  type CommandResult,
  type MonitorSnapshot,
} from '../api/deviceOverview'
import { confirmChange } from './useEditGuard'
import { feedback } from './feedback'
import { useSession } from '../stores/session'

const outstanding = ref(new Map<string, string>())
const outcomes = ref(new Map<string, CommandResult>())
type Receipt = { operation_id: string; items: { target_id: string; command_id: string }[] }
export function useMonitorCommand(
  farm: string,
  device: Ref<string>,
  current: () => MonitorSnapshot | undefined,
  context: (id: string) => string | undefined,
  refresh: () => Promise<unknown>,
) {
  const account = useSession()
  const key = computed(() => JSON.stringify([account.current?.id, farm, device.value]))
  const pending = computed(() => outstanding.value.get(key.value))
  const outcome = computed(() => outcomes.value.get(key.value))
  const sending = ref(false)
  async function verify(scope: string, id: string, op: string) {
    const receipt = await resource<Receipt>(`operations/${encodeURIComponent(op)}`)
    const command = receipt.items.find((i) => i.target_id === id)?.command_id
    if (receipt.operation_id !== op || !command) throw Error('指令受理状态待核对。')
    const result = await resource<CommandResult>(
      `commands/${encodeURIComponent(command)}?${new URLSearchParams({ farm_id: farm })}`,
    )
    if (result.command_id !== command || result.device_id !== id || result.farm_id !== farm)
      throw Error('回执范围不符。')
    outcomes.value.set(scope, result)
    if (
      [
        'SUCCEEDED',
        'FAILED',
        'REJECTED',
        'EXPIRED',
        'CANCELLED',
        'INTERRUPTED',
        'TIMEOUT',
      ].includes(result.operation_state)
    )
      outstanding.value.delete(scope)
    if (scope === key.value) await refresh()
  }
  async function reconcile() {
    if (!pending.value || sending.value) return
    sending.value = true
    try {
      await verify(key.value, device.value, pending.value)
    } catch (e) {
      feedback.warning((e as Error).message)
    } finally {
      sending.value = false
    }
  }
  async function submit(operation: MonitorOperation, label: string) {
    const scope = key.value
    const id = operation.device
    const before = context(id)
    const snapshot = current()
    if (!before || !snapshot || pending.value || sending.value || device.value !== id) return
    sending.value = true
    try {
      const { payload, check, target } = await prepareCommand(snapshot, operation)
      const valid = () =>
        scope === key.value &&
        current()?.config_hash === payload.config_hash &&
        context(id) === before &&
        !pending.value
      if (!valid()) return
      if (
        !(await confirmChange(
          label,
          '风场 ' +
            farm +
            '，仅影响 ' +
            id +
            '。当前 ' +
            target.current +
            '，采样时间 ' +
            target.observed_at +
            '。',
          label,
        ))
      )
        return
      if (
        !valid() ||
        !(Math.min(Date.parse(check.expires_at), Date.parse(payload.expires_at)) > Date.now())
      )
        throw Error('控制条件已变化或确认过期，请重新核对。')
      const op = crypto.randomUUID()
      outstanding.value.set(scope, op)
      outcomes.value.delete(scope)
      try {
        await resource(
          'commands',
          { ...payload, confirmation_id: check.confirmation_id },
          undefined,
          'POST',
          op,
        )
      } catch (e) {
        if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 408)
          outstanding.value.delete(scope)
        throw e
      }
      await verify(scope, id, op)
    } catch (e) {
      if (scope === key.value) {
        if (pending.value) feedback.warning('指令结果未知，请核对原操作。')
        else feedback.error((e as Error).message)
      }
    } finally {
      sending.value = false
    }
  }
  return { pending, outcome, reconcile, submit, sending }
}
