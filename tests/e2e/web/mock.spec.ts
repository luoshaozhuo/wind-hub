import { expect, test } from '@playwright/test'
import { tour } from './routes'
test('demo navigation', async ({ page }) => {
  test.setTimeout(120000)
  await page.goto('/')
  await expect(page.getByText(/独立演示数据/).first()).toBeVisible({ timeout: 20000 })
  await tour(page)
})
