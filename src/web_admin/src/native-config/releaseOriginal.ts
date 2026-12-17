import originalDbUrl from '../../release-baseline/original_db.sqlite3?url'
import manifest from '../../release-baseline/original_db.manifest.json'

export const releasePreset = manifest

export async function loadReleaseOriginal(): Promise<Uint8Array<ArrayBuffer>> {
  let response: Response
  try {
    response = await fetch(originalDbUrl)
  } catch {
    throw Error('无法读取内置发布基线。当前 DB 未更改，请重试。')
  }
  if (!response.ok) throw Error('无法读取内置发布基线。当前 DB 未更改，请重试。')

  const bytes = new Uint8Array(await response.arrayBuffer())
  if (bytes.length !== releasePreset.original_db_size)
    throw Error('内置发布基线大小不匹配。当前 DB 未更改。')
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('')
  if (hash !== releasePreset.original_db_sha256)
    throw Error('内置发布基线校验失败。当前 DB 未更改。')
  return bytes
}
