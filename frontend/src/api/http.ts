/**
 * axios 实例与统一请求封装
 * - 除导出（blob）与飞书发送（逐条结果）外，全部按 { code, message, data } 解包；
 * - code!==0 抛出 ApiError，由页面按错误码表处理（4001 弹确认 / 4010 跳登录 / 4090 拦截框 / 4230 只读 / 5030、5040 重试）；
 * - withCredentials 携带后台 HttpOnly cookie；上传超时 35s（architecture 4.4）；
 * - VITE_USE_MOCK=true 时整体走手写 mock 适配器（src/mock），业务代码无 mock 分支。
 */
import axios, {
  type AxiosRequestConfig,
  type AxiosInstance,
  type AxiosError,
} from 'axios'
import { ErrorCode, type Envelope } from './types'

export const USE_MOCK: boolean =
  (import.meta.env.VITE_USE_MOCK ?? 'false').toLowerCase() === 'true'

const BASE_URL: string = import.meta.env.VITE_API_BASE ?? ''

/** 统一业务错误（携带 code、message、data、HTTP 状态） */
export class ApiError extends Error {
  code: number
  data: unknown
  httpStatus: number
  constructor(
    code: number,
    message: string,
    data?: unknown,
    httpStatus?: number,
  ) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.data = data
    this.httpStatus = httpStatus ?? code
  }
}

export interface RequestOptions {
  /** query 参数 */
  params?: Record<string, unknown>
  /** 请求体 */
  data?: unknown
  headers?: Record<string, string>
  /** 单次请求超时（ms），默认 20s；上传用 35s */
  timeout?: number
  /** 二进制下载（导出） */
  responseType?: 'blob'
}

const instance: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  withCredentials: true,
  timeout: 20000,
})

/* ---- 全局错误钩子（仅特定码需要跨页面统一处理） ---- */

let unauthorizedHandler: (() => void) | null = null
/** 注册 4010（后台登录过期）统一跳转，由 PC 入口注册 */
export function setUnauthorizedHandler(fn: () => void): void {
  unauthorizedHandler = fn
}

const batchClosedListeners = new Set<() => void>()
/** 订阅 4230（批次已结束），用于全局置只读 */
export function onBatchClosed(fn: () => void): () => void {
  batchClosedListeners.add(fn)
  return () => batchClosedListeners.delete(fn)
}

/* ---- 4095 级联删除确认 / 4096 已存在：PC 入口注册交互处理器 ---- */

/** 重试函数：以参数覆盖（如 force=1）重发同一请求 */
export type RetryFn = (overrides: {
  params?: Record<string, unknown>
  data?: unknown
}) => Promise<unknown>

/**
 * 业务错误交互处理器（由 PC 入口注册，需要 Element Plus）：
 * - 4095：弹级联删除确认，勾选后以 force=1 调 retry；
 * - 4096：toast/弹窗提示已存在并可跳转；
 * 返回值作为请求结果（用户取消时返回 undefined，按静默完成处理，不再抛错）。
 */
export type BusinessErrorHandler = (
  err: ApiError,
  retry: RetryFn,
) => Promise<unknown>

let businessErrorHandler: BusinessErrorHandler | null = null
/** 注册 4095/4096 全局业务错误处理器（PC 入口注册） */
export function setBusinessErrorHandler(fn: BusinessErrorHandler): void {
  businessErrorHandler = fn
}

/** 需要走交互处理器的错误码（4095 级联删除、4096 批次已存在） */
const INTERACTIVE_ERROR_CODES = new Set<number>([
  ErrorCode.BATCH_NOT_EMPTY,
  ErrorCode.BATCH_EXISTS,
])

function dispatchBusinessError(err: ApiError): void {
  if (err.code === ErrorCode.UNAUTHORIZED && unauthorizedHandler) {
    unauthorizedHandler()
  }
  if (err.code === ErrorCode.BATCH_CLOSED) {
    batchClosedListeners.forEach((fn) => fn())
  }
}

/** 网络/超时/5xx 归一为 ApiError，便于页面失败卡片统一处理 */
function normalizeAxiosError(err: unknown): ApiError {
  const ax = err as AxiosError<Envelope<unknown>>
  // 后端返回了非 2xx 且带 envelope（axios 默认对 4xx/5xx reject）
  if (ax?.response?.data && typeof (ax.response.data as Envelope<unknown>).code === 'number') {
    const env = ax.response.data as Envelope<unknown>
    return new ApiError(env.code, env.message, env.data, ax.response.status)
  }
  if (ax?.code === 'ECONNABORTED' || ax?.message?.includes('timeout')) {
    return new ApiError(
      ErrorCode.RECOGNIZE_TIMEOUT,
      '请求超时，请重试',
      null,
      504,
    )
  }
  if (ax?.response?.status && ax.response.status >= 500) {
    return new ApiError(
      ErrorCode.SERVER_ERROR,
      '服务繁忙，请稍后重试',
      null,
      ax.response.status,
    )
  }
  if (!ax?.response) {
    return new ApiError(ErrorCode.SERVER_ERROR, '网络异常，请检查内网连接后重试', null, 0)
  }
  return new ApiError(
    ErrorCode.SERVER_ERROR,
    ax.message || '服务繁忙，请稍后重试',
    null,
    ax.response.status,
  )
}

async function doRealRequest<T>(
  method: string,
  url: string,
  opts: RequestOptions,
): Promise<T> {
  const axiosConfig: AxiosRequestConfig = {
    url,
    method,
    params: opts.params,
    data: opts.data,
    headers: opts.headers,
    timeout: opts.timeout,
    responseType: opts.responseType,
  }
  // 清理 params 中 undefined/null（分页可选参数等）
  if (axiosConfig.params) {
    const cleaned: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(axiosConfig.params)) {
      if (v !== undefined && v !== null && v !== '') cleaned[k] = v
    }
    axiosConfig.params = cleaned
  }
  const res = await instance.request(axiosConfig)

  // 导出：返回二进制，由 download 工具解析文件名
  if (opts.responseType === 'blob') {
    return res as T
  }
  const envelope = res.data as Envelope<T>
  if (envelope && typeof envelope.code === 'number') {
    if (envelope.code === ErrorCode.SUCCESS) {
      return envelope.data
    }
    // 非成功码统一抛 ApiError，交互/全局处理在 request 集中进行（真实与 mock 共用）
    throw new ApiError(envelope.code, envelope.message, envelope.data, res.status)
  }
  return res.data as T
}

/** 统一请求入口（mock 开关在此切换，业务层无感知） */
export async function request<T>(
  method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  url: string,
  opts: RequestOptions = {},
): Promise<T> {
  try {
    if (USE_MOCK) {
      const { mockRequest } = await import('@/mock')
      return await mockRequest<T>(method, url, opts)
    }
    return await doRealRequest<T>(method, url, opts)
  } catch (e) {
    const err = e instanceof ApiError ? e : normalizeAxiosError(e)
    // 4095/4096：交 PC 交互处理器（级联确认重试 / 已存在跳转），真实与 mock 共用；
    // 处理器返回 undefined（用户取消）时按静默完成处理，不抛错。
    if (INTERACTIVE_ERROR_CODES.has(err.code) && businessErrorHandler) {
      const retry: RetryFn = (overrides) =>
        request(method, url, {
          ...opts,
          params: { ...(opts.params ?? {}), ...(overrides.params ?? {}) },
          data: overrides.data !== undefined ? overrides.data : opts.data,
        })
      const handled = await businessErrorHandler(err, retry)
      return handled as T
    }
    // 4010/4230 等全局副作用
    dispatchBusinessError(err)
    throw err
  }
}

/* ---- 便捷方法 ---- */

export const get = <T>(url: string, params?: Record<string, unknown>, opts?: RequestOptions): Promise<T> =>
  request<T>('GET', url, { ...opts, params })

export const post = <T>(url: string, data?: unknown, opts?: RequestOptions): Promise<T> =>
  request<T>('POST', url, { ...opts, data })

export const put = <T>(url: string, data?: unknown, opts?: RequestOptions): Promise<T> =>
  request<T>('PUT', url, { ...opts, data })

/** DELETE 可带 JSON body（如软删除 8.8） */
export const del = <T>(url: string, data?: unknown, opts?: RequestOptions): Promise<T> =>
  request<T>('DELETE', url, { ...opts, data })

/** multipart 上传（识别/手动/无码/损坏），超时 35s */
export function upload<T>(
  url: string,
  form: FormData,
  opts?: { onUploadProgress?: (percent: number) => void; timeout?: number },
): Promise<T> {
  return request<T>('POST', url, {
    data: form,
    timeout: opts?.timeout ?? 35000,
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
