import { expect, test } from '@playwright/test'
import { tour } from './routes'
test('HTTPS login, authenticated preferences and navigation', async ({ page }) => {
  test.setTimeout(120000)
  expect((await page.request.get('/openapi.json')).status()).toBe(404)
  const current = '/api/v1/sessions/current'
  expect((await page.request.get(current)).status()).toBe(401)
  await page.goto('/')
  await page.locator('input').first().fill('admin')
  await page.locator('input[type=password]').fill(process.env.WH_E2E_PASSWORD!)
  const login = page.waitForResponse(
    (r) => r.url().endsWith('/api/v1/sessions') && r.request().method() === 'POST',
  )
  await page.locator('button[type=submit]').click()
  const response = await login
  expect(response.status()).toBe(200)
  const headers = {
    'X-CSRF-Token': response.headers()['x-csrf-token'],
    'Idempotency-Key': crypto.randomUUID(),
    Origin: new URL(page.url()).origin,
  }
  const data = { theme: 'dark', language: 'zh-CN', layout: 0 }
  const patch = () => page.request.patch(current + '/preferences', { headers, data })
  expect((await patch()).status()).toBe(200)
  expect((await patch()).status()).toBe(200)
  await page.reload()
  expect((await (await page.request.get(current)).json()).preferences).toMatchObject(data)
  await tour(page)
})
