import { ref, watch, type Ref } from 'vue'

/** Paint the drawer shell before constructing data tables and opening SQLite. */
export function useDrawerContent(open: Ref<boolean>, key: Ref<string>) {
  const ready = ref(false)
  watch(
    [open, key],
    ([visible], _, onCleanup) => {
      ready.value = false
      if (!visible) return
      let second = 0
      const first = requestAnimationFrame(() => {
        second = requestAnimationFrame(() => {
          ready.value = true
        })
      })
      onCleanup(() => {
        cancelAnimationFrame(first)
        cancelAnimationFrame(second)
      })
    },
    { immediate: true },
  )
  return ready
}
