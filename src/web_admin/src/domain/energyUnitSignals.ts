export const unitSignals = [
  { key: 'measuredKw', point: 'active_power', label: '有功', unit: 'kW' },
  { key: 'measuredKvar', point: 'reactive_power', label: '无功', unit: 'kvar' },
  { key: 'nacelleWindSpeed', point: 'nacelle_wind_speed', label: '机舱风速', unit: 'm/s' },
  { key: 'pitch', point: 'pitch_angle', label: '桨距角', unit: '°' },
  { key: 'yaw', point: 'yaw_angle', label: '偏航角', unit: '°' },
  {
    key: 'commandP',
    point: 'active_power_command',
    label: '有功指令',
    unit: 'kW',
    axisGroup: 'measuredKw',
    dashed: true,
  },
  {
    key: 'commandQ',
    point: 'reactive_power_command',
    label: '无功指令',
    unit: 'kvar',
    axisGroup: 'measuredKvar',
    dashed: true,
  },
  { key: 'frequency', point: 'grid_frequency', label: '电网频率', unit: 'Hz' },
  { key: 'limit', point: 'active_power_limit', label: '有功上限', unit: 'kW', dashed: true },
  { key: 'running', point: 'running_state', label: '运行状态', unit: '0/1', dashed: true },
] as const

export type EnergyUnitSignal = (typeof unitSignals)[number]['key']
export const energyUnitSignalKeys = unitSignals.map(({ key }) => key)
export const defaultFleetSignals = [
  'measuredKw',
  'measuredKvar',
  'nacelleWindSpeed',
  'pitch',
  'commandP',
  'commandQ',
] as const satisfies readonly EnergyUnitSignal[]
