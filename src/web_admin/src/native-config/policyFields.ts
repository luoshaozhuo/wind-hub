import type { Kind } from '../api/policies'
const definitions: Record<Kind, string> = {
  parameter: 'value=参数值# unit=单位 minimum=下限# maximum=上限# overridable=允许覆盖!',
  curve:
    'kind=曲线类型 x_unit=横轴单位 y_unit=纵轴单位 x=横坐标列表@ y=纵坐标列表@ interpolation=插值方式 outside=越界处理 condition_id=工况',
  signal:
    'role=语义角色 device_id=设备 point=业务点 operator=运算 unit=单位 max_skew_ms=最大时差(ms)#',
  state:
    'axis=状态轴 state=状态 vendor_code=厂家码 priority=优先级# logic=组合方式 conditions=条件列表@',
  quality:
    'test=检查项 purpose=用途 window_ms=窗口(ms)# limit=限值# unit=单位 action=处理方式 roles=角色列表@',
  alarm:
    'severity=等级 vendor=厂家 code=故障码 detector=检测方式 mask=位掩码# low=下限# high=上限# hysteresis=迟滞# assert_ms=确认(ms)# clear_ms=恢复(ms)# ack_required=需确认! maintenance_role=检修角色 recording_id=录波策略 logic=逻辑 children=子条件@ unit=单位 window_ms=窗口(ms)#',
  operation:
    'action=控制动作 output_role=输出角色 feedback_role=反馈角色 interlock_id=互锁策略 timeout_ms=超时(ms)# tolerance=容差# minimum=下限# maximum=上限# value=固定值# permit_role=权限角色 command_task_id=指令任务',
  recording:
    'roles=录波角色@ pre_ms=前窗(ms)# post_ms=后窗(ms)# sample_ms=采样周期(ms)# merge_ms=合并窗(ms)# max_ms=最大时长(ms)# retain_days=保留天数# quota_bytes=容量(B)#',
  resource:
    'infrastructure_id=基础设施 kind=服务类型 namespace=命名空间 db_index=Redis库号# key_prefix=键前缀 sink_id=实时目标 delivery_id=实时分发 ttl_ms=TTL(ms)# quota_bytes=容量(B)# rate_limit=每秒速率#',
  binding:
    'resource_id=逻辑资源 consumer=服务实例 purpose=用途 access=授权 credential_ref=凭据引用',
  basis:
    'document_key=文件编号 version=依据版本 title=标题 issuer=发布方 category=类别 region=区域 source_ref=来源',
  evaluator:
    'configuration_id=配置服务 hostname=主机 bind_host=监听地址 port=端口# queue_limit=队列容量# result_path=结果路径 energy_manager_id=能量管理 storage_id=存储服务',
  evaluation:
    'service_id=评价服务 rule_id=规则 kafka_delivery_id=可靠分发 start_on_boot=开机运行! target_scope=适用层级 target_ids=评价对象@ signal_bindings=测点绑定@ late_ms=迟到容差(ms)# period_zone=账期时区 price_source=价格来源',
  rule: 'basis_id=依据 clause_id=条款 algorithm_id=算法 algorithm_version=算法版本 parameters=算法参数@ thresholds=阈值条件组@ entry_conditions=入场条件组@ exemptions=豁免条件组@ pricing_strategy=计价方式 settlement=计量边界与账期@',
}
export function policyFields(kind: Kind) {
  return definitions[kind].split(' ').map((pair) => {
    const [key, label] = pair.split('=') as [string, string]
    const type = label.match(/[#@!]$/)?.[0] ?? ''
    return { key, label: type ? label.slice(0, -1) : label, type }
  })
}
export const examples: Record<string, string> = {
  settlement:
    '{"boundary":"meter","direction":"export","cycle":"month","currency":"CNY","bands":[{"from_ms":0,"to_ms":86400000,"lower_wh":0,"price_micro_minor":0}],"evidence_roles":["meter"]}',
  parameters: '[{"name":"limit","number":1,"unit":"kW"}]',
  thresholds:
    '{"group":{"mode":"all","terms":[{"predicate":{"variable":"power","comparison":"gt","threshold":{"number":0}}}]}}',
  signal_bindings:
    '[{"role":"meter","business_point_id":"power","device_id":"WTG01","unit":"kW","period_ms":1000,"max_gap_ms":3000}]',
}
