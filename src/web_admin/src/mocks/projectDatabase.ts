import { shallowRef } from 'vue'
import { getFarmDraft } from '../native-config/configDraft'
import {
  mockDatabaseBase64,
  mockDatabaseSha,
  alternateDatabaseBase64,
  alternateDatabaseSha,
} from './configBackupFixture'

export type ProjectDatabase = {
  version: string
  hash: string
  tables?: number
  records?: number
  reconstructed?: boolean
}
const fixtures = [
  { version: 'primary', hash: mockDatabaseSha, bytes: mockDatabaseBase64 },
  { version: 'alternate', hash: alternateDatabaseSha, bytes: alternateDatabaseBase64 },
]
const seeded = { version: 'primary', hash: mockDatabaseSha }
const key = 'wind-hub.mock.project-databases'
function readBindings(): Record<string, ProjectDatabase> {
  try {
    const entries = Object.entries(JSON.parse(localStorage.getItem(key) ?? '{}'))
    return Object.fromEntries(
      entries.flatMap(([id, value]) => {
        const fixture = fixtures.find(({ hash }) => hash === value)
        return fixture ? [[id, { version: fixture.version, hash: fixture.hash }]] : []
      }),
    )
  } catch {
    return {}
  }
}
const bindings = shallowRef(readBindings())
export function projectDatabase(siteId: string, seededSite: boolean) {
  const draft = getFarmDraft(siteId)
  if (draft) return { ...draft, reconstructed: true }
  const database =
    (Object.prototype.hasOwnProperty.call(bindings.value, siteId)
      ? bindings.value[siteId]
      : undefined) ?? (seededSite ? seeded : undefined)
  return database
    ? { ...database, tables: 1, records: database.version === 'alternate' ? 3 : 2 }
    : undefined
}
export function bindProjectDatabase(siteId: string, database: ProjectDatabase) {
  if (!siteId) return false
  bindings.value = { ...bindings.value, [siteId]: database }
  try {
    localStorage.setItem(
      key,
      JSON.stringify(
        Object.fromEntries(Object.entries(bindings.value).map(([id, { hash }]) => [id, hash])),
      ),
    )
    return true
  } catch {
    return false
  }
}
export async function inspectMockDatabase(bytes: ArrayBuffer): Promise<ProjectDatabase> {
  const hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))]
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('')
  const fixture = fixtures.find((fixture) => fixture.hash === hash)
  if (!fixture) throw Error('无法导入：只接受本预览提供的 SQLite 样例，未更改当前风场。')
  return {
    version: fixture.version,
    hash,
    tables: 1,
    records: fixture.version === 'alternate' ? 3 : 2,
  }
}
export function mockDatabaseFile(version: string) {
  const fixture = fixtures.find((item) => item.version === version)
  if (!fixture) throw Error('找不到配置样例。')
  return Uint8Array.from(atob(fixture.bytes), (char) => char.charCodeAt(0))
}
const imageHashes = new Map([
  ['wind-hub:local', mockDatabaseSha],
  ['wind-hub:alternate', alternateDatabaseSha],
])
export function databaseCheck(database: ProjectDatabase | undefined, image: string) {
  const expected = imageHashes.get(image)
  if (!database) return { label: '未导入', tone: 'info', expected } as const
  if (database.reconstructed)
    return { label: '无同源基准', tone: 'info', expected: undefined } as const
  if (!expected) return { label: '待校核', tone: 'info', expected } as const
  return database.hash === expected
    ? ({ label: '通过', tone: 'success', expected } as const)
    : ({ label: '不一致', tone: 'danger', expected } as const)
}
