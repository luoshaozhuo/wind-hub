// 浏览器端 MSW worker：仅 mock 模式（VITE_API_MODE=mock）由 main.ts 动态加载。
import { setupWorker } from 'msw/browser'
import { http, HttpResponse } from 'msw'
import { handlers } from './handlers'

export const worker = setupWorker(
  ...handlers,
  http.all('*/api/v1/*', () =>
    HttpResponse.json({ error: { message: '模拟服务未提供此接口。' } }, { status: 404 }),
  ),
)
