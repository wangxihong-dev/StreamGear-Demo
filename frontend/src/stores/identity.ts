/**
 * H5 身份（无登录态）：身份（技术人员/店长）与姓名存 localStorage，
 * 随写接口以 photographer_role/photographer_name、claimer_name 提交。
 */
import { defineStore } from 'pinia'
import type { PhotographerRole } from '@/api/types'

const STORAGE_KEY = 'streamgear_identity'

interface IdentityState {
  role: PhotographerRole | null
  name: string
}

function loadFromStorage(): IdentityState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<IdentityState>
      if (
        (parsed.role === 'tech' || parsed.role === 'store_manager') &&
        typeof parsed.name === 'string'
      ) {
        return { role: parsed.role, name: parsed.name }
      }
    }
  } catch {
    /* ignore */
  }
  return { role: null, name: '' }
}

export const useIdentityStore = defineStore('identity', {
  state: (): IdentityState => loadFromStorage(),
  getters: {
    /** 是否已选择身份并填写姓名 */
    isReady: (s): boolean => !!s.role && s.name.trim().length > 0,
    isTech: (s): boolean => s.role === 'tech',
    isManager: (s): boolean => s.role === 'store_manager',
  },
  actions: {
    setIdentity(role: PhotographerRole, name: string) {
      this.role = role
      this.name = name.trim()
      this.persist()
    },
    updateName(name: string) {
      this.name = name.trim()
      this.persist()
    },
    /** 退出/切换身份 */
    reset() {
      this.role = null
      this.name = ''
      try {
        localStorage.removeItem(STORAGE_KEY)
      } catch {
        /* ignore */
      }
    },
    persist() {
      try {
        localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({ role: this.role, name: this.name }),
        )
      } catch {
        /* ignore */
      }
    },
  },
})
