import { checkMockHost, type Node } from './composeDeployment'
import { candidateError } from './deploymentPlan'

export const failureSample = '192.0.2.250'
export type CheckResult = { label: string; state: 'pass' | 'fail' | 'skip'; detail: string }
export function mockHostRegistration(node: Node, existing: Node[]): CheckResult[] {
  const input =
    candidateError(node, existing) || (existing.length >= 100 ? '主机数量不能超过 100 台。' : '')
  const labels = ['输入校验', 'Ping', 'SSH', '容器引擎']
  const skip = (label: string, detail: string): CheckResult => ({ label, state: 'skip', detail })
  if (input)
    return [
      { label: labels[0]!, state: 'fail', detail: input },
      ...labels.slice(1).map((name) => skip(name, '输入校验未通过')),
    ]
  const { ping, ssh, engine } = checkMockHost(node)
  const steps: CheckResult[] = [
    { label: '输入校验', state: 'pass', detail: '主机名和 IP 有效，未重复登记' },
    { label: 'Ping', state: ping ? 'pass' : 'fail', detail: ping ? '主机响应正常' : '主机无响应' },
  ]
  if (!ping) return [...steps, skip('SSH', 'Ping 未通过'), skip('容器引擎', '未建立 SSH 连接')]
  steps.push({
    label: 'SSH',
    state: ssh ? 'pass' : 'fail',
    detail: ssh ? '模拟连接成功' : '无法建立 SSH 连接',
  })
  if (!ssh) return [...steps, skip('容器引擎', '未建立 SSH 连接')]
  steps.push({
    label: '容器引擎',
    state: engine === 'ready' ? 'pass' : 'fail',
    detail:
      engine === 'ready'
        ? '已安装且可访问'
        : engine === 'missing'
          ? '未安装容器引擎'
          : '容器引擎不可访问',
  })
  return steps
}
