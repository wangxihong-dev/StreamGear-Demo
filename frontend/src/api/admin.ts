/** 后台口令接口（api-contract 第 13 章，F-12）；登录态为 HttpOnly cookie */
import { post } from './http'
import type { LoginResult } from './types'

/** 13.1 口令校验（成功由 Set-Cookie 下发 admin_token） */
export function login(password: string): Promise<LoginResult> {
  return post<LoginResult>('/api/v1/admin/auth/login', { password })
}

/** 13.2 登出（清除 cookie） */
export function logout(): Promise<unknown> {
  return post<unknown>('/api/v1/admin/auth/logout')
}
