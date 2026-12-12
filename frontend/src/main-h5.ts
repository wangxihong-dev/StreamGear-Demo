/** H5 入口（移动端，Vant） */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { Lazyload } from 'vant'
// 命令式 API 的样式（模板内组件样式由 VantResolver 按需自动引入）
import 'vant/es/toast/style'
import 'vant/es/dialog/style'
import 'vant/es/notify/style'
import 'vant/es/image-preview/style'
import AppH5 from './AppH5.vue'
import { h5Router } from './router/h5'
import { onBatchClosed } from './api/http'
import { useCurrentBatchStore } from './stores/currentBatch'
import './styles/h5.scss'

const app = createApp(AppH5)
const pinia = createPinia()
app.use(pinia)
app.use(h5Router)
app.use(Lazyload)
app.mount('#app-h5')

// 收到 4230（批次已结束）时全局置只读
onBatchClosed(() => {
  useCurrentBatchStore(pinia).markClosed()
})
