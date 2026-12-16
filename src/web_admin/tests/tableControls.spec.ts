import { describe, expect, it } from 'vitest'
import { tableHeaderMinWidth } from '../src/domain/tableControls'

describe('table header width', () => {
  it('reserves independent space for sorting and filtering a CJK title', () => {
    expect(tableHeaderMinWidth('原始单位', 86, 2)).toBe(114)
    expect(tableHeaderMinWidth('输出类型', 117, 2)).toBe(117)
  })

  it('does not reduce wider columns and accommodates long mixed titles', () => {
    expect(tableHeaderMinWidth('说明', 180, 2)).toBe(180)
    expect(tableHeaderMinWidth('大小（字节）', 108, 2)).toBe(140)
    expect(tableHeaderMinWidth('DB Hash', 80)).toBe(80)
  })
})
