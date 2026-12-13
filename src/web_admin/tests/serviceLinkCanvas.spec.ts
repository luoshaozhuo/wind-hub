import { shallowMount } from '@vue/test-utils'
import { Controls, VueFlow } from '@xyflow/vue'
import { expect, it } from 'vitest'
import ServiceLinkCanvas from '../src/components/overview/ServiceLinkCanvas.vue'
import type { LinkView } from '../src/domain/linkViewCache'

const service = (id: string, role: string): LinkView['nodes'][number] => ({
  id,
  role,
  title: id,
  detail: '',
  status: '运行中',
  endpoint: false,
  hostname: id,
  ips: [],
  tone: 'success',
})

it('keeps topology geometry stable during observation updates and uses the native view controls', async () => {
  const snapshot: LinkView = {
    nodes: [service('nats', 'nats'), service('sink', 'sink')],
    links: [{ id: 'nats-sink', from: 'nats', to: 'sink', state: 'reachable', kind: 'data' }],
  }
  const chart = shallowMount(ServiceLinkCanvas, {
    props: { snapshot, cached: false },
    global: { stubs: ['el-card', 'el-tag'], renderStubDefaultSlot: true },
  })
  const flow = chart.getComponent(VueFlow)
  const original = flow.props('nodes')
  const controls = chart.getComponent(Controls)
  expect(flow.props('fitView')).toBe(true)
  expect(controls.props()).toMatchObject({ position: 'top-left', showInteractive: false })
  expect(chart.text()).not.toContain('适配窗口')
  await chart.setProps({
    snapshot: {
      nodes: snapshot.nodes.map((node) => ({ ...node, status: '未检测', tone: 'info' })),
      links: snapshot.links.map((link) => ({ ...link, state: 'not-checked' })),
    },
  })
  expect(flow.props('nodes')).toBe(original)
  expect(flow.props('edges')).toMatchObject([{ class: 'edge-not-checked' }])
})
