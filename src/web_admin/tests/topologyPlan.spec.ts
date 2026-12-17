import { describe, expect, it } from 'vitest'
import { sampleCompose, type Compose } from '../src/domain/composeDeployment'
import { defaultDeployment } from '../src/domain/deploymentPlan'
import type { Unit } from '../src/domain/overview'
import {
  editTopologyLink,
  instanceIdentity,
  linkBindings,
  topologyInstances,
} from '../src/domain/topologyPlan'

function setup() {
  const compose = sampleCompose()
  const services = compose.doc.services as Record<string, unknown>
  services['kafka-host-02'] = services.kafka
  compose.nodes[1].services.push('kafka-host-02')
  const unit = (hostname: string, hostId: string, runtime: Unit['runtime'] = 'running'): Unit => ({
    id: hostname + '@' + hostId,
    title: hostname,
    hostname,
    hostId,
    runtime,
    networks: [],
    manageable: true,
    deleteSupported: true,
    telemetry: null,
    info: [],
    health: null,
  })
  const sink = unit('sink', 'host-04')
  const kafka = unit('kafka-host-02', 'host-02', 'stopped')
  const original = unit('kafka', 'host-09', 'unknown')
  const units = [
    sink,
    kafka,
    original,
    unit('storage', 'host-05'),
    unit('gateway-g1', 'host-06'),
    unit('commander', 'host-08'),
  ]
  return { compose, units, sink, kafka, original, plan: defaultDeployment().plan }
}

describe('Mock topology connection editor', () => {
  it('binds a stopped but installed additional instance, never borrowing unknown instance state', () => {
    const { compose, units, sink, kafka, original, plan } = setup()
    expect(topologyInstances('kafka', units, compose)).toEqual([kafka])
    const from = instanceIdentity(sink, compose)
    const to = instanceIdentity(kafka, compose)
    const saved = editTopologyLink(compose, plan, units, 'sink-kafka', true, from, to)
    expect(linkBindings(saved)['sink-kafka']).toEqual({ from, to })
    expect(linkBindings(compose)).toEqual({})
    expect(() =>
      editTopologyLink(
        compose,
        plan,
        units,
        'sink-kafka',
        true,
        from,
        instanceIdentity(original, compose),
      ),
    ).toThrow('已安装')
  })

  it('rejects fixed routes and preserves the paired control chain', () => {
    const { compose, units, sink, kafka, plan } = setup()
    const identify = (name: string, value: Compose = compose) =>
      instanceIdentity(
        units.find(({ hostname }) => hostname === name)!,
        value,
      )
    expect(() =>
      editTopologyLink(
        compose,
        plan,
        units,
        'kafka-storage',
        true,
        identify(kafka.hostname),
        identify('storage'),
      ),
    ).toThrow('可选连接')
    const links = editTopologyLink(
      compose,
      plan,
      units,
      'g1-command',
      true,
      identify('gateway-g1'),
      identify('commander'),
    )
    expect(linkBindings(links)['dcems-g1']).toEqual({ from: 'dcems', to: identify('gateway-g1') })
    const removed = editTopologyLink(
      links,
      plan,
      units,
      'g1-command',
      false,
      identify('gateway-g1'),
      identify('commander'),
    )
    expect(removed.doc['x-wind-hub-links']).not.toContain('dcems-g1')
    expect(linkBindings(removed)).toEqual({})
    expect(() =>
      editTopologyLink(
        compose,
        { ...plan, links: ['sink-kafka', 'command-g2'] },
        units,
        'sink-kafka',
        false,
        identify(sink.hostname),
        identify(kafka.hostname),
      ),
    ).toThrow('Sink 至少')
  })
})
