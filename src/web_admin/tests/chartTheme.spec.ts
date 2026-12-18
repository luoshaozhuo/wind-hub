import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import HostResourceRings from '../src/components/overview/HostResourceRings.vue'
import { workbenchYGradient, workbenchTrendPalette } from '../src/utils/chartTheme'
import { readFileSync } from 'node:fs'
import { init } from 'echarts'

const tokens = readFileSync('src/styles/theme.css', 'utf8')

afterEach(() => {
  document.querySelector('#trend-test-tokens')?.remove()
})

describe('compact host metrics and trend colors', () => {
  it('uses one concentric resource gauge without converting missing readings to zero', async () => {
    const ring = mount(HostResourceRings, { props: { stale: true } })
    expect(ring.findAll('svg')).toHaveLength(1)
    expect(ring.findAll('.track')).toHaveLength(3)
    expect(ring.findAll('.arc')).toHaveLength(0)
    expect(ring.findAll('dd').map((value) => value.text())).toEqual(['—', '—', '—'])
    await ring.setProps({
      stale: false,
      resources: {
        cpu: 34,
        memory: 48,
        disk: 62,
        rxMbps: 0,
        txMbps: 0,
        sampledAt: '2026-12-13T00:00:00Z',
      },
    })
    expect(ring.findAll('dd').map((value) => value.text())).toEqual(['34.0%', '48.0%', '62.0%'])
    expect(ring.findAll('.arc').map((arc) => arc.attributes('stroke-dasharray'))).toEqual([
      '34 100',
      '48 100',
      '62 100',
    ])
  })

  it('renders only CPU and memory spark paths, without joining an unavailable interval', () => {
    const at = 60_000
    const ring = mount(HostResourceRings, {
      props: {
        stale: true,
        resources: {
          sampledAt: new Date(at).toISOString(),
          cpu: 34,
          memory: 48,
          disk: 61,
          rxMbps: 0,
          txMbps: 0,
          trend: [
            { at: 0, cpu: 36, memory: 47 },
            { at: 10_000, cpu: 29, memory: 50 },
            { at, cpu: 34, memory: 48 },
          ],
        },
      },
    })
    const plot = ring.get('.host-load-trends')
    expect(plot.attributes('aria-label')).toContain('最近一次可用')
    expect(plot.findAll('path')).toHaveLength(2)
    expect(plot.find('path').attributes('d')).toMatch(/^M.* L.* M/)
    expect(plot.find('text').exists()).toBe(false)
  })

  it('maps higher Y values to darker colors even if they appear out of time order', () => {
    const style = document.createElement('style')
    style.id = 'trend-test-tokens'
    style.textContent = tokens
    document.head.append(style)
    const palette = workbenchTrendPalette()
    expect(new Set(palette).size).toBe(6)
    const color = palette[0]!
    const data = [
      [1000, 900],
      [2000, 0],
      [3000, 450],
    ]
    const visual = workbenchYGradient(0, color, data)
    expect(visual).toMatchObject({ seriesIndex: 0, dimension: 1, min: 0, max: 900 })
    const measureFallback = vi
      .spyOn(HTMLCanvasElement.prototype, 'getContext')
      .mockReturnValue(null)
    const chart = init(null, undefined, { renderer: 'svg', ssr: true, width: 360, height: 240 })
    try {
      chart.setOption({
        visualMap: [visual],
        xAxis: { type: 'time' },
        yAxis: {},
        series: [{ type: 'line', data, showSymbol: false, itemStyle: { color } }],
      })
      const shade = (dataIndex: number) => {
        const style = chart.getVisual({ seriesIndex: 0, dataIndex }, 'color')
        return style
          .match(/\d+/g)
          .slice(0, 3)
          .reduce((a: number, b: string) => a + Number(b), 0)
      }
      expect(shade(0)).toBeLessThan(shade(2))
      expect(shade(2)).toBeLessThan(shade(1))
      expect(chart.renderToSVGString()).toContain('linearGradient')
    } finally {
      chart.dispose()
      measureFallback.mockRestore()
    }
  })
})

it('switches the generated palette in place and restores the selected mode', async () => {
  const { darkTheme, toggleTheme, applyTheme } = await import('../src/composables/theme')
  const initial = darkTheme.value
  try {
    applyTheme()
    toggleTheme()
    expect(document.documentElement.classList.contains('dark')).toBe(!initial)
    expect(localStorage.getItem('windhub.theme')).toBe(initial ? 'light' : 'dark')
    toggleTheme()
    expect(document.documentElement.classList.contains('dark')).toBe(initial)
  } finally {
    localStorage.removeItem('windhub.theme')
  }
})
