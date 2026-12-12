import { analysisPoints } from './workbench'

export type WavePoint = (typeof analysisPoints)[number]['id']
type Frame = { at: number; values: readonly number[] }
export type WaveRecording = {
  device: string
  points: readonly WavePoint[]
  startedAt: number
  endedAt: number | null
  deadline: number
  frames: Frame[]
}
export const maxRecordingMinutes = 60
export function validRecordingMinutes(value: number | undefined): value is number {
  return (
    value !== undefined && Number.isInteger(value) && value >= 1 && value <= maxRecordingMinutes
  )
}
export function newRecording(
  device: string,
  points: readonly WavePoint[],
  startedAt: number,
  minutes = maxRecordingMinutes,
): WaveRecording {
  if (!validRecordingMinutes(minutes)) throw Error('录波时长必须在 1–60 分钟之间。')
  return {
    device,
    points: [...points],
    startedAt,
    endedAt: null,
    deadline: startedAt + minutes * 60_000,
    frames: [],
  }
}
export function captureFrame(recording: WaveRecording, at: number, values: readonly number[]) {
  if (
    recording.endedAt !== null ||
    at >= recording.deadline ||
    at < recording.startedAt ||
    at <= (recording.frames[recording.frames.length - 1]?.at ?? -Infinity) ||
    values.length !== recording.points.length ||
    values.some((value) => !Number.isFinite(value))
  )
    return
  recording.frames.push({ at, values: [...values] })
}
export function recordingCsv(recording: WaveRecording): string {
  const cell = (value: string | number | undefined) =>
    '"' + String(value ?? '').replace(/"/g, '""') + '"'
  const rows = [
    ['timestamp_utc', 'device_id', 'point_id', 'value', 'unit', 'source', 'channel']
      .map(cell)
      .join(','),
  ]
  for (const frame of recording.frames) {
    const time = new Date(frame.at).toISOString()
    recording.points.forEach((point, index) =>
      rows.push(
        [
          time,
          recording.device,
          point,
          frame.values[index],
          analysisPoints.find(({ id }) => id === point)?.unit,
          'mock',
          index + 1,
        ]
          .map(cell)
          .join(','),
      ),
    )
  }
  return '\uFEFF' + rows.join('\r\n')
}

export function downloadRecording(recording: WaveRecording) {
  const link = document.createElement('a')
  const url = URL.createObjectURL(
    new Blob([recordingCsv(recording)], { type: 'text/csv;charset=utf-8' }),
  )
  link.href = url
  link.download =
    'wind-hub-mock-wave-' +
    recording.device +
    '-' +
    new Date(recording.startedAt).toISOString().replace(/[:.]/g, '-') +
    '.csv'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
