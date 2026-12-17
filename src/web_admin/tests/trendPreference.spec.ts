// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest'
import { ref } from 'vue'
import { useTrendPreference } from '../src/composables/useTrendPreference'

describe('trend variable preferences', () => {
  afterEach(() => window.localStorage.clear())

  it('restores choices after recreating the view, scoped to farm and unit', () => {
    const scope = ref('farm-a/unit-1')
    const make = () => useTrendPreference(() => scope.value, ['P', 'Q', 'wind'], ['P', 'wind'])
    const first = make()
    first.value = ['Q']
    scope.value = 'farm-a/unit-2'
    expect(first.value).toEqual(['P', 'wind'])
    first.value = []
    scope.value = 'farm-b/unit-1'
    expect(first.value).toEqual(['P', 'wind'])
    scope.value = 'farm-a/unit-1'
    const restored = make()
    expect(restored.value).toEqual(['Q'])
    scope.value = 'farm-a/unit-2'
    expect(restored.value).toEqual([])
  })
})
