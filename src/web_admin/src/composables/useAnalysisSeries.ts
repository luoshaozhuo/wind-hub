import { computed, type Ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import type { Selection, AnalysisSeries } from '../domain/exploration'

export function useAnalysisSeries(
  farm: string,
  selection: Ref<Selection>,
  enabled: () => boolean = () => true,
) {
  return useQuery({
    queryKey: computed(() => ['analysis-series', farm, { ...selection.value }]),
    enabled: computed(() => !!farm && enabled()),
    queryFn: async ({ signal }) => {
      const selected = { ...selection.value }
      const series = await resource<AnalysisSeries>(
        'exploration/series',
        { farm_id: farm, selection: selected },
        signal,
      )
      if (
        !series.source ||
        !series.datasetVersion ||
        !Array.isArray(series.samples) ||
        series.samples.length !== selected.length ||
        series.samples.some(
          (r, i) =>
            ![r.time, r.wind, r.power, r.load, r.model, r.regime].every(Number.isFinite) ||
            (i > 0 && r.time !== series.samples[i - 1].time + 1),
        )
      )
        throw Error('样本缺失或采样间隔不是 1 秒，请重新选择范围。')
      return series
    },
    retry: false,
    staleTime: Infinity,
    gcTime: 0,
  })
}
