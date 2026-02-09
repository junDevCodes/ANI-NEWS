import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './styles/main.css'
import { logError } from '@/utils/logger'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)

app.config.errorHandler = (err, instance, info) => {
  logError('Vue 전역 오류가 발생했습니다.', {
    error: err instanceof Error ? err.message : String(err),
    component: instance?.$options?.name ?? 'unknown',
    info
  })
}

app.mount('#app')
