import { http, HttpResponse } from 'msw'
import { authorize, failure, once } from './authorization'
const roles = [
  'energy-manager',
  'commander',
  'data-generator',
  'energy-evaluator',
  'sink',
  'web-server',
]
const farms = new Map<string, ReturnType<typeof init>>()
function init() {
  return {
    revision: crypto.randomUUID() as string,
    tasks: roles.map((role, i) => ({
      settings: { role, store: false, enabled: false, keep_days: 1095 },
      devices: ['WT01', 'WT02'],
      schema_id: i + 1,
      config_id: '1',
      fields: ['示例字段'],
      points: ['p_meas'],
      status_json: [],
    })),
  }
}
function read(farm: string) {
  if (!farms.has(farm)) farms.set(farm, init())
  return farms.get(farm)!
}
export const recordHandlers = [
  http.get(
    '*/api/run-records/tasks',
    ({ request }) =>
      authorize(request, ['管理员']) ??
      HttpResponse.json(read(new URL(request.url).searchParams.get('farm_id') ?? '')),
  ),
  http.post('*/api/run-records/tasks', ({ request }) =>
    once(request, async () => {
      const body = (await request.json()) as {
        farm_id: string
        role: string
        enabled: boolean
        keep_days: number
        store: boolean
        expected_revision: string
      }
      const catalog = read(body.farm_id)
      const task = catalog.tasks.find((t) => t.settings.role === body.role)
      if (!task || body.expected_revision !== catalog.revision)
        return failure('请刷新任务配置。', 409)
      task.settings.enabled = body.enabled
      task.settings.store = body.store
      task.settings.keep_days = body.keep_days
      catalog.revision = crypto.randomUUID()
      return HttpResponse.json(catalog)
    }, ['管理员']),
  ),
  http.get(
    '*/api/run-records',
    ({ request }) =>
      authorize(request, ['管理员']) ??
      HttpResponse.json({ items: [], written: '0', discarded: '0' }),
  ),
]
