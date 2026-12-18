import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { VueQueryPlugin } from '@tanstack/vue-query'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import recipe from './styles/theme.json'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import App from './App.vue'
import { queryClient } from './api/queryClient'
import './styles/theme.css'
import './styles/components.css'
import './styles/layout.css'
import './styles/workbench.css'

// 内嵌标注预览直接复用 MSW handlers，避免 Service Worker 握手阻塞 Vue 挂载。
function installReviewFetch() {
  const fetchResource = window.fetch.bind(window)
  window.fetch = async (input, init) => {
    const url = new URL(input instanceof Request ? input.url : input, document.baseURI)
    if (url.origin !== location.origin || !url.pathname.startsWith('/api/v1/')) {
      return fetchResource(input, init)
    }
    const request = new Request(input, init)
    const { respond } = await import('./mocks/reviewApi')
    return respond(request)
  }
}

async function bootstrap() {
  document.documentElement.classList.toggle('dark', Boolean(recipe.dark))
  if (import.meta.env.VITE_API_MODE === 'mock' && import.meta.env.VITE_REVIEW === '1') {
    installReviewFetch()
  } else if (import.meta.env.VITE_API_MODE === 'mock') {
    try {
      const { worker } = await import('./mocks/browser')
      await worker.start({ onUnhandledRequest: 'bypass' })
    } catch (error) {
      // 明确报错后继续 mount：页面以 API OFFLINE 形态可用，不静默白屏。
      console.error('[wind-hub-admin] MSW mock worker failed to start:', error)
    }
  }

  createApp(App)
    .use(createPinia())
    .use(VueQueryPlugin, { queryClient })
    .use(ElementPlus, { locale: zhCn })
    .mount('#app')
}

void bootstrap().catch((error) => {
  console.error('[wind-hub-admin] startup failed', error)
  const root = document.getElementById('app')
  if (root) root.textContent = 'Web Admin 启动失败，请刷新重试。' + String(error)
})
