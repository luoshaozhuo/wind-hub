import type { Input } from './database'

export const cacheFields = [
  { name: 'buffer_max_bytes', title: '内存缓存上限', unit: 'MiB' },
  { name: 'buffer_seconds', title: '目标缓存时长', unit: '秒' },
  { name: 'snapshot_max_bytes', title: '快照目录上限', unit: 'MiB' },
  { name: 'max_age_seconds', title: '最长保留时间', unit: '秒' },
  { name: 'drain_timeout_ms', title: '退出排空时间', unit: '毫秒' },
] as const

const mib = 1048576

export function displayCache(data: Input): Input {
  return Object.fromEntries(
    cacheFields.map(({ name, unit }) => {
      const value = data[name]
      return [
        name,
        value && unit === 'MiB'
          ? (Number(value) / mib).toFixed(20).replace(/0+$/, '').replace(/\.$/, '')
          : (value ?? ''),
      ]
    }),
  )
}

// 配置库存整数字节，小数 MiB 不能被隐式截断。
export function encodeCache(input: Input): Input {
  const data: Input = {}
  for (const { name, unit, title } of cacheFields) {
    const raw = input[name]?.trim() ?? ''
    if (!/^\d+(?:\.\d+)?$/.test(raw) || raw.length > 40) throw Error(title + '格式错误')
    const [whole, part = ''] = raw.split('.')
    const numerator = BigInt(whole + part) * BigInt(unit === 'MiB' ? mib : 1)
    const scale = 10n ** BigInt(part.length)
    const value = numerator / scale
    if (numerator % scale || value < 1n || value > BigInt(Number.MAX_SAFE_INTEGER))
      throw Error(
        title + (unit === 'MiB' ? '须精确对应正整数字节且在安全范围内' : '须为有效正整数'),
      )
    data[name] = String(value)
  }
  if (Number(data.max_age_seconds) < Number(data.buffer_seconds))
    throw Error('最长保留时间不能小于目标缓存时长')
  return data
}
