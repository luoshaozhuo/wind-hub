// 在已授权、可丢弃的仿真项目运行。仅放行给定三机和精确历史区间。
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const { TEST_URL, R1_PASS, AR100_ISOLATED, BEGIN_UTC, END_UTC, PROJECT_DIGEST } = process.env
const devices = ['WTG_ADS_SIM', 'WTG_I104_SIM', 'WTG_SIM01']
const button = (root, name) => root.getByRole('button', { name, exact: true })

async function run(browser) {
  assert.equal(AR100_ISOLATED, 'disposable-simulation')
  assert.match(TEST_URL, /^https?:\/\/(localhost|127\.0\.0\.1):[0-9]+$/)
  assert.match(PROJECT_DIGEST, /^[a-f0-9]{64}$/)
  for (const t of [BEGIN_UTC, END_UTC]) {
    assert.equal(new Date(t).toISOString(), t)
    assert.ok(t.endsWith('.000Z'))
  }
  assert.ok(BEGIN_UTC < END_UTC && Date.parse(END_UTC) < Date.now())
  const page = await browser.newPage({ timezoneId: 'UTC', ignoreHTTPSErrors: true,
    serviceWorkers: 'block', viewport: { width: 1440, height: 960 } })
  await page.route('**/*', async route => {
    const req = route.request()
    if (new URL(req.url()).origin !== TEST_URL) return route.abort()
    if (['GET', 'HEAD'].includes(req.method()) || req.url() === TEST_URL + '/api/v1/sessions')
      return route.continue()
    return route.abort()
  })
  await page.goto(TEST_URL)
  await page.locator('input').first().fill('admin')
  await page.locator('input[type=password]').fill(R1_PASS)
  await page.locator('button[type=submit]').click()
  await page.locator('main.app-main').waitFor()
  async function read(path) {
    const r = await page.request.get(TEST_URL + '/api/v1/' + path, { maxRedirects: 0 })
    assert.equal(r.status(), 200)
    return r.json()
  }
  assert.equal((await read('project')).base_digest, PROJECT_DIGEST)
  const query = new URLSearchParams({ farm_id: 'simulation', target_scope: 'DEVICE',
    from: BEGIN_UTC, to: END_UTC })
  for (const id of devices) query.append('target_ids', id)
  async function results() {
    const data = await read('evaluations?' + query)
    assert.ok(!data.next_cursor && data.total === data.items.length)
    const rows = data.items.filter(r => r.task_id === 'tracking-sim')
    console.log(JSON.stringify({ at: Date.now(), rows }))
    return rows
  }
  const before = await results()
  assert.ok(before.length)
  await page.goto(TEST_URL + '/#/energy/EnergyResults')
  await button(page, '历史结果管理').click()
  const scope = page.locator('.el-drawer:visible .operations')
  await scope.getByText('tracking-sim', { exact: true }).first().waitFor()
  await button(scope, '全选当前任务对象').click()
  const inputs = scope.locator('.el-range-input')
  for (const [i, t] of [BEGIN_UTC, END_UTC].entries()) {
    await inputs.nth(i).fill(t.slice(0, 19).replace('T', ' '))
    await inputs.nth(i).press('Tab')
  }
  await scope.locator('h3').first().click()
  async function submit(action, persist) {
    const path = persist === undefined ? 'evaluation-deletions' : 'replays'
    const url = TEST_URL + '/api/v1/' + path
    await button(scope, action).click()
    await page.route(url, async route => {
      const req = route.request()
      const b = req.postDataJSON()
      const s = b?.scope
      if (req.method() !== 'POST' || b.farm_id !== 'simulation' || b.task_id !== 'tracking-sim'
          || s?.farm_id !== 'simulation' || s.target_scope !== 'DEVICE'
          || JSON.stringify([...s.target_ids].sort()) !== JSON.stringify(devices)
          || s.window.start !== BEGIN_UTC || s.window.end !== END_UTC || b.persist !== persist)
        return route.abort()
      return route.continue()
    }, { times: 1 })
    const [reply] = await Promise.all([page.waitForResponse(url),
      button(page.locator('.el-message-box:visible'), action).click()])
    assert.equal(reply.status(), 202)
    const id = (await reply.json()).key.operation_id
    assert.match(id, /^[a-f0-9]{32}$/)
    for (let n = 0; n < 90; n++) {
      const op = await read('evaluation-operations/' + id + '?farm_id=simulation')
      assert.equal(op.key.operation_id, id)
      if (!['QUEUED', 'RUNNING', 'PAUSED'].includes(op.state)) {
        console.log(JSON.stringify({ action, op }))
        assert.equal(op.state, 'COMPLETED')
        return results()
      }
      await new Promise(resolve => setTimeout(resolve, 1000))
    }
    throw Error('operation still unresolved ' + id)
  }
  assert.deepEqual(await submit('临时试算', false), before)
  const replayed = await submit('历史重算', true)
  assert.ok(replayed.length)
  assert.deepEqual(await submit('删除结果'), [])
  assert.equal((await submit('历史重算', true)).length, replayed.length)
}

chromium.launch().then(async browser => {
  try { await run(browser) } finally { await browser.close() }
}).catch(error => { console.error(error); process.exitCode = 1 })
