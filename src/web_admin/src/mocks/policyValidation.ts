import { rows } from '../native-config/database'
import type { Database } from 'sql.js'
import type { Policy, Evidence } from '../api/policies'

export function validatePolicies(db: Database, all: Policy[], evidence: Record<string, Evidence>) {
  const index = new Map(all.map((p) => [p.id, p]))
  const path = new Set<string>(),
    done = new Set<string>()
  function visit(id: string) {
    if (done.has(id)) return
    const p = index.get(id)
    if (!p || path.has(id)) throw Error('策略引用缺失或形成环路 ' + id)
    path.add(id)
    for (const input of p.inputs) visit(input)
    path.delete(id)
    done.add(id)
  }
  for (const p of all) {
    const s = p.spec
    function check(condition: unknown, message: string) {
      if (!condition) throw Error(p.id + ' · ' + message)
    }
    check(
      p.scope === 'farm'
        ? p.object_id === p.farm_id
        : p.scope === 'model'
          ? rows(db, 'SELECT id FROM dev_model WHERE id=?', [p.object_id]).length
          : rows(db, 'SELECT id FROM inst_device WHERE farm_id=? AND id=?', [
              p.farm_id,
              p.object_id,
            ]).length,
      '适用对象无效',
    )
    check(new Set(p.inputs).size === p.inputs.length, '输入重复')
    visit(p.id)
    if (p.enabled)
      check(
        !all.some(
          (q) =>
            q !== p &&
            q.enabled &&
            q.scope === p.scope &&
            q.kind === p.kind &&
            q.object_id === p.object_id &&
            q.name === p.name &&
            p.from_ms < (q.to_ms ?? Infinity) &&
            q.from_ms < (p.to_ms ?? Infinity),
        ),
        '生效区间重叠',
      )
    if (p.kind === 'parameter')
      check(
        s.unit && Number(s.minimum) <= Number(s.value) && Number(s.value) <= Number(s.maximum),
        '参数值超出范围',
      )
    if (p.kind === 'curve') {
      const x = s.x as number[],
        y = s.y as number[]
      check(
        x?.length >= 2 &&
          y?.length === x.length &&
          x.every((v, i) => !i || v > x[i - 1]!) &&
          ['linear', 'step', 'loglog'].includes(String(s.interpolation)),
        '曲线坐标或插值方式无效',
      )
      if (s.interpolation === 'loglog')
        check(s.kind === 'S-N' && [...x, ...y].every((v) => v > 0), '仅正数 S-N 曲线支持双对数插值')
    }
    if (s.unit)
      check(
        rows(db, 'SELECT unit FROM meta_unit WHERE unit=?', [String(s.unit)]).length,
        '单位不存在',
      )
    if (p.kind === 'signal') {
      check(s.role && s.unit, '缺少角色或单位')
      if (s.point) {
        check(
          !p.inputs.length && s.device_id && (!s.operator || s.operator === 'direct'),
          '直接点不能含派生输入',
        )
        if (p.enabled) check(evidence[p.id]?.approved, '请先审核绑定')
      } else
        check(
          p.inputs.length &&
            p.inputs.every((k) => index.get(k)?.kind === 'signal') &&
            (['sum', 'mean', 'available_power'].includes(String(s.operator)) ||
              (['difference', 'ratio'].includes(String(s.operator)) && p.inputs.length === 2)),
          '派生操作或有序输入无效',
        )
    }
    if (p.kind === 'resource') {
      check(
        rows(db, 'SELECT id FROM inst_infrastructure WHERE id=? AND kind=?', [
          String(s.infrastructure_id),
          String(s.kind),
        ]).length,
        '基础设施类型不匹配',
      )
      if (s.kind === 'redis') {
        check(s.db_index != null && String(s.key_prefix ?? '').trim(), '请填写 Redis 库号及前缀')
        if (s.sink_id)
          check(
            rows(
              db,
              'SELECT t.id FROM task_delivery t JOIN inst_sink_ext_redis r ON r.sink_id=t.sink_id JOIN inst_dependency d ON d.sink_id=t.sink_id WHERE t.id=? AND t.sink_id=? AND r.db_index=? AND r.key_prefix=? AND d.infrastructure_id=?',
              [
                String(s.delivery_id),
                String(s.sink_id),
                Number(s.db_index),
                String(s.key_prefix),
                String(s.infrastructure_id),
              ],
            ).length,
            '实时 Redis 与目标或分发不一致',
          )
        else
          check(
            Number(s.ttl_ms) > 0 && Number(s.quota_bytes) > 0 && Number(s.rate_limit) > 0,
            '缓存需要 TTL、容量及速率限制',
          )
        check(
          !all.some(
            (q) =>
              q !== p &&
              q.kind === 'resource' &&
              q.spec.infrastructure_id === s.infrastructure_id &&
              q.spec.db_index === s.db_index &&
              !(
                s.sink_id &&
                q.farm_id === p.farm_id &&
                q.spec.sink_id === s.sink_id &&
                q.spec.key_prefix === s.key_prefix &&
                rows(
                  db,
                  'SELECT 1 FROM task_delivery a JOIN task_delivery b ON a.collector_task_id <> b.collector_task_id WHERE a.id=? AND b.id=?',
                  [String(s.delivery_id), String(q.spec.delivery_id)],
                ).length
              ) &&
              (String(q.spec.key_prefix).startsWith(String(s.key_prefix)) ||
                String(s.key_prefix).startsWith(String(q.spec.key_prefix))),
          ),
          'Redis 写入前缀重叠',
        )
      }
    }
    if (p.kind === 'binding')
      check(
        index.get(String(s.resource_id))?.kind === 'resource' &&
          s.consumer &&
          s.purpose &&
          ['read', 'write', 'publish', 'subscribe'].includes(String(s.access)),
        '资源授权无效',
      )
    if (p.kind === 'operation') {
      check(
        s.output_role &&
          s.output_role !== s.feedback_role &&
          s.interlock_id &&
          s.permit_role &&
          s.command_task_id &&
          Number(s.timeout_ms) > 0,
        '缺少命令、互锁、权限或独立反馈',
      )
      if (p.enabled)
        for (const id of [s.output_role, s.feedback_role])
          check(evidence[String(id)]?.approved, '控制与反馈需要审核')
    }
    if (p.kind === 'recording')
      check(
        Number(s.sample_ms) > 0 &&
          Number(s.max_ms) >= Number(s.pre_ms ?? 0) + Number(s.post_ms ?? 0) &&
          Number(s.retain_days) > 0 &&
          Number(s.quota_bytes) > 0,
        '录波窗口或容量无效',
      )
    if (p.kind === 'rule') {
      check(index.get(String(s.basis_id))?.kind === 'basis', '依据不在当前风场')
      const settlement = s.settlement as
        | { boundary: string; direction: string; cycle: string; currency: string; bands: unknown[] }
        | undefined
      if (settlement)
        check(
          ['import', 'export'].includes(settlement.direction) &&
            ['month', 'contract', 'day'].includes(settlement.cycle) &&
            settlement.currency &&
            settlement.bands?.length &&
            index.get(settlement.boundary)?.kind === 'signal',
          '请核对计量边界、币种、价格分段与账期',
        )
    }
    if (p.kind === 'evaluation') {
      const rule = index.get(String(s.rule_id))
      check(
        rule?.kind === 'rule' && index.get(String(s.service_id))?.kind === 'evaluator',
        '评价服务与规则必须同场',
      )
      if (p.enabled) {
        const billing = rule?.spec.settlement as { boundary: string } | undefined
        if (billing) check(evidence[billing.boundary]?.approved, '计量边界尚未审核')
        check(
          rows(
            db,
            "SELECT t.id FROM task_delivery t JOIN inst_sink s ON t.sink_id=s.id JOIN serv_collector c ON c.id=t.collector_id WHERE t.id=? AND c.farm_id=? AND t.data_level='business' AND t.delivery_mode='reliable' AND s.target_type='kafka'",
            [String(s.kafka_delivery_id), p.farm_id],
          ).length,
          '需要同场可靠 Kafka 业务值分发',
        )
      }
    }
  }
}
