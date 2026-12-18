import { darkTheme } from '../composables/theme'
import type { TooltipComponentOption } from 'echarts'
import { formatMeasurement } from './format'

// ECharts 共享基础主题：字体、字号、文本/轴线/分割线颜色与序列色板全部从
// Application Token / Element Plus CSS 变量读取，页面不再各自硬编码。
// 只提供公共属性（textStyle / tooltip 排版 / 轴线样式 / 色板）；
// series、axis 数据、legend 与业务 tooltip 仍由各页面自行定义。

function css(name: string): string {
  // Track theme changes in computed chart options, including canvas-only charts.
  void darkTheme.value
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

function px(name: string, fallback: number): number {
  const v = parseFloat(css(name))
  return Number.isFinite(v) ? v : fallback
}

export function chartPalette(): string[] {
  return workbenchTrendPalette(10).filter(Boolean)
}

/** 图表公共属性：字体族、文本色、tooltip 排版与色板。 */
export function baseChartOption() {
  return {
    animation: false,
    color: chartPalette(),
    textStyle: {
      fontFamily: css('--app-font-family'),
      fontSize: px('--app-font-body', 12),
      color: css('--app-text-regular'),
    },
    tooltip: {
      trigger: 'axis' as const,
      confine: true,
      transitionDuration: 0,
      backgroundColor: css('--app-chart-tooltip-bg'),
      borderColor: css('--app-chart-tooltip-border'),
      textStyle: {
        color: css('--app-chart-tooltip-text'),
        fontFamily: css('--app-font-family'),
        fontSize: px('--app-font-body', 12),
      },
    },
  }
}

/** 类目/时间轴标签样式。 */
export function baseAxisLabel() {
  return { color: css('--app-text-muted'), fontSize: px('--app-font-caption', 10) }
}

/** 轴线样式。 */
export function baseAxisLine() {
  return { lineStyle: { color: css('--app-border') } }
}

/** 网格分割线样式。 */
export function baseSplitLine() {
  return { lineStyle: { color: css('--app-border-soft') } }
}

/** Shared time-series frame used by workbench views. */
export function workbenchTimeSeries(unit: string) {
  return {
    ...baseChartOption(),
    grid: { top: 38, left: 16, right: 18, bottom: 18, containLabel: true },
    xAxis: { type: 'time' as const, axisLabel: baseAxisLabel(), axisLine: baseAxisLine() },
    yAxis: {
      type: 'value' as const,
      name: unit,
      scale: true,
      axisLabel: baseAxisLabel(),
      splitLine: baseSplitLine(),
    },
  }
}

/** Shared visual profile for live and historical workbench waveforms. */
export function workbenchWaveform(unit: string, title?: string) {
  const base = workbenchTimeSeries(unit)
  return {
    ...base,
    grid: { ...base.grid, top: title ? 43 : 25, bottom: 22 },
    ...(title
      ? {
          title: {
            text: title,
            top: 0,
            left: 0,
            padding: 0,
            textStyle: {
              ...base.textStyle,
              fontSize: px('--app-font-label', 12),
              fontWeight: 'normal' as const,
            },
          },
        }
      : {}),
    xAxis: {
      ...base.xAxis,
      splitNumber: 3,
      axisLabel: { ...base.xAxis.axisLabel, hideOverlap: true, formatter: '{HH}:{mm}:{ss}' },
    },
    yAxis: {
      ...base.yAxis,
      nameLocation: 'end' as const,
      nameGap: 9,
      nameTextStyle: base.yAxis.axisLabel,
      splitNumber: 3,
    },
  }
}
export const waveformLine = { type: 'line' as const, connectNulls: false, lineStyle: { width: 2 } }

/** Project theme for the range navigator under a shared time-series chart. */
export function workbenchRangeColors() {
  return {
    backgroundColor: css('--app-bg-subtle'),
    fillerColor: css('--el-color-primary-light-8'),
    borderColor: css('--app-border'),
    handleStyle: {
      color: css('--app-bg-surface'),
      borderColor: css('--app-action-primary'),
    },
  }
}

export function workbenchTrendLegend(textStyle: ReturnType<typeof baseChartOption>['textStyle']) {
  return { type: 'scroll' as const, top: 0, textStyle }
}

/** Categorical colors for workbench trends, separate from status semantics. */
export function workbenchTrendPalette(count = 6) {
  return Array.from({ length: count }, (_, i) => css('--app-trend-' + ((i % 10) + 1)))
}

/** Fade the stroke along Y, without filling the area below a measurement. */
export function verticalTrendStroke(color: string) {
  return {
    type: 'linear' as const,
    x: 0,
    y: 0,
    x2: 0,
    y2: 1,
    colorStops: [
      { offset: 0, color },
      { offset: 1, color: /^#[\da-f]{6}$/i.test(color) ? color + '99' : color },
    ],
  }
}

export const trendLaneHeights = { compact: 70, standard: 82, tall: 106 } as const
export type TrendLaneHeight = keyof typeof trendLaneHeights

type TrendLane = { unit: string; color: string; min?: number; max?: number }

/** Separate Y lanes in one canvas, with matching time domains and one visible time ruler. */
export function workbenchTrendLanes(
  lanes: readonly TrendLane[],
  frame: {
    top: number
    height: number
    from?: number
    to?: number
    format?: string
    splitNumber?: number
    laneGap?: number
    axisInset?: number
  },
) {
  const bottom = 24
  const pitch = (frame.height - frame.top - bottom) / Math.max(1, lanes.length)
  const text = baseAxisLabel()
  const axisFormat = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 })
  const precise = new Intl.NumberFormat('en', { maximumFractionDigits: 3 })
  return {
    axisPointer: { link: [{ xAxisIndex: 'all' as const }] },
    grid: lanes.map((_, i) => ({
      left: 47 + (frame.axisInset ?? 0),
      right: 18,
      top: frame.top + pitch * i,
      height: pitch - (frame.laneGap ?? 18),
    })),
    xAxis: lanes.map((_, i) => ({
      gridIndex: i,
      type: 'time' as const,
      min: frame.from,
      max: frame.to,
      splitNumber: frame.splitNumber ?? 3,
      axisPointer: { snap: true },
      axisLabel: {
        ...text,
        show: i === lanes.length - 1,
        hideOverlap: true,
        formatter: frame.format ?? '{HH}:{mm}:{ss}',
      },
      axisTick: { show: i === lanes.length - 1 },
      axisLine: { ...baseAxisLine(), show: i === lanes.length - 1, onZero: false },
    })),
    yAxis: lanes.map(({ unit, color, min, max }, i) => ({
      gridIndex: i,
      offset: frame.axisInset,
      type: 'value' as const,
      name: unit,
      nameGap: frame.laneGap ? 8 : 3,
      min,
      max,
      scale: true,
      splitNumber: 2,
      nameTextStyle: { ...text, color },
      axisLabel: {
        ...text,
        color,
        hideOverlap: true,
        formatter: (v: number) => {
          const compact =
            Math.abs(v) >= 1000 && (min === undefined || max === undefined || max - min >= 1000)
          return (compact ? axisFormat : precise).format(v)
        },
      },
      axisLine: { show: true, onZero: false, lineStyle: { color: verticalTrendStroke(color) } },
      splitLine: baseSplitLine(),
    })),
  }
}

/** Styled after ECharts line-gradient: column 1 is the measured value, not the timestamp. */
export function workbenchYGradient(
  seriesIndex: number,
  color: string,
  samples: ReadonlyArray<readonly (number | null)[]>,
  range?: { min: number; max: number },
) {
  let min = range?.min ?? Infinity
  let max = range?.max ?? -Infinity
  if (!range) {
    for (const [, value] of samples) {
      if (value == null || !Number.isFinite(value)) continue
      min = Math.min(min, value)
      max = Math.max(max, value)
    }
  }
  if (!Number.isFinite(min) || !Number.isFinite(max)) [min, max] = [0, 1]
  else if (min === max) {
    const padding = Math.max(1, Math.abs(min) * 0.02)
    min -= padding
    max += padding
  }
  const light = /^#[\da-f]{6}$/i.test(color)
    ? '#' +
      (color.slice(1).match(/../g) ?? [])
        .map((hex) =>
          Math.round(parseInt(hex, 16) * 0.47 + 255 * 0.53)
            .toString(16)
            .padStart(2, '0'),
        )
        .join('')
    : color
  return {
    show: false,
    type: 'continuous' as const,
    seriesIndex,
    dimension: 1,
    min,
    max,
    inRange: { color: [light, color] },
  }
}

const tooltipTime = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})
const tooltipText = (value: string) =>
  value.replace(
    /[&<>"']/g,
    (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]!,
  )

/** Show one timestamp for the linked axis rows rather than repeating it per lane. */
export function workbenchLaneTooltip(unitsBySeries: readonly string[]): TooltipComponentOption {
  return {
    ...baseChartOption().tooltip,
    renderMode: 'html',
    confine: true,
    axisPointer: { type: 'line' },
    formatter(params) {
      const rows = (Array.isArray(params) ? [...params] : [params]).sort(
        (a, b) => (a.seriesIndex ?? 0) - (b.seriesIndex ?? 0),
      )
      const first = rows[0]?.value
      const at = Array.isArray(first) ? first[0] : undefined
      return [
        typeof at === 'number' && Number.isFinite(at) ? tooltipTime.format(at) : '',
        ...rows.map((row) => {
          const value = Array.isArray(row.value) ? row.value[1] : undefined
          const label = tooltipText(row.seriesName || '')
          const unit = tooltipText(unitsBySeries[row.seriesIndex ?? -1] ?? '')
          const formatted =
            typeof value === 'number' && Number.isFinite(value)
              ? formatMeasurement(value, 7) + ' ' + unit
              : '—'
          return (
            (typeof row.marker === 'string' ? row.marker : '') +
            label +
            ' &nbsp; <strong>' +
            formatted +
            '</strong>'
          )
        }),
      ]
        .filter(Boolean)
        .join('<br>')
    },
  }
}
