import { openConfig } from '../src/native-config/database'
export { default as releasePreset } from '../release-baseline/original_db.manifest.json'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

export function releaseFixtureBytes() {
  return Uint8Array.from(
    readFileSync(resolve(process.cwd(), 'release-baseline/original_db.sqlite3')),
  )
}
export const newReleaseConfig = () => openConfig(releaseFixtureBytes())
