import { http, HttpResponse } from 'msw'
import { energyStrategies, type EnergyOperation, type EnergyState } from '../domain/workbench'
import { applyEnergyOperation } from './energyConsole'
import { failure, once, sessionHeaders, authorize } from './authorization'
import { trialLocked } from './trials'

type Payload = {
  farm_id: string
  request_id: string
  scope?: string
  device_id?: string
  control_mode?: string
  channel?: string
  enabled?: boolean
  release?: boolean
  target?: Record<string, number>
  target_timestamp?: string
  expires_at?: string
  confirmation_id?: string
}
const allowed = (body: object, keys: string[]) => Object.keys(body).every((k) => keys.includes(k))
function decode(action: string, p: Payload): EnergyOperation | undefined {
  const common = ['farm_id', 'request_id', 'confirmation_id', 'control_mode', 'device_id']
  if (
    !p ||
    typeof p.request_id !== 'string' ||
    !p.request_id ||
    typeof p.farm_id !== 'string' ||
    !p.farm_id ||
    ('device_id' in p && (typeof p.device_id !== 'string' || !p.device_id))
  )
    return
  if (action === 'energy.enable') {
    if (!allowed(p, [...common, 'scope', 'channel', 'enabled']) || typeof p.enabled !== 'boolean')
      return
    const enabled = p.enabled
    if (
      p.scope === 'CONTROL_SCOPE_SERVICE' &&
      !('control_mode' in p) &&
      !('device_id' in p) &&
      p.channel === 'CONTROL_CHANNEL_BOTH'
    )
      return { action: 'set-enabled', enabled }
    if (p.scope === 'CONTROL_SCOPE_MODE' && !('device_id' in p)) {
      const strategy = energyStrategies.find(
        (s) => 'CONTROL_MODE_' + s.id.toUpperCase() === p.control_mode,
      )?.id
      if (
        strategy &&
        p.channel === 'CONTROL_CHANNEL_' + (strategy === 'avc' || strategy === 'pvr' ? 'Q' : 'P')
      )
        return { action: 'set-strategy', strategy, enabled }
    }
    if (
      p.scope === 'CONTROL_SCOPE_DEVICE' &&
      p.device_id &&
      !('control_mode' in p) &&
      (p.channel === 'CONTROL_CHANNEL_P' || p.channel === 'CONTROL_CHANNEL_Q')
    )
      return {
        action: 'set-device-enabled',
        channel: p.channel === 'CONTROL_CHANNEL_P' ? 'P' : 'Q',
        device: p.device_id,
        enabled,
      }
    return
  }
  if (
    !allowed(p, [...common, 'release', 'target', 'target_timestamp', 'expires_at']) ||
    typeof p.release !== 'boolean'
  )
    return
  const now = Date.now(),
    ts = Date.parse(p.target_timestamp ?? ''),
    expiry = Date.parse(p.expires_at ?? '')
  if (!(ts <= now + 1000 && ts < expiry && expiry > now && expiry - ts <= 30000)) return
  const channel =
    p.control_mode === 'CONTROL_MODE_AGC'
      ? 'P'
      : p.control_mode === 'CONTROL_MODE_AVC'
        ? 'Q'
        : undefined
  if (!channel) return
  if (p.release)
    return p.device_id && !('target' in p)
      ? { action: 'release-unit-target', device: p.device_id, channel }
      : undefined
  if (!p.target || Object.keys(p.target).length !== 1) return
  const target = p.target[channel === 'P' ? 'p_agc_kw' : 'q_avc_kvar']
  if (!Number.isFinite(target)) return
  return p.device_id
    ? { action: 'set-unit-target', device: p.device_id, target, channel }
    : { action: 'set-target', target, channel }
}
export function energyControlHandlers(
  load: (farm: string) => Promise<EnergyState | undefined>,
  version: () => string,
) {
  const checks = new Map<string, { signature: string; expiry: number }>()
  async function process(request: Request, action: string, preview: boolean) {
    const input = (await request.json()) as Payload & { payload: Payload }
    const p = preview ? input.payload : input
    if (
      !preview &&
      p?.confirmation_id &&
      (checks.get(p.confirmation_id)?.expiry ?? 0) <= Date.now()
    )
      return failure('控制核对已过期。', 409, 'CONFLICT')
    const op = decode(action, p)
    if (!op || (preview && 'confirmation_id' in p)) return failure('控制参数无效。')
    const { farm_id, request_id, confirmation_id } = p
    const state = await load(farm_id)
    if (!state) return failure('风场不可用。', 404)
    const denied = authorize(request)
    if (denied) return denied
    if (trialLocked(farm_id, state, version()) && !(op.action === 'set-enabled' && !op.enabled))
      return failure('主动试验期间禁止普通调节。', 409)
    const target = 'device' in op ? op.device : farm_id
    const unit = 'device' in op ? state.devices.find((u) => u.id === target) : undefined
    if ('device' in op && !unit) return failure('设备不属于当前风场。')
    const config_hash = version()
    const signature = JSON.stringify([
      sessionHeaders()['X-CSRF-Token'],
      action,
      farm_id,
      request_id,
      op,
      p.target_timestamp,
      p.expires_at,
      config_hash,
      state.enabled,
      state.automatic,
      state.strategies,
      state.controlDevices,
      state.targetKw,
      state.targetKvar,
      unit?.authorized,
      unit?.generationMode,
      unit?.monitor.limitKw,
      unit?.allocatedKw,
      unit?.allocatedKvar,
    ])
    const now = Date.now()
    for (const [id, c] of checks) if (c.expiry <= now) checks.delete(id)
    if (
      !preview &&
      (!confirmation_id ||
        checks.get(confirmation_id)?.signature !== signature ||
        request.headers.get('Idempotency-Key') !== request_id)
    )
      return failure('控制核对已失效。', 409, 'CONFLICT')
    const work = preview ? structuredClone(state) : state
    const error = applyEnergyOperation(work, op)
    if (error) return failure(error.message, error.status)
    if (preview) {
      const id = crypto.randomUUID()
      const expiry = Math.min(now + 30000, p.expires_at ? Date.parse(p.expires_at) : Infinity)
      checks.set(id, { signature, expiry })
      return HttpResponse.json({
        confirmation_id: id,
        expires_at: new Date(expiry).toISOString(),
        farm_id,
        request_id,
        targets: [target],
        config_hash,
      })
    }
    checks.delete(confirmation_id!)
    return HttpResponse.json({
      request_id,
      accepted: true,
      processed_at: new Date(now).toISOString(),
      ...('enabled' in op
        ? { effective_enabled: op.enabled }
        : { target_valid: !p.release, accepted_target: p.target }),
    })
  }
  return [
    http.post('*/api/confirmations', async ({ request }) => {
      const action = ((await request.clone().json()) as { action: string })?.action
      if (action !== 'energy.enable' && action !== 'energy.target') return
      return once(request, () => process(request, action, true))
    }),
    ...['enable', 'target'].map((kind) =>
      http.post('*/api/energy/' + kind, ({ request }) =>
        once(request, () => process(request, 'energy.' + kind, false)),
      ),
    ),
  ]
}
