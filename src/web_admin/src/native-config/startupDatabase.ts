import { newReleaseConfig } from './database'
import { hasDefaultPreset, loadDefaultPreset } from './defaultPreset'

/** Initialize a working copy only when no persisted database is active. */
export async function loadStartupDatabase(
  hasOpenedDatabase: () => boolean,
  includeShippedWorkingDb = hasDefaultPreset,
) {
  if (hasOpenedDatabase()) return
  const database = await (includeShippedWorkingDb ? loadDefaultPreset(true) : newReleaseConfig())
  if (!hasOpenedDatabase()) return database
}
