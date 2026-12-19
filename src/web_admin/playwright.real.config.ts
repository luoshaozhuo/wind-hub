import { randomBytes } from 'node:crypto'
import { existsSync } from 'node:fs'
import { join } from 'node:path'

import { defineConfig } from '@playwright/test'

// Real HTTPS Web Server and built UI. Device chains are verified separately.
process.env.WH_E2E_PASSWORD ??= randomBytes(32).toString('hex')
function browserEnv(): Record<string, string> {
  const env = { ...process.env } as Record<string, string>
  const condaLib = process.env.CONDA_PREFIX ? join(process.env.CONDA_PREFIX, 'lib') : ''
  if (condaLib && existsSync(condaLib)) {
    env.LD_LIBRARY_PATH = env.LD_LIBRARY_PATH ? `${condaLib}:${env.LD_LIBRARY_PATH}` : condaLib
  }
  return env
}

export default defineConfig({
  testDir: '../../tests/web_admin/e2e',
  testMatch: 'real_backend.spec.ts',
  timeout: 60_000,
  expect: { timeout: 20_000 },
  retries: 0,
  use: {
    ignoreHTTPSErrors: true,
    baseURL: 'https://127.0.0.1:15175',
    viewport: { width: 1920, height: 1080 },
    launchOptions: { env: browserEnv() },
  },
  webServer: {
    command: 'PYTHONPATH=../..:.. exec python3 ../../tests/web_admin/e2e/real_backend_stack.py',
    url: 'https://127.0.0.1:15175/health/ready',
    ignoreHTTPSErrors: true,
    reuseExistingServer: false,
    timeout: 90000,
    gracefulShutdown: { signal: 'SIGTERM', timeout: 25000 },
  },
})
