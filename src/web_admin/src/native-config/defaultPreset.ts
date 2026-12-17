import manifest from '../../release-baseline/default_db.manifest.json'
import { openConfig } from './database'
import { releasePreset } from './releaseOriginal'

declare const __WINDHUB_DEFAULT_DB_INCLUDED__: boolean

export const hasDefaultPreset =
  typeof __WINDHUB_DEFAULT_DB_INCLUDED__ !== 'undefined' && __WINDHUB_DEFAULT_DB_INCLUDED__
export const defaultPreset = manifest

export async function loadDefaultPreset(included = hasDefaultPreset) {
  if (!included) throw Error('当前发布包未包含工作 DB。')
  const response = await fetch(import.meta.env.BASE_URL + 'config-presets/working_db.sqlite3')
  if (!response.ok) throw Error('无法读取随包工作 DB。当前 DB 未更改。')
  const bytes = new Uint8Array(await response.arrayBuffer())
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
    v.toString(16).padStart(2, '0'),
  ).join('')
  if (
    bytes.length !== manifest.size ||
    digest !== manifest.sha256 ||
    manifest.base_sha256 !== releasePreset.original_db_sha256
  )
    throw Error('随包工作 DB 校验失败。当前 DB 未更改。')
  const file = await openConfig(bytes)
  if (
    file.version !== manifest.schema_version ||
    !file.farms.some(({ id }) => id === manifest.farm_id)
  )
    throw Error('随包工作 DB 与发布清单不一致。当前 DB 未更改。')
  return file
}
