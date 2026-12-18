import { trialLocked } from './trials'
import { http, HttpResponse } from 'msw'
import { authorize, failure, once, sessionHeaders } from './authorization'
import type { Command, CommandResult, MonitorOperation } from '../api/deviceOverview'
import {
  deviceControlMode,
  deviceControlReachable,
  deviceControlModes,
} from '../domain/deviceOverview'
import type { EnergyDevice, EnergyState } from '../domain/workbench'
import { monitoringFleet } from './monitoring'
import { applyEnergyOperation } from './energyConsole'

export function mockOperations(unit: EnergyDevice) {
  if (!deviceControlReachable(unit) || unit.quality !== 'GOOD') return {}
  const mode = deviceControlMode(unit)
  const remote = mode !== 'local'
  return {
    mode: 'demo.mode',
    ...(remote
      ? {
          ...(unit.monitor.running
            ? { stop: 'demo.stop', restart: 'demo.restart' }
            : { start: 'demo.start' }),
          limit: 'demo.limit',
          release: 'demo.release',
          ...(!unit.monitor.running && mode === 'central'
            ? { pitch: 'demo.pitch', yaw: 'demo.yaw' }
            : {}),
        }
      : {}),
  }
}
function operation(command: Command): MonitorOperation | undefined {
  const { device_id: device, operation_id: id, value } = command
  switch (id) {
    case 'demo.start':
    case 'demo.stop':
      if (value === null)
        return { device, action: 'set-unit-running', running: id === 'demo.start' }
      break
    case 'demo.restart':
      if (value === null) return { device, action: 'restart-unit' }
      break
    case 'demo.mode': {
      const mode = deviceControlModes.find((m) => m.id === value)
      if (mode) return { device, action: 'set-device-control-mode', mode: mode.id }
      break
    }
    case 'demo.release':
      if (value === null) return { device, action: 'set-unit-limit', limitKw: null }
      break
    case 'demo.limit':
      if (typeof value === 'number') return { device, action: 'set-unit-limit', limitKw: value }
      break
    case 'demo.pitch':
    case 'demo.yaw':
      if (typeof value === 'number')
        return {
          device,
          action: 'set-unit-angle',
          axis: id === 'demo.pitch' ? 'pitch' : 'yaw',
          degrees: value,
        }
  }
}
export function commandHandlers(
  energy: (farm: string) => Promise<EnergyState | undefined>,
  version: () => string,
) {
  const checks = new Map<string, { fingerprint: string; expires: number }>()
  const results = new Map<string, { session: string; result: CommandResult }>()
  async function perform(request: Request, preview: boolean) {
    const body = (await request.json()) as Record<string, unknown>
    const command = (preview ? body?.payload : body) as Command & { confirmation_id?: string }
    if (
      !command ||
      !command.farm_id ||
      !command.device_id ||
      !command.operation_id ||
      !command.config_hash ||
      Object.keys(command).some(
        (k) =>
          ![
            'farm_id',
            'device_id',
            'operation_id',
            'value',
            'expires_at',
            'config_hash',
            ...(preview ? [] : ['confirmation_id']),
          ].includes(k),
      )
    )
      return failure('设备操作参数错误。')
    if (preview && (body.farm_id !== command.farm_id || body.base_digest !== command.config_hash))
      return failure('核对范围错误。')
    const state = await energy(command.farm_id)
    const denied = authorize(request)
    if (denied) return denied
    if (!state) return failure('风场不可用。', 404)
    if (version() !== command.config_hash) return failure('配置版本已变化。', 409)
    if (trialLocked(command.farm_id, state, version()) && command.operation_id !== 'demo.stop')
      return failure('试验运行中，禁止普通设备调节。', 409)
    const extra = monitoringFleet(command.farm_id, state)
    const source = extra.devices.some((u) => u.id === command.device_id) ? extra : state
    const unit = source.devices.find((u) => u.id === command.device_id)
    if (!unit || !Object.values(mockOperations(unit)).includes(command.operation_id))
      return failure('当前设备不允许此操作。', 412)
    const op = operation(command)
    if (!op) return failure('指令值无效。')
    const now = Date.now()
    const expires = Date.parse(command.expires_at)
    if (!(expires > now && expires <= now + 60000)) return failure('指令有效期无效。', 409)
    const session = sessionHeaders()['X-CSRF-Token']
    const current = [
      deviceControlModes.find((m) => m.id === deviceControlMode(unit))?.label,
      unit.monitor.running ? '运行中' : '已停止',
      unit.monitor.limitKw == null ? '未限功率' : unit.monitor.limitKw + ' kW',
    ].join(' · ')
    const fingerprint = JSON.stringify([
      session,
      command.farm_id,
      unit.id,
      command.operation_id,
      command.value,
      expires,
      command.config_hash,
      current,
      unit.monitor.pitchDeg,
      unit.monitor.yawDeg,
    ])
    if (preview) {
      for (const [id, c] of checks) if (c.expires <= now) checks.delete(id)
      const confirmation_id = crypto.randomUUID()
      checks.set(confirmation_id, { fingerprint, expires })
      return HttpResponse.json({
        confirmation_id,
        expires_at: command.expires_at,
        farm_id: command.farm_id,
        version: command.config_hash,
        count: 1,
        targets: [
          {
            device_id: unit.id,
            operation_id: command.operation_id,
            current,
            observed_at: new Date(now).toISOString(),
          },
        ],
        diff: { value: command.value },
      })
    }
    if (
      !command.confirmation_id ||
      checks.get(command.confirmation_id)?.fingerprint !== fingerprint
    )
      return failure('控制条件或核对单已变化。', 409)
    checks.delete(command.confirmation_id)
    const error = applyEnergyOperation(source, op)
    if (error) return failure(error.message, error.status)
    const operation_id = request.headers.get('Idempotency-Key')!
    const command_id = crypto.randomUUID()
    const result = {
      command_id,
      device_id: unit.id,
      farm_id: command.farm_id,
      protocol_state: 'SUCCEEDED',
      feedback_state: 'UNKNOWN',
      state: 'SUCCEEDED',
    }
    results.set(operation_id, { session, result })
    return HttpResponse.json(
      {
        operation_id,
        state: 'ACCEPTED',
        items: [
          {
            target_id: unit.id,
            command_id,
            state: 'ACCEPTED',
            observed_at: new Date(now).toISOString(),
          },
        ],
      },
      { status: 202, headers: { Location: '/api/v1/operations/' + operation_id } },
    )
  }
  return [
    http.post('*/api/v1/confirmations', async ({ request }) => {
      if (((await request.clone().json()) as { action?: string })?.action !== 'commands') return
      return once(request, () => perform(request, true))
    }),
    http.post('*/api/v1/commands', ({ request }) => once(request, () => perform(request, false))),
    http.get('*/api/v1/operations/:id', ({ request, params }) => {
      const entry = results.get(String(params.id))
      if (!entry) return
      if (entry.session !== sessionHeaders()['X-CSRF-Token']) return failure('无访问权限。', 403)
      return (
        authorize(request) ??
        HttpResponse.json({
          operation_id: params.id,
          state: entry.result.state,
          items: [
            {
              target_id: entry.result.device_id,
              command_id: entry.result.command_id,
              state: entry.result.state,
            },
          ],
        })
      )
    }),
    http.get('*/api/v1/commands/:id', ({ request, params }) => {
      const entry = Array.from(results.values()).find((r) => r.result.command_id === params.id)
      if (
        !entry ||
        entry.session !== sessionHeaders()['X-CSRF-Token'] ||
        entry.result.farm_id !== new URL(request.url).searchParams.get('farm_id')
      )
        return failure('未找到指令。', 404)
      return authorize(request) ?? HttpResponse.json(entry.result)
    }),
  ]
}
