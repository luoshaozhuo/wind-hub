import initSqlJs from 'sql.js'
import { graphDictionaryFields } from './src/native-config/catalog'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { defineConfig, loadEnv, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'

const fileName = 'config-presets/windhub_configuration.sqlite3'

function serveSeed(source: Buffer): Plugin {
  return {
    name: 'windhub-deploy-seed',
    generateBundle() {
      this.emitFile({ type: 'asset', fileName, source })
    },
    configureServer(server) {
      server.middlewares.use('/' + fileName, (_req, res) => {
        res.setHeader('Content-Type', 'application/x-sqlite3')
        res.end(source)
      })
    },
  }
}

export default defineConfig(async ({ mode }) => {
  const demoWorkspace = mode === 'mock' && loadEnv(mode, process.cwd()).VITE_DEMO_WORKSPACE === '1'
  const seed = readFileSync(
    new URL(
      demoWorkspace
        ? './release-baseline/default_db.sqlite3'
        : mode === 'mock'
          ? '../../deploy/windhub_configuration.sqlite3'
          : './release-baseline/original_db.sqlite3',
      import.meta.url,
    ),
  )
  const { Database } = await initSqlJs()
  const database = new Database(seed)
  // Only public dictionary fields may be embedded for the legacy read-only viewer.
  const dictionary: Record<string, unknown[]> = {}
  try {
    for (const [table, columns] of Object.entries(graphDictionaryFields)) {
      if (!table.startsWith('meta_') && table !== 'pt_business_point') continue
      const rows = database.exec(`SELECT ${columns.join(',')} FROM ${table}`)[0]?.values ?? []
      dictionary[table] = rows.map((row) =>
        Object.fromEntries(columns.map((key, i) => [key, row[i]])),
      )
    }
  } finally {
    database.close()
  }
  return {
    plugins: [vue(), mode === 'mock' && serveSeed(seed)],
    define: {
      __WINDHUB_DICTIONARY__: JSON.stringify(dictionary),
      __WINDHUB_SEED_SHA256__: JSON.stringify(createHash('sha256').update(seed).digest('hex')),
    },
    server: {
      host: '0.0.0.0',
      port: 5173,
      proxy: {
        '/api': 'http://127.0.0.1:8080',
      },
    },
  }
})
