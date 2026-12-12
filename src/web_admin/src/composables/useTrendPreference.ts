import { computed, shallowRef } from 'vue'

export function readTrendPreference<T extends string>(
  key: string,
  allowed: readonly T[],
  fallback: readonly T[],
): T[] {
  if (key)
    try {
      const stored: unknown = JSON.parse(window.localStorage.getItem(key) ?? 'null')
      if (Array.isArray(stored)) {
        const valid = allowed.filter((value) => stored.includes(value))
        if (valid.length || !stored.length) return valid
      }
    } catch {
      // Storage may be unavailable in the preview frame.
    }
  return [...fallback]
}

export function writeTrendPreference(key: string, values: readonly string[]) {
  if (key)
    try {
      window.localStorage.setItem(key, JSON.stringify(values))
    } catch {
      // The current selection stays available for the life of this view.
    }
}

export function useTrendPreference<T extends string>(
  scope: () => string,
  allowed: readonly T[],
  fallback: readonly T[] = allowed,
) {
  // One reactive entry per key; changes for an inactive turbine cannot overwrite the active one.
  const choices = shallowRef(new Map<string, T[]>())
  const key = computed(() => JSON.stringify(['wind-hub/trend-vars/v1', scope()]))
  return computed<T[]>({
    get: () => choices.value.get(key.value) ?? readTrendPreference(key.value, allowed, fallback),
    set: (values) => {
      const normalized = allowed.filter((value) => values.includes(value))
      choices.value = new Map(choices.value).set(key.value, normalized)
      writeTrendPreference(key.value, normalized)
    },
  })
}
