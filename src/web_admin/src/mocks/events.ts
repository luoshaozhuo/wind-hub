import { http, HttpResponse } from 'msw'
import type { EnergyState } from '../domain/workbench'
import { deviceMonitorWindow, type DeviceMonitorAlarm } from '../domain/deviceOverview'
import { authorize, failure, once } from './authorization'
import { paginate } from './pagination'
import { monitoringFleet } from './monitoring'
import { useAccountPreview } from '../stores/accountPreview'
import { accountRoles } from '../domain/admin'

const root = '*/api/v1/'
const acknowledgments = new WeakMap<DeviceMonitorAlarm, { actor: string; comment: string }>()
const captures = new WeakMap<
  DeviceMonitorAlarm,
  { csv: string; from: string; to: string; gaps: string[] }
>()
const iso = (at: number) => new Date(at).toISOString()
// 演示数据中不同设备可能使用同一故障码，不能把故障码当作事件主键。
export function projectEvent(device: string, event: DeviceMonitorAlarm) {
  const id = encodeURIComponent(JSON.stringify([device, event.id, event.at]))
  const acknowledgedAt = event.level === 'warning' ? event.acknowledgedAt : null
  return {
    ...event,
    id,
    version: acknowledgedAt == null ? 1 : 2,
    recording_id: event.level === 'error' ? id : null,
  }
}
export function eventHandlers(energy: (farm: string) => Promise<EnergyState | undefined>) {
  async function entries(farm: string) {
    const state = await energy(farm)
    if (!state) return
    return [state, monitoringFleet(farm, state)]
      .flatMap((source) =>
        source.devices.flatMap((unit) =>
          unit.monitor.alarms
            .filter((e) => e.level !== 'info')
            .map((event) => {
              const { id, version, recording_id } = projectEvent(unit.id, event)
              const ack = acknowledgments.get(event)
              return {
                source,
                unit,
                event,
                row: {
                  id,
                  version,
                  recording_id,
                  farm_id: farm,
                  device_id: unit.id,
                  level: event.level,
                  message: event.message,
                  occurred_at: iso(event.at),
                  acknowledged_at:
                    event.level === 'warning' && event.acknowledgedAt != null
                      ? iso(event.acknowledgedAt)
                      : null,
                  recovered_at:
                    event.level === 'error' && event.recoveredAt != null
                      ? iso(event.recoveredAt)
                      : null,
                  acknowledged_by: ack?.actor ?? null,
                  comment: ack?.comment ?? null,
                },
              }
            }),
        ),
      )
      .sort((a, b) => b.event.at - a.event.at)
  }
  return [
    ...(['alarms', 'faults'] as const).map((kind) =>
      http.get(root + kind, async ({ request }) => {
        const denied = authorize(request, accountRoles)
        if (denied) return denied
        const q = new URL(request.url).searchParams
        const all = await entries(q.get('farm_id') ?? '')
        if (!all) return failure('风场不可用。', 404)
        const devices = q.getAll('device_ids')
        const start = q.has('from') ? Date.parse(q.get('from')!) : -Infinity
        const end = q.has('to') ? Date.parse(q.get('to')!) : Infinity
        if (!(start < end)) return failure('无效时间范围。')
        return paginate(
          request,
          all
            .filter(
              ({ event, row }) =>
                event.level === (kind === 'alarms' ? 'warning' : 'error') &&
                (!devices.length || devices.includes(row.device_id)) &&
                event.at >= start &&
                event.at < end &&
                (!q.has('level') || q.get('level') === row.level) &&
                (!q.has('acknowledged') ||
                  q.get('acknowledged') === String(!!row.acknowledged_at)) &&
                (!q.has('recovered') || q.get('recovered') === String(!!row.recovered_at)),
            )
            .map((i) => i.row),
        )
      }),
    ),
    http.get(root + 'alarms/:id', async ({ params, request }) => {
      const denied = authorize(request, accountRoles)
      if (denied) return denied
      const hit = (await entries(new URL(request.url).searchParams.get('farm_id') ?? ''))?.find(
        (i) => i.row.id === params.id && i.event.level === 'warning',
      )
      return hit ? HttpResponse.json(hit.row) : failure('告警不存在。', 404)
    }),
    http.post(root + 'alarms/:id/ack', ({ params, request }) =>
      once(request, async () => {
        const body = (await request.json()) as { farm_id: string; version: number; comment: string }
        if (
          !body ||
          Object.keys(body).some((k) => !['farm_id', 'version', 'comment'].includes(k)) ||
          typeof body.comment !== 'string' ||
          body.comment.length > 500 ||
          !body.farm_id
        )
          return failure('确认参数无效。')
        const hit = (await entries(body.farm_id))?.find((i) => i.row.id === params.id)
        if (!hit || hit.event.level !== 'warning') return failure('告警不存在。', 404)
        if (hit.row.version !== body.version || hit.event.acknowledgedAt != null)
          return failure('告警已变化，请刷新。', 409, 'CONFLICT')
        const denied = authorize(request)
        if (denied) return denied
        const actor = useAccountPreview().current!.id
        hit.event.acknowledgedAt = Date.now()
        acknowledgments.set(hit.event, { actor, comment: body.comment })
        return HttpResponse.json({
          id: params.id,
          version: body.version + 1,
          acknowledged_by: actor,
          acknowledged_at: iso(hit.event.acknowledgedAt),
        })
      }),
    ),
    ...(['recordings', 'files'] as const).map((kind) =>
      http.get(root + kind + '/:id', async ({ params, request }) => {
        const denied = authorize(request, accountRoles)
        if (denied) return denied
        const hit = (await entries(new URL(request.url).searchParams.get('farm_id') ?? ''))?.find(
          (i) => i.row.recording_id === params.id,
        )
        if (!hit) return failure('没有关联录波。', 404)
        const { unit, event, source } = hit
        let capture = captures.get(event)
        if (!capture) {
          const rows = deviceMonitorWindow(source.telemetry, unit.id, event.at, unit)
          const csv = [
            'time_utc,power_kw,reactive_kvar,wind_m_s',
            ...rows.map((r) => [iso(r.at), r.powerKw, r.reactiveKvar, r.windSpeed].join(',')),
          ].join('\r\n')
          capture = {
            csv,
            from: iso(rows[0].at),
            to: iso(event.at + 1000),
            gaps: rows
              .filter((r) => r.powerKw == null || r.reactiveKvar == null || r.windSpeed == null)
              .map((r) => iso(r.at)),
          }
          captures.set(event, capture)
        }
        const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(capture.csv))
        const sha256 = Array.from(new Uint8Array(digest), (v) =>
          v.toString(16).padStart(2, '0'),
        ).join('')
        const expires_at = iso(Date.now() + 60000)
        if (kind === 'files')
          return new HttpResponse(capture.csv, {
            headers: {
              'Content-Type': 'text/csv',
              'Cache-Control': 'private, no-store',
              ETag: '"' + sha256 + '"',
              Expires: new Date(expires_at).toUTCString(),
            },
          })
        return HttpResponse.json({
          id: params.id,
          device_id: unit.id,
          file_id: params.id,
          from: capture.from,
          to: capture.to,
          gaps: capture.gaps,
          sha256,
          expires_at,
        })
      }),
    ),
  ]
}
