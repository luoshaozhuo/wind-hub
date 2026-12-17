import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'

const pathPrefix = 'config-presets/'

function releaseDatabaseAssets(includeDefault: boolean): Plugin {
  function read(name: 'original_db' | 'default_db') {
    const directory = new URL('./release-baseline/', import.meta.url)
    const bytes = readFileSync(new URL(name + '.sqlite3', directory))
    const metadata = readFileSync(new URL(name + '.manifest.json', directory))
    const manifest = JSON.parse(metadata.toString()) as Record<string, unknown>
    if (
      bytes.length !== (name === 'original_db' ? manifest.original_db_size : manifest.size) ||
      createHash('sha256').update(bytes).digest('hex') !==
        (name === 'original_db' ? manifest.original_db_sha256 : manifest.sha256)
    ) {
      throw Error(name + ' 校验失败，不生成发布包。')
    }
    return { bytes, metadata }
  }
  const files = () =>
    (includeDefault
      ? (['original_db', 'default_db'] as const)
      : (['original_db'] as const)
    ).flatMap((name) => {
      const asset = read(name)
      const publishedName = name === 'default_db' ? 'working_db' : name
      return [
        [publishedName + '.sqlite3', asset.bytes] as const,
        [publishedName + '.manifest.json', asset.metadata] as const,
      ]
    })
  return {
    name: 'windhub-release-database-assets',
    generateBundle() {
      for (const [name, source] of files())
        this.emitFile({ type: 'asset', fileName: pathPrefix + name, source })
    },
    configureServer(server) {
      const assets: Map<string, Buffer> = new Map(files())
      server.middlewares.use('/config-presets', (req, res, next) => {
        const name = req.url?.split('?', 1)[0]?.replace(/^\//, '') ?? ''
        const payload = assets.get(name)
        if (!payload) return next()
        res.setHeader(
          'Content-Type',
          name.endsWith('.json') ? 'application/json' : 'application/x-sqlite3',
        )
        res.end(payload)
      })
    },
  }
}

export default defineConfig(({ mode }) => {
  const includeDefault =
    mode === 'mock' ||
    process.env.WINDHUB_INCLUDE_WORKING_DB === '1' ||
    process.env.WINDHUB_INCLUDE_DEFAULT_DB === '1'
  return {
    plugins: [vue(), releaseDatabaseAssets(includeDefault)],
    define: { __WINDHUB_DEFAULT_DB_INCLUDED__: JSON.stringify(includeDefault) },
    server: {
      host: '0.0.0.0',
      port: 5173,
      proxy: {
        '/api': 'http://127.0.0.1:8080',
      },
    },
  }
})
