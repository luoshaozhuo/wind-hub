export const analysisThemes = [
  ['AnalysisAnomaly', '异常识别', '筛出偏离正常基线的片段，回看原始信号。', 'anomaly'],
  ['AnalysisCause', '故障归因', '对照信号的先后关系，形成待核查线索。', 'association'],
  ['AnalysisCompare', '对比验证', '同一时间轴上比较两台模拟机组，定量显示差异。', 'compare'],
  [
    'AnalysisFatigue',
    '疲劳损伤',
    '将样例应力循环与示例 S–N 曲线对照，计算当前窗口的疲劳损伤。',
    'fatigue',
  ],
  [
    'AnalysisRegime',
    '工况归集',
    '从风速和所选信号中提取典型工况，并查看不同工况下的载荷谱。',
    'cluster',
  ],
  ['AnalysisBias', '模型偏差', '检查实测样例与给定模型基线的残差。', 'bias'],
] as const

export const explorationMethods = {
  time: '时域 · 原始序列',
  spectrum: '频域 · 窗函数频谱',
  spectrogram: '时频域 · 短时频谱',
  stats: '概率统计 · 分布与分位数',
  identify: '系统辨识 · 一阶 ARX',
  association: '关联分析 · 滞后相关',
  classify: '判别 · 单变量阈值',
  regress: '回归 · 单变量线性拟合',
  cluster: '降维聚类 · PCA + K-means',
  anomaly: '异常识别 · 基线标准分',
  compare: '对比验证 · 同时间轴',
  load: '载荷谱 · 雨流计数',
  fatigue: '疲劳损伤 · S–N 与 Miner 损伤',
  bias: '模型偏差 · 残差',
} as const
export type Method = keyof typeof explorationMethods
export const toolCategories = [
  { id: 'ToolSignal', label: '时域／频域／时频域', methods: ['time', 'spectrum', 'spectrogram'] },
  { id: 'ToolStatistics', label: '概率统计', methods: ['stats'] },
  { id: 'ToolIdentification', label: '系统辨识', methods: ['identify'] },
  { id: 'ToolAssociation', label: '关联分析', methods: ['association'] },
  { id: 'ToolPredictive', label: '判别与回归', methods: ['classify', 'regress'] },
  { id: 'ToolGrouping', label: '降维聚类', methods: ['cluster'] },
  {
    id: 'ToolSpecialty',
    label: '专题计算',
    methods: ['anomaly', 'compare', 'load', 'fatigue', 'bias'],
  },
] as const satisfies readonly { id: string; label: string; methods: readonly Method[] }[]
export type AnalysisToolPage = (typeof toolCategories)[number]['id']
export function categoryForMethod(method: Method) {
  return (
    toolCategories.find((category) => category.methods.some((item) => item === method)) ??
    toolCategories[0]
  )
}

export type Signal = 'power' | 'load'
export type Selection = {
  device: 'WTG-01' | 'WTG-02'
  signal: Signal
  start: number
  length: number
}
export const windowSizes = [120, 180, 240]
export const datasetVersion = 'wind-hub-synthetic-v1'
export type Sample = {
  time: number
  wind: number
  power: number
  load: number
  model: number
  regime: number
}
export type AnalysisResult = {
  x: string
  y: string
  caption: string
  metrics: [string, string][]
  series: { name: string; kind?: 'line' | 'bar' | 'scatter'; data: [number, number][] }[]
  heat?: { x: number[]; y: number[]; points: [number, number, number][] }
}

export const signalUnit = (signal: Signal) => (signal === 'load' ? 'kN·m' : 'kW')
export function getSamples(selection: Selection, device = selection.device): Sample[] {
  const second = device === 'WTG-02'
  const generated = Array.from({ length: 300 }, (_, time) => {
    const regime = (Math.floor(time / 38) + Math.floor(time / 114)) % 3
    const wind = 6.5 + regime * 1.7 + Math.sin(time / 7) * 0.7 + Math.sin(time / 2.9) * 0.25
    const model = 13 * wind * wind
    const disturbance =
      time >= 145 && time <= 168 ? Math.sin(((time - 145) / 23) * Math.PI) * 165 : 0
    return {
      time,
      wind,
      model,
      regime,
      power: model - (second ? 33 : 0) + Math.sin(time / 3) * 24 - (second ? 0.4 : 1) * disturbance,
      load:
        240 +
        (second ? 9 : 0) +
        wind * 10 +
        15 * Math.sin((time * Math.PI) / 4) +
        (time >= 145 && time <= 168 ? 24 * Math.sin((time * Math.PI) / 2) : 0),
    }
  })
  return generated.slice(selection.start, selection.start + selection.length)
}

const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / (a.length || 1)
// Keep mean() outside the per-value loop when computing centered signals.
function center(a: number[]) {
  const m = mean(a)
  return a.map((x) => x - m)
}
function deviation(a: number[]) {
  return Math.sqrt(mean(center(a).map((x) => x * x)))
}
const dot = (a: number[], b: number[]) => a.reduce((sum, v, i) => sum + v * b[i], 0)
const metric = (x: number, unit = '') =>
  Number.isFinite(x) ? x.toFixed(2) + (unit ? ' ' + unit : '') : '—'
const q = (a: number[], p: number) => [...a].sort((x, y) => x - y)[Math.floor((a.length - 1) * p)]
function correlation(x: number[], y: number[]) {
  const a = center(x),
    b = center(y)
  const norm = Math.sqrt(dot(a, a) * dot(b, b))
  return norm ? dot(a, b) / norm : 0
}
function spectrum(a: number[]) {
  const n = a.length
  const y = center(a).map((v, i) => v * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (n - 1))))
  return Array.from({ length: Math.floor(n / 2) + 1 }, (_, k) => {
    const re = y.reduce((p, v, i) => p + v * Math.cos((2 * Math.PI * k * i) / n), 0)
    const im = y.reduce((p, v, i) => p + v * Math.sin((2 * Math.PI * k * i) / n), 0)
    return Math.hypot(re, im) / n
  })
}

export function rainflow(values: number[]): { range: number; weight: number }[] {
  const unique = values.filter((x, i) => i === 0 || x !== values[i - 1])
  const reversals = unique.filter(
    (x, i) => i === 0 || i === unique.length - 1 || (x - unique[i - 1]) * (unique[i + 1] - x) < 0,
  )
  const stack: number[] = [],
    cycles: { range: number; weight: number }[] = []
  for (const value of reversals) {
    stack.push(value)
    while (stack.length >= 3) {
      const last = stack.length - 1
      const range = Math.abs(stack[last - 1] - stack[last - 2])
      if (range > Math.abs(stack[last] - stack[last - 1])) break
      if (stack.length === 3) {
        cycles.push({ range, weight: 0.5 })
        stack.shift()
      } else {
        cycles.push({ range, weight: 1 })
        stack.splice(last - 2, 2)
      }
    }
  }
  for (let i = 1; i < stack.length; i++)
    cycles.push({ range: Math.abs(stack[i] - stack[i - 1]), weight: 0.5 })
  return cycles
}

export function loadRegimeCycles(samples: Sample[], regime?: number) {
  if (regime === undefined) return rainflow(samples.map((row) => row.load))
  const blocks: number[][] = []
  let previous: number | undefined
  for (const row of samples) {
    if (row.regime !== regime) {
      previous = undefined
      continue
    }
    if (previous === undefined || row.time !== previous + 1) blocks.push([])
    blocks[blocks.length - 1].push(row.load)
    previous = row.time
  }
  return blocks.flatMap(rainflow)
}

export function runAnalysis(
  selection: Selection,
  method: Method,
  parameter: number,
): AnalysisResult {
  if (!windowSizes.includes(selection.length) || ![0, 30, 60].includes(selection.start))
    throw new Error('请选择可用的样例范围。')
  const samples = getSamples(selection),
    ys = samples.map((row) => row[selection.signal]),
    winds = samples.map((row) => row.wind)
  const unit = signalUnit(selection.signal)
  const line = (name: string, values: number[], times = samples.map((s) => s.time)) => ({
    name,
    data: values.map((v, i) => [times[i], v] as [number, number]),
  })
  const result: AnalysisResult = {
    x: '相对时间（s）',
    y: unit,
    caption: '合成数据，等间隔采样 1 Hz。',
    metrics: [],
    series: [],
  }
  const rmse = (a: number[]) => Math.sqrt(mean(a.map((x) => x * x)))
  const step = Number.isFinite(parameter) ? parameter : 0
  switch (method) {
    case 'time':
      result.series = [line('样例信号', ys)]
      result.metrics = [
        ['最小', metric(Math.min(...ys), unit)],
        ['最大', metric(Math.max(...ys), unit)],
      ]
      break
    case 'spectrum':
    case 'spectrogram': {
      const size = step === 64 ? 64 : 32
      const freq = Array.from({ length: size / 2 + 1 }, (_, k) => k / size)
      const frames: number[][] = [],
        times: number[] = []
      for (let i = 0; i + size <= ys.length; i += size / 2) {
        frames.push(spectrum(ys.slice(i, i + size)))
        times.push(samples[i + size / 2].time)
      }
      result.caption = 'Hann 窗、50% 重叠、去均值。幅值为未作窗增益补偿的相对谱幅。'
      if (method === 'spectrum') {
        result.x = '频率（Hz）'
        result.y = '相对谱幅'
        result.series = [
          line(
            '平均谱幅',
            freq.map((_, k) => mean(frames.map((f) => f[k]))),
            freq,
          ),
        ]
      } else {
        result.y = '频率（Hz）'
        result.heat = {
          x: times,
          y: freq,
          points: frames.flatMap((f, i) => f.map((v, k) => [i, k, v] as [number, number, number])),
        }
      }
      result.metrics = [
        ['窗长', size + ' 点'],
        ['频率间隔', (1 / size).toFixed(4) + ' Hz'],
        ['分析帧', String(frames.length)],
      ]
      break
    }
    case 'stats': {
      const min = Math.min(...ys),
        span = Math.max(...ys) - min || 1
      const bins = Math.max(4, Math.min(20, Math.round(step || 10))),
        counts = Array<number>(bins).fill(0)
      ys.forEach((y) => counts[Math.min(bins - 1, Math.floor(((y - min) / span) * bins))]++)
      result.x = '区间中心（' + unit + '）'
      result.y = '样本数'
      result.series = [
        {
          ...line(
            '分布',
            counts,
            counts.map((_, i) => min + ((i + 0.5) * span) / bins),
          ),
          kind: 'bar',
        },
      ]
      result.metrics = [
        ['中位数', metric(q(ys, 0.5), unit)],
        ['P95', metric(q(ys, 0.95), unit)],
        ['标准差', metric(deviation(ys), unit)],
      ]
      break
    }
    case 'identify':
    case 'regress':
    case 'classify': {
      const cut = Math.floor(samples.length * 0.7)
      result.caption = '前 70% 拟合，末 30% 按时间留出验证；不使用验证段选择参数。'
      if (method === 'classify') {
        const training = samples.slice(0, cut)
        const low = mean(training.filter((s) => s.regime < 2).map((s) => s.wind))
        const high = mean(training.filter((s) => s.regime === 2).map((s) => s.wind))
        if (!training.some((s) => s.regime === 2) || !training.some((s) => s.regime < 2))
          throw Error('训练样本须同时含两类工况。')
        const limit = (low + high) / 2,
          holdout = samples.slice(cut)
        const predicted = holdout.map((s) => Number(s.wind >= limit)),
          labels = holdout.map((s) => Number(s.regime === 2))
        result.y = '类别（0 普通 / 1 高风区）'
        result.series = [
          line(
            '预置标签',
            labels,
            holdout.map((s) => s.time),
          ),
          line(
            '判别结果',
            predicted,
            holdout.map((s) => s.time),
          ),
        ]
        result.metrics = [
          ['留出准确率', metric(mean(predicted.map((v, i) => Number(v === labels[i]))) * 100, '%')],
          ['判别阈值', metric(limit, 'm/s')],
        ]
        break
      }
      const arx = method === 'identify',
        first = arx ? 1 : 0
      const y = ys.slice(first, cut),
        x = winds.slice(0, cut - first),
        lag = ys.slice(0, cut - 1)
      const yc = center(y),
        xc = center(x),
        lc = center(lag)
      const xx = dot(xc, xc),
        xy = dot(xc, yc)
      const ll = arx ? dot(lc, lc) : 1,
        xl = arx ? dot(xc, lc) : 0,
        ly = arx ? dot(lc, yc) : 0
      const det = xx * ll - xl * xl
      if (!(det > 1e-8)) throw Error('拟合输入共线或缺少有效激励。')
      const beta = (xy * ll - ly * xl) / det,
        phi = arx ? (xx * ly - xl * xy) / det : 0
      const constant = mean(y) - beta * mean(x) - phi * mean(lag)
      const predictions = ys.slice(cut).map((_, k) => {
        const i = cut + k
        return constant + beta * winds[i - first] + (arx ? phi * ys[i - 1] : 0)
      })
      const time = samples.slice(cut).map((s) => s.time)
      result.series = [
        line('留出样本', ys.slice(cut), time),
        line(arx ? '一步预测' : '预测', predictions, time),
      ]
      result.metrics = [
        ['留出 RMSE', metric(rmse(predictions.map((v, i) => v - ys[cut + i])), unit)],
        ['输入系数', metric(beta)],
        ...(arx ? [['上一步输出系数', metric(phi)] as [string, string]] : []),
      ]
      break
    }
    case 'association': {
      const max = Math.max(1, Math.min(30, Math.round(step || 12)))
      const offsets = Array.from({ length: 2 * max + 1 }, (_, i) => i - max)
      const corr = offsets.map((k) =>
        correlation(
          winds.slice(Math.max(0, -k), winds.length - Math.max(0, k)),
          ys.slice(Math.max(0, k), ys.length - Math.max(0, -k)),
        ),
      )
      const best = corr.reduce((i, v, j) => (Math.abs(v) > Math.abs(corr[i]) ? j : i), 0)
      result.x = '滞后（s，正值表示所选信号滞后）'
      result.y = 'Pearson r'
      result.series = [line('风速与所选信号', corr, offsets)]
      result.metrics = [
        ['最大绝对关联的滞后', offsets[best] + ' s'],
        ['该滞后的 r', metric(corr[best])],
      ]
      result.caption = '各滞后按重叠窗口计算。相关与先后顺序仅为线索，不是故障根因。'
      break
    }
    case 'cluster': {
      const normalized = (a: number[]) => {
        const d = deviation(a) || 1
        return center(a).map((v) => v / d)
      }
      const x = normalized(winds),
        y = normalized(ys)
      const sign = correlation(x, y) < 0 ? -1 : 1
      const pc = x.map((v, i) => (v + sign * y[i]) / Math.SQRT2)
      const k = step === 2 || step === 4 ? step : 3
      let centers = Array.from({ length: k }, (_, i) => q(pc, (i + 0.5) / k))
      const nearest = (v: number) =>
        centers.reduce((id, c, j) => (Math.abs(v - c) < Math.abs(v - centers[id]) ? j : id), 0)
      for (let i = 0; i < 15; i++) {
        const parts = centers.map((_, j) => pc.filter((v) => nearest(v) === j))
        centers = centers.map((v, j) => (parts[j].length ? mean(parts[j]) : v))
      }
      result.x = '风速（m/s）'
      result.y = unit
      result.series = centers.map((_, i) => ({
        name: '组 ' + (i + 1),
        kind: 'scatter',
        data: pc.flatMap((v, j) =>
          nearest(v) === i ? [[winds[j], ys[j]] as [number, number]] : [],
        ),
      }))
      result.metrics = result.series.map((s) => [s.name, String(s.data.length) + ' 点'])
      result.caption =
        '两变量标准化后提取第一主成分，再对投影进行 K-means。组别是统计分组，不是故障分类。'
      break
    }
    case 'anomaly': {
      const baseline = ys.slice(0, Math.floor(ys.length / 3))
      const middle = mean(baseline),
        sigma = deviation(baseline) || 1
      const threshold = Math.max(1, Math.min(6, step || 3))
      const marks: [number, number][] = samples.flatMap((s, i) =>
        Math.abs(ys[i] - middle) > threshold * sigma ? [[s.time, ys[i]] as [number, number]] : [],
      )
      result.series = [line('信号', ys), { name: '超限点', kind: 'scatter', data: marks }]
      result.metrics = [
        ['超限点', String(marks.length)],
        ['阈值', threshold + ' σ'],
      ]
      result.caption = '用当前范围前 1/3 作为示例基线；工况切换也可能触发，不等于设备故障。'
      break
    }
    case 'compare': {
      const other = selection.device === 'WTG-01' ? 'WTG-02' : 'WTG-01'
      const second = getSamples(selection, other).map((s) => s[selection.signal])
      result.series = [line(selection.device, ys), line(other, second)]
      result.metrics = [
        ['平均差值 A−B', metric(mean(ys.map((v, i) => v - second[i])), unit)],
        ['差值 RMSE', metric(rmse(ys.map((v, i) => v - second[i])), unit)],
      ]
      result.caption = '两个合成序列按同一时间戳对齐。现场分析仍需校验单位、数据质量和可比工况。'
      break
    }
    case 'load': {
      if (selection.signal !== 'load')
        throw new Error('载荷谱需要载荷通道。请选择「塔筒载荷」，不能用功率替代。')
      const chosen = [1, 2, 3].includes(step) ? step - 1 : undefined
      const cycles = loadRegimeCycles(samples, chosen)
      if (!cycles.length) throw Error('所选工况没有可计数的连续载荷片段。')
      const max = Math.max(...cycles.map((c) => c.range))
      const bins = 12,
        width = max / bins,
        counts = Array<number>(bins).fill(0)
      cycles.forEach((c) => {
        counts[Math.min(bins - 1, Math.floor(c.range / width))] += c.weight
      })
      result.x = '载荷范围（kN·m）'
      result.y = '循环数'
      result.series = [
        {
          ...line(
            '循环数',
            counts,
            counts.map((_, i) => (i + 0.5) * width),
          ),
          kind: 'bar',
        },
      ]
      result.metrics = [
        ['合计循环', metric(counts.reduce((a, b) => a + b, 0))],
        ['最大范围', metric(max, unit)],
      ]
      result.caption =
        (chosen === undefined
          ? '全部工况。'
          : ['样例低风区。', '样例中风区。', '样例高风区。'][chosen]) +
        '分段雨流计数保留残余半循环，不连接不连续片段；不估算寿命或 DEL。'
      break
    }
    case 'fatigue': {
      if (selection.signal !== 'load') throw Error('疲劳计算需要载荷通道，请选择「塔筒载荷」。')
      const slope = [3, 4, 5].includes(step) ? step : 3
      const referenceStress = 35
      const referenceCycles = 2e6
      const sectionModulus = 0.002
      const cycles = rainflow(ys).filter((c) => c.range > 0)
      if (!cycles.length) throw Error('样例中未找到可用载荷循环。')
      const allowable = (stress: number) => referenceCycles * (referenceStress / stress) ** slope
      const stresses = cycles.map((c) => c.range / (1000 * sectionModulus))
      const damage = cycles.reduce((sum, c, i) => sum + c.weight / allowable(stresses[i]), 0)
      const lower = Math.min(...stresses),
        upper = Math.max(...stresses, referenceStress)
      const snX = Array.from({ length: 45 }, (_, i) => lower + ((upper - lower) * i) / 44)
      result.x = '应力范围 Δσ（MPa）'
      result.y = 'log₁₀(可承受循环数)'
      result.series = [
        line(
          '示例 S–N 曲线',
          snX.map((s) => Math.log10(allowable(s))),
          snX,
        ),
        {
          ...line(
            '观测循环范围',
            stresses.map((s) => Math.log10(allowable(s))),
            stresses,
          ),
          kind: 'scatter',
        },
      ]
      result.metrics = [
        ['窗口损伤 Σ(n/N)', damage.toExponential(3)],
        ['最大应力范围', metric(Math.max(...stresses), 'MPa')],
        ['计入循环', metric(cycles.reduce((sum, c) => sum + c.weight, 0))],
      ]
      result.caption =
        '仅演示：截面模量 0.002 m³，基准 35 MPa / 2×10⁶ 循环，S–N 斜率 m = ' +
        slope +
        '。观测循环投影到示例曲线；不作许用应力、实际寿命或设备验收判断。'
      break
    }
    case 'bias': {
      if (selection.signal !== 'power') throw new Error('样例模型仅预测功率。请选择「有功功率」。')
      const residual = ys.map((y, i) => y - samples[i].model)
      result.series = [line('残差（样例值 − 模型）', residual)]
      result.metrics = [
        ['平均偏差', metric(mean(residual), unit)],
        ['RMSE', metric(rmse(residual), unit)],
      ]
      result.caption = '与给定的合成模型基线比较，不训练或修改数字孪生。'
      break
    }
  }
  return result
}
