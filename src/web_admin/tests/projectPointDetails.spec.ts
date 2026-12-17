import { describe, expect, it } from 'vitest'
import { protocolAccess, rawPointDetails } from '../src/domain/projectPointDetails'

describe('point model display semantics', () => {
  it('uses protocol-specific address fields and never infers ADS permission', () => {
    expect(protocolAccess('modbus', { register_type: 'input' }).label).toBe('只读')
    expect(protocolAccess('modbus', { type: 'holding' }).label).toBe('读写')
    expect(protocolAccess('modbus', { register_type: 'coil' }).label).toBe('读写')
    expect(protocolAccess('iec104', { type_id: 'M_ME_NB_1' }).label).toBe('监测（读）')
    expect(protocolAccess('iec104', { type: 'C_SE_NC_1' }).label).toBe('控制（写）')
    expect(protocolAccess('ads', { symbol: 'Demo' }).label).toBe('只读')
    expect(protocolAccess('modbus', {}).label).toBe('未确认')
  })
  it('keeps independent units and honors inheritance/removal', () => {
    const point = {
      raw_unit: 'watt',
      business_unit: 'kilowatt',
      business_point_name: 'active_power',
    }
    const raw = {
      parent: { points: { p: point } },
      child: { parent_id: 'parent' },
      removed: { parent_id: 'parent', remove_points: ['p'] },
    }
    expect(rawPointDetails(raw, 'child', 'p')).toEqual(point)
    expect(rawPointDetails(raw, 'removed', 'p')).toEqual({})
  })
})
