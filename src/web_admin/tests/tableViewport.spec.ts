import { describe, expect, it } from 'vitest'
import { fitTableRows, pageWithPreviousFirstRow } from '../src/composables/useTableViewport'

describe('terminal table viewport', () => {
  it('shows all 13 dictionary rows in a taller pane rather than forcing a second page', () => {
    expect(fitTableRows(560, 36, 35, 0)).toBe(14)
    expect(fitTableRows(360, 36, 35, 0)).toBe(9)
  })

  it('reserves the horizontal rail and never counts a partly hidden last row', () => {
    expect(fitTableRows(494, 36, 35, 0)).toBe(13)
    expect(fitTableRows(494, 36, 35, 12)).toBe(12)
    expect(fitTableRows(40, 36, 35, 12)).toBe(1)
    expect(fitTableRows(20000, 36, 35, 12)).toBe(100)
  })

  it('keeps the old first visible row on the new page across a resize', () => {
    expect(pageWithPreviousFirstRow(3, 12, 20)).toBe(2)
    expect(pageWithPreviousFirstRow(3, 12, 8)).toBe(4)
  })
})
