/** PC 后台入口（Element Plus） */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { ElMessage } from 'element-plus'
// 命令式服务（ElMessage/ElMessageBox/ElLoading）的样式，组件样式由 ElementPlusResolver 按需引入
import 'element-plus/theme-chalk/el-message.css'
import 'element-plus/theme-chalk/el-message-box.css'
import 'element-plus/theme-chalk/el-notification.css'
import 'element-plus/theme-chalk/el-loading.css'
import AppAdmin from './AppAdmin.vue'
import { adminRouter } from './router/admin'
import { setUnauthorizedHandler, onBatchClosed } from './api/http'
import { setupAdminErrorHandler } from './utils/adminErrorHandler'
import { useAdminAuthStore } from './stores/adminAuth'
import './styles/admin.scss'

const app = createApp(AppAdmin)
app.use(createPinia())
app.use(adminRouter)

// 4010（后台登录过期）：清本地登录标志并跳登录页（http 统一钩子）
setUnauthorizedHandler(() => {
  const auth = useAdminAuthStore()
  auth.clear()
  ElMessage.warning('登录已过期，请重新登录')
  if (adminRouter.currentRoute.value.name !== 'AdminLogin') {
    adminRouter.replace({ name: 'AdminLogin' })
  }
})

// 4230（批次已结束）：全局提示只读（具体页面也会隐藏写操作）
onBatchClosed(() => {
  ElMessage.info('该批次已结束，后台进入只读状态')
})

// 4095 级联删除确认 / 4096 批次已存在跳转（Element Plus 交互）
setupAdminErrorHandler()

app.mount('#app-admin')
