import { sessionHeaders } from './authorization'
const checks = new Map<string, { signature: string; expires: number }>()
function signature(action: string, scope: unknown) {
  return JSON.stringify([sessionHeaders()['X-CSRF-Token'], action, scope])
}
export function issueCheck(action: string, scope: unknown) {
  const now = Date.now()
  for (const [key, check] of checks) if (check.expires <= now) checks.delete(key)
  const confirmation_id = crypto.randomUUID(),
    expires = now + 60000
  checks.set(confirmation_id, { signature: signature(action, scope), expires })
  return { confirmation_id, expires_at: new Date(expires).toISOString() }
}
export function consumeCheck(id: string, action: string, scope: unknown) {
  const check = checks.get(id)
  if (!check || check.expires <= Date.now() || check.signature !== signature(action, scope))
    return false
  checks.delete(id)
  return true
}
