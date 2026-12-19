import { expect, type Page } from '@playwright/test'
const routes = {
  admin: 'Config Debug Users Audit Overview TaskConfig Pipeline',
  monitoring:
    'DeviceMonitor DeviceFaults ProductionReports WindSolarResources MaintenanceOrders ElectricalTopology NetworkTopology',
  benefits:
    'BenefitOverview BenefitCost BenefitRisk BenefitPerformance BenefitValue BenefitOptimization',
  energy: 'EnergyControl EnergyParameters EnergyDebug EnergyResults',
  analysis:
    'Explore AnalysisMethods AnalysisAnomaly AnalysisCause AnalysisCompare AnalysisFatigue AnalysisRegime AnalysisBias',
}
export async function tour(page: Page) {
  const titles = [
    '基本配置 系统诊断 用户管理 操作审计 系统监控 任务管理 配置关系图',
    '设备总览 故障信息 生产报表 风光资源 运维工单 电气拓扑 网络拓扑',
    '效益总览 成本分析 风险分析 绩效分析 价值分析 策略优化',
    '控制台 控制参数 运行调试 运行评价',
    '数据工作台 分析工具 异常识别 故障归因 对比验证 疲劳损伤 工况归集 模型偏差',
  ]
    .join(' ')
    .split(' ')
  let index = 0
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  for (const [group, items] of Object.entries(routes))
    for (const item of items.split(' ')) {
      const hash = '#/' + group + '/' + item
      await page.goto('/' + hash)
      await expect.poll(() => new URL(page.url()).hash).toBe(hash)
      await expect(page.locator('main').first()).toBeVisible()
      await expect(page.locator('main.app-main')).toContainText(titles[index++])
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        .toBe(true)
      console.log(hash)
    }
  expect(index).toBe(titles.length)
  expect(errors).toEqual([])
}
