// @vitest-environment jsdom

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { readLinkView, writeLinkView, type LinkView } from '../src/domain/linkViewCache'

const sample: LinkView = {
  nodes: [
    {
      id: 'g1',
      role: 'gateway-g1',
      title: 'Gateway G1',
      detail: 'host-01',
      status: '运行中',
      endpoint: false,
      hostname: 'gateway-g1',
      ips: ['172.28.10.34'],
      tone: 'success',
    },
    {
      id: 'dcems',
      role: 'dcems',
      title: 'DCEMS',
      detail: '外部端点',
      status: '1/1',
      endpoint: true,
      hostname: '',
      ips: [],
      tone: 'info',
    },
  ],
  links: [{ id: 'g1-dcems', from: 'g1', to: 'dcems', kind: 'data', state: 'reachable' }],
}

describe('read-only service link view cache', () => {
  beforeEach(() => sessionStorage.clear())

  it('restores the last observation for the same farm only and replaces it when deployments change', () => {
    writeLinkView('', sample)
    expect(readLinkView('')).toEqual(sample)
    expect(readLinkView('new-farm')).toBeUndefined()
    const empty = { nodes: [], links: [] }
    writeLinkView('', empty)
    expect(readLinkView('')).toEqual(empty)
  })

  it('does not rewrite an identical view on each poll', () => {
    const set = vi.spyOn(Storage.prototype, 'setItem')
    try {
      writeLinkView('', sample)
      writeLinkView('', sample)
      expect(set).toHaveBeenCalledTimes(1)
    } finally {
      set.mockRestore()
    }
  })

  it('ignores invalid snapshots without blocking the live view', () => {
    writeLinkView('', sample)
    const key = sessionStorage.key(0)!
    sessionStorage.setItem(
      key,
      '{"nodes":[],"links":[{"id":"broken","from":"ghost","to":"gone","kind":"data","state":"reachable"}]}',
    )
    expect(readLinkView('')).toBeUndefined()
    sessionStorage.setItem(key, '{')
    expect(readLinkView('')).toBeUndefined()
  })
})
