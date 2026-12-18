import { onBeforeUnmount, ref, watch } from 'vue'

const tasks = {
  'admin/Overview': ['deployment', 'communication', 'services'],
  'admin/Debug': ['hosts', 'ports', 'protocol', 'logs'],
  'analysis/Explore': ['live', 'history'],
  'analysis/AnalysisRegime': ['cluster', 'load'],
  'energy/EnergyControl': ['farm', 'device'],
  'energy/EnergyDebug': ['trials', 'single', 'group', 'timing', 'tuning', 'records'],
  'energy/EnergyResults': ['overview', 'response', 'continuous', 'performance', 'review', 'rules'],
} as const

export function useTaskTab<K extends keyof typeof tasks>(path: K) {
  const choices: readonly string[] = tasks[path]
  const prefix = '#/' + path
  const here = () =>
    location.hash === prefix ||
    location.hash.startsWith(prefix + '/') ||
    (!location.hash && path === 'admin/Overview')
  function read() {
    const value = location.hash.split('/')[3] ?? ''
    return (here() && choices.includes(value) ? value : choices[0]) as (typeof tasks)[K][number]
  }
  const tab = ref(read())
  function restore() {
    if (here()) tab.value = read()
  }
  window.addEventListener('hashchange', restore)
  onBeforeUnmount(() => window.removeEventListener('hashchange', restore))
  watch(tab, (value) => {
    if (!here() || value === read()) return
    location.hash = prefix + '/' + value
  })
  return tab
}
