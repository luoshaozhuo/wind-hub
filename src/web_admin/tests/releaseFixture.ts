import { openConfig, type Version } from '../src/native-config/database'
import template10 from '../src/native-config/template-1.0.0.sql?raw'
import initSqlJs from 'sql.js'
export { default as releasePreset } from '../release-baseline/original_db.manifest.json'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

export function releaseFixtureBytes() {
  return Uint8Array.from(
    readFileSync(resolve(process.cwd(), 'release-baseline/original_db.sqlite3')),
  )
}
export const newReleaseConfig = () => openConfig(releaseFixtureBytes())
export async function newConfig(version: Version) {
  if (version === '2.3.0') return newReleaseConfig()
  if (version === '2.1.0')
    return openConfig(
      Uint8Array.from(readFileSync(resolve('tests/fixtures/original-2.1.0.sqlite3'))),
    )
  const { Database } = await initSqlJs({
    locateFile: () => resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
  })
  const db = new Database()
  try {
    db.run(template10)
    return await openConfig(db.export())
  } finally {
    db.close()
  }
}
