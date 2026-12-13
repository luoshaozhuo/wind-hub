import { afterEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import HostResourceRings from '../src/components/overview/HostResourceRings.vue'
import { waveformTrendStroke, workbenchTrendPalette } from '../src/utils/chartTheme'
import { readFileSync } from 'node:fs'

const tokens = readFileSync('src/styles/tokens/semantic.css', 'utf8')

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
    expect(ring.findAll('dd').map((value) => value.text())).toEqual(['34%', '48%', '62%'])
    expect(ring.findAll('.arc').map((arc) => arc.attributes('stroke-dasharray'))).toEqual([
      '34 100',
      '48 100',
      '62 100',
    ])
  })

  it('uses distinct token colors and keeps constant/empty signals on a solid stroke', () => {
    const style = document.createElement('style')
    style.id = 'trend-test-tokens'
    style.textContent = tokens
    document.head.append(style)
    const palette = workbenchTrendPalette()
    expect(palette.every((color) => /^#[0-9a-f]{6}$/i.test(color))).toBe(true)
    expect(new Set(palette).size).toBe(6)
    const color = palette[0]!
    expect(
      waveformTrendStroke(color, [
        [1, null],
        [2, 900],
        [3, 900],
      ]),
    ).toBe(color)
    expect(waveformTrendStroke(color, [])).toBe(color)
    expect(
      waveformTrendStroke(color, [
        [1, null],
        [2, 900],
        [3, 875],
      ]),
    ).toMatchObject({
      x: 0,
      y: 0,
      x2: 0,
      y2: 1,
      colorStops: [
        { offset: 0, color },
        { offset: 1, color: color + '99' },
      ],
    })
  })
})
