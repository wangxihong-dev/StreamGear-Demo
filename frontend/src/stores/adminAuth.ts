/**
 * PC 后台登录态（HttpOnly cookie 由浏览器持有，JS 不可读）。
 * 这里仅记录"已登录"标志（sessionStorage，刷新标签页保留），用于路由守卫；
 * 真正鉴权以 admin_token cookie 为准，失效时 4010 统一回登录页。
 */
import { defineStore } from 'pinia'
import { login as apiLogin, logout as apiLogout } from '@/api/admin'

const KEY = 'streamgear_admin_logged_in'

export const useAdminAuthStore = defineStore('adminAuth', {
  state: () => ({
    isLoggedIn:
      typeof sessionStorage !== 'undefined' &&
      sessionStorage.getItem(KEY) === '1',
    expiresAt: '' as string,
  }),
  actions: {
    async login(password: string) {
      const data = await apiLogin(password)
      this.isLoggedIn = true
      this.expiresAt = data.expires_at
      try {
        sessionStorage.setItem(KEY, '1')
      } catch {
        /* ignore */
      }
    },
    async logout() {
      try {
        await apiLogout()
      } catch {
        /* 即使登出接口失败也清本地状态 */
      }
      this.clear()
    },
    clear() {
      this.isLoggedIn = false
      this.expiresAt = ''
      try {
        sessionStorage.removeItem(KEY)
      } catch {
        /* ignore */
      }
    },
  },
})
