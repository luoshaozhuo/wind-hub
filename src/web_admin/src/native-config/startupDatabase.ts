import { newReleaseConfig } from './database'
import { hasDefaultPreset, loadDefaultPreset } from './defaultPreset'

/** Open the shipped working library only when the browser has no active library. */
export async function loadStartupDatabase(
  hasOpenedDatabase: () => boolean,
  includePreset = hasDefaultPreset,
) {
  if (hasOpenedDatabase()) return
  const database = await (includePreset ? loadDefaultPreset(true) : newReleaseConfig())
  if (!hasOpenedDatabase()) return database
}
