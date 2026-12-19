import { expect, test } from '@playwright/test'

for (const width of [390, 1440]) {
  test('session outage hides protected data and supports retry at ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    const session = '**/api/v1/sessions/current'
    await page.route(session, (route) => route.abort('connectionrefused'))
    await page.goto('/#/admin/Users')
    await expect(page.getByText('无法获取会话')).toBeVisible({ timeout: 15000 })
    await expect(page.getByText('用户列表', { exact: true })).toHaveCount(0)
    const retry = page.waitForRequest(session)
    await page.getByRole('button', { name: '重试' }).click()
    await retry
    await expect(page.getByText('无法获取会话')).toBeVisible()
    await expect(page.getByText('用户列表', { exact: true })).toHaveCount(0)
  })
}
