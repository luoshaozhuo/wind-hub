import { ref, watch, type Ref } from 'vue'

const MAX_PAGE_ROWS = 100
const MIN_ROW_HEIGHT = 35
const TABLE_EDGE = 2

export function fitTableRows(height: number, header: number, row: number, rail: number) {
  return Math.max(
    1,
    Math.min(MAX_PAGE_ROWS, Math.floor((height - header - rail - TABLE_EDGE) / row)),
  )
}

export function pageWithPreviousFirstRow(page: number, previousSize: number, nextSize: number) {
  return Math.floor(((page - 1) * previousSize) / nextSize) + 1
}

/** Opt in when this table and its pager are the last visible content in a pane. */
export function useTableViewport(page: Ref<number>, initialSize: number, enabled = () => true) {
  const tableViewport = ref<HTMLDivElement>()
  const tableHeight = ref<number>()
  const pageSize = ref(initialSize)
  const capacity = ref(0)
  let measured = initialSize
  watch(capacity, (value) => resizePage(value || measured), { flush: 'sync' })

  function resizePage(next: number) {
    if (next === pageSize.value) return
    page.value = pageWithPreviousFirstRow(page.value, pageSize.value, next)
    pageSize.value = next
  }

  watch(
    [tableViewport, enabled],
    ([region, active], _, cleanup) => {
      if (!active) {
        tableHeight.value = undefined
        measured = initialSize
        resizePage(capacity.value || measured)
        return
      }
      if (!region || typeof ResizeObserver === 'undefined') return
      const host = region.closest<HTMLElement>('.el-drawer__body, .el-dialog__body, .app-main')
      if (!host) return
      let frame = 0
      const cssSize = (value: string) => Number.parseFloat(value) || 0
      function measure() {
        frame = 0
        const table = region?.querySelector<HTMLElement>(':scope > .el-table')
        if (!region || !host || !table || !region.offsetWidth || !host.clientHeight) return
        const header = table.querySelector<HTMLElement>('.el-table__header-wrapper')
        const row = table.querySelector<HTMLElement>('.el-table__body .el-table__row')
        const headerHeight = header?.offsetHeight || MIN_ROW_HEIGHT
        const rowHeight =
          row?.getBoundingClientRect().height ||
          cssSize(getComputedStyle(table).getPropertyValue('--app-row-height')) ||
          MIN_ROW_HEIGHT
        const scroll = table.querySelector<HTMLElement>('.el-table__body-wrapper > .el-scrollbar')
        const rail = scroll
          ? cssSize(getComputedStyle(scroll).getPropertyValue('--app-table-scroll-rail'))
          : 0
        const foot = region.querySelector<HTMLElement>(':scope > .app-fit-table-footer')
        const footerHeight = Math.max(36, foot?.offsetHeight ?? 0)
        // Subtract the pane padding and the surrounding cards' bottom edges.
        let tail = 0
        for (let el = region.parentElement; el; el = el.parentElement) {
          const style = getComputedStyle(el)
          tail += cssSize(style.paddingBottom)
          if (el === host) break
          tail += cssSize(style.borderBottomWidth)
        }
        const top = region.getBoundingClientRect().top - host.getBoundingClientRect().top
        const available = Math.floor(host.clientHeight - top - host.scrollTop - tail - footerHeight)
        const height = Math.max(available, Math.ceil(headerHeight + rowHeight + rail + TABLE_EDGE))
        tableHeight.value = height
        measured = fitTableRows(height, headerHeight, rowHeight, rail)
        resizePage(capacity.value || measured)
      }
      function schedule() {
        if (!frame) frame = requestAnimationFrame(measure)
      }
      const resize = new ResizeObserver(schedule)
      // A toolbar wrapping or a banner appearing above the table can change its top edge.
      for (let el: Element | null = region; el; el = el.parentElement) {
        resize.observe(el)
        if (el === host) break
        for (
          let sibling = el.previousElementSibling;
          sibling;
          sibling = sibling.previousElementSibling
        )
          resize.observe(sibling)
      }
      // The column list, rows, or horizontal scrollbar can change when a new data view loads.
      const mutate = new MutationObserver(schedule)
      mutate.observe(region, { childList: true, subtree: true })
      window.addEventListener('resize', schedule)
      schedule()
      cleanup(() => {
        cancelAnimationFrame(frame)
        resize.disconnect()
        mutate.disconnect()
        window.removeEventListener('resize', schedule)
      })
    },
    { flush: 'post' },
  )

  return { tableViewport, tableHeight, pageSize, capacity }
}
