import type { Summary } from '../api/evaluations'
function cell(value: unknown) {
  const s = String(value ?? '')
  const text = typeof value === 'string' && /^\s*[=+@-]/.test(s) ? "'" + s : s
  return '"' + text.replace(/"/g, '""') + '"'
}
export function evaluationCsv(items: Summary[]) {
  return (
    '\uFEFF' +
    [
      [
        '风场',
        '结果ID',
        '任务',
        '对象层级',
        '对象',
        '开始时间 UTC',
        '结束时间 UTC',
        '规则',
        '版本',
        '事件类型',
        '有效样本',
        '预期样本',
        '原判',
        '有效判定',
        '原因',
        '来源',
        '算法摘要',
        '指标 JSON',
      ],
      ...items.map((r) => [
        r.key.farm_id,
        r.key.result_id,
        r.task_id,
        r.target_scope,
        r.target_id,
        r.window.start,
        r.window.end,
        r.rule_id,
        r.basis_version,
        r.event_type,
        r.sample_count,
        r.expected_count,
        r.original_verdict,
        r.effective_verdict,
        r.reason,
        r.source,
        r.algorithm_hash,
        JSON.stringify(r.metrics),
      ]),
    ]
      .map((r) => r.map(cell).join(','))
      .join('\r\n')
  )
}
