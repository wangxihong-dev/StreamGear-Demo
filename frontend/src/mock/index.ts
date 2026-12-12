/**
 * mock 层入口（仅 VITE_USE_MOCK=true 时由 http.ts 动态加载）。
 * 手写 Promise + setTimeout，不引入 mock 库；业务代码无任何 mock 分支。
 */
export { mockRequest } from './server'
