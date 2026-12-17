const key = 'wind-hub.mock.configured-site.v1'
type Identity = { site_id: string; site_name: string }

export function savedSiteIdentity(): Identity | Record<string, never> {
  try {
    if (typeof window === 'undefined') return {}
    const data = JSON.parse(window.localStorage.getItem(key) ?? 'null')
    if (typeof data?.site_id === 'string' && typeof data?.site_name === 'string')
      return { site_id: data.site_id, site_name: data.site_name }
  } catch {
    /* Browser storage can be disabled. */
  }
  return {}
}

export function saveSiteIdentity({ site_id, site_name }: Identity) {
  try {
    if (typeof window !== 'undefined')
      window.localStorage.setItem(key, JSON.stringify({ site_id, site_name }))
  } catch {
    /* In-memory settings continue to work. */
  }
}
