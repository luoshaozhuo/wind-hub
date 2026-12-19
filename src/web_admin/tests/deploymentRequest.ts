import { createPinia, setActivePinia } from 'pinia'
import { sessionHeaders } from '../src/mocks/authorization'
const url = 'http://wind-hub-mock.test/api/v1/deployment'
export function readDeployment(farm: string) {
  setActivePinia(createPinia())
  return fetch(url + '?farm_id=' + encodeURIComponent(farm))
}
export async function postDeployment(farm_id: string, body: Record<string, unknown>) {
  const { plan_digest } = await (await readDeployment(farm_id)).json()
  return fetch(url + ('plan' in body ? '/plans' : '/actions'), {
    method: 'POST',
    headers: {
      ...sessionHeaders(),
      'Content-Type': 'application/json',
      'Idempotency-Key': crypto.randomUUID(),
    },
    body: JSON.stringify({ farm_id, plan_digest, ...body }),
  })
}
