import { Reader } from 'protobufjs/minimal'

export const farmPowerOptions = [
  { value: 1, label: '测量' },
  { value: 2, label: '求和' },
  { value: 0, label: '梯度' },
] as const

// 仅编辑 EnergyStartupControlPolicy 的第 4 个字段，逐字节保留启动许可。
export function farmPolicy(hex: string | null | undefined, next?: number) {
  const raw = hex ?? ''
  if (!/^(?:[\da-f]{2})*$/i.test(raw)) throw Error('启动策略应为十六进制编码')
  const reader = Reader.create(Uint8Array.from(raw.match(/../g) ?? [], (s) => parseInt(s, 16)))
  let source = 0
  let prefix = raw
  while (reader.pos < reader.len) {
    const offset = reader.pos
    const tag = reader.uint32()
    if (tag === 32) {
      source = reader.uint32()
      if (reader.pos !== reader.len || (source !== 1 && source !== 2))
        throw Error('全场功率来源配置无效')
      prefix = raw.slice(0, offset * 2)
      break
    }
    if (![8, 18, 26].includes(tag)) throw Error('启动策略字段无效')
    reader.skipType(tag & 7)
  }
  const value = next ?? source
  if (!farmPowerOptions.some((item) => item.value === value)) throw Error('请选择全场功率来源')
  return { source, hex: value === 0 ? prefix : prefix + '200' + value }
}
