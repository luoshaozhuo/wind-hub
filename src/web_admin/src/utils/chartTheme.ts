// ECharts 共享基础主题：字体、字号、文本/轴线/分割线颜色与序列色板全部从
// Application Token / Element Plus CSS 变量读取，页面不再各自硬编码。
// 只提供公共属性（textStyle / tooltip 排版 / 轴线样式 / 色板）；
// series、axis 数据、legend 与业务 tooltip 仍由各页面自行定义。

function css(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

function px(name: string, fallback: number): number {
  const v = parseFloat(css(name))
  return Number.isFinite(v) ? v : fallback
}

/** 序列色板：按应用状态语义排序，供多序列图表取色。 */
export function chartPalette(): string[] {
  return [
    css('--app-action-primary'),
    css('--app-status-healthy'),
    css('--app-status-warning'),
    css('--app-status-fault'),
    css('--app-status-info'),
    css('--app-status-disabled'),
  ].filter(Boolean)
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
      textStyle: {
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
export function workbenchTrendPalette() {
  return Array.from({ length: 6 }, (_, i) => css('--app-trend-' + (i + 1)))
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

export function waveformTrendStroke(
  color: string,
  samples: ReadonlyArray<readonly (number | null)[]>,
) {
  let first: number | undefined
  for (const [, value] of samples) {
    if (value == null || !Number.isFinite(value)) continue
    if (first === undefined) first = value
    else if (value !== first) return verticalTrendStroke(color)
  }
  // A perfectly flat line has zero gradient height and needs a solid stroke.
  return color
}
