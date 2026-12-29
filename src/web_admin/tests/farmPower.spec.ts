import { describe, expect, it } from 'vitest'
import { farmPolicy } from '../src/native-config/farmPower'

describe('全场功率来源', () => {
  it.each(['', '0801', '08011204080110011a030a0131'])('保留原始启动许可 %s', (raw) => {
    expect(farmPolicy(raw).source).toBe(0)
    const measurement = farmPolicy(raw, 1).hex
    expect(measurement).toBe(raw + '2001')
    const sum = farmPolicy(measurement, 2).hex
    expect(sum).toBe(raw + '2002')
    expect(farmPolicy(sum).source).toBe(2)
    expect(farmPolicy(sum, 0).hex).toBe(raw)
  })
  it.each(['2003', '20012002', '12ff', 'xx'])('拒绝错误策略 %s', (raw) => {
    expect(() => farmPolicy(raw)).toThrow()
  })
})
