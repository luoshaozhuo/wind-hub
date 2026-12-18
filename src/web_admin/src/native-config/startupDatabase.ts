import { openConfig } from './database'

declare const __WINDHUB_SEED_SHA256__: string

export async function loadStartupDatabase(hasOpenedDatabase: () => boolean) {
  if (hasOpenedDatabase()) return
  const response = await fetch(
    import.meta.env.BASE_URL + 'config-presets/windhub_configuration.sqlite3',
  )
  if (!response.ok) throw Error('无法读取部署配置库，请检查发布文件后重试。')
  const bytes = new Uint8Array(await response.arrayBuffer())
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('')
  if (hash !== __WINDHUB_SEED_SHA256__) throw Error('部署配置库校验失败，未初始化工作库。')
  const database = await openConfig(bytes)
  if (!hasOpenedDatabase()) return database
}
