export type TableFilters = Record<string, string[]>
export type TableSort = { prop: string; order: 'ascending' | 'descending' | null }
export type TableView = { filters?: TableFilters; sort?: TableSort }
export type TableFacet = { text: string; value: string }

const compareText = new Intl.Collator(undefined, { numeric: true }).compare

export function facetOptions(values: string[], label = (value: string) => value): TableFacet[] {
  return [...new Set(values)].sort(compareText).map((value) => ({
    value,
    text: label(value) || '（空）',
  }))
}

export function applyTableView<T>(
  rows: readonly T[],
  value: (row: T, prop: string) => string,
  filters: TableFilters,
  sort?: TableSort,
) {
  const active = Object.entries(filters).filter(([, values]) => values.length)
  const matches = rows.filter((row) =>
    active.every(([key, values]) => values.includes(value(row, key))),
  )
  if (sort?.order) {
    const direction = sort.order === 'ascending' ? 1 : -1
    matches.sort((a, b) => direction * compareText(value(a, sort.prop), value(b, sort.prop)))
  }
  return matches
}

// Reserve space separately from the cell value: sort and filter are independent controls.
export function tableHeaderMinWidth(label: string, preferred: number, controls = 0) {
  const title = Array.from(label).reduce(
    (width, char) => width + (/[^\x00-\x7f]/.test(char) ? 13 : 8),
    0,
  )
  return Math.max(preferred, 24 + title + controls * 19)
}
