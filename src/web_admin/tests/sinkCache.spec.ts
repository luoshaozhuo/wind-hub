import { describe, expect, it } from 'vitest'
import { displayCache, encodeCache } from '../src/native-config/sinkCache'
import defaults from '../src/native-config/defaults.json'
describe('分发服务缓存配置', () => {
  const fields = displayCache(defaults.serv_sink)
  it('回读时保持字节精度', () => {
    expect(fields.buffer_max_bytes).toBe('128')
    const config = encodeCache({ ...fields, buffer_max_bytes: '128.5' })
    expect(config.buffer_max_bytes).toBe('134742016')
    expect(encodeCache(displayCache(config))).toEqual(config)
    expect(encodeCache(displayCache({ ...config, buffer_max_bytes: '1' })).buffer_max_bytes).toBe(
      '1',
    )
  })
  it.each(['0', '-1', '1e7', '0.1', 'NaN', '9007199254740992', ''])('拒绝非法容量 %s', (value) => {
    expect(() => encodeCache({ ...fields, buffer_max_bytes: value })).toThrow()
  })
  it('保留上限不得短于缓存目标', () => {
    expect(() => encodeCache({ ...fields, max_age_seconds: '59' })).toThrow()
  })
})
