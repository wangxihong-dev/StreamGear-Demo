/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  // 所有 .vue 组件的通用类型
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>
  export default component
}

interface ImportMetaEnv {
  /** 是否启用前端手写 mock 层（true/false） */
  readonly VITE_USE_MOCK?: string
  /** 接口基础地址，默认留空走同源（dev 由 Vite 代理，prod 由 nginx 反代） */
  readonly VITE_API_BASE?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
