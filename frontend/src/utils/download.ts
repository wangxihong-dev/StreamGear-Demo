/**
 * 二进制导出下载工具
 * - 请求带 responseType:'blob'；
 * - 从 Content-Disposition 解析服务端文件名（支持 filename 与 filename*=UTF-8'' 两种），
 *   解析失败时使用调用方提供的兜底名；
 * - 单房 xlsx / 多房 zip 均为 Blob，触发浏览器下载。
 */
import type { AxiosResponse } from 'axios'
import { request } from '@/api/http'

export interface DownloadResult {
  blob: Blob
  filename: string
}

/** 解析 Content-Disposition 中的文件名 */
function parseFilename(disposition: string | undefined, fallback: string): string {
  if (!disposition) return fallback
  // 优先 filename*=UTF-8''%E4%B8%AD...
  const star = /filename\*\s*=\s*([^']+)'([^']*)'(.+?)(?:\s*;|$)/i.exec(disposition)
  if (star && star[3]) {
    try {
      return decodeURIComponent(star[3].trim())
    } catch {
      /* ignore */
    }
  }
  const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(disposition)
  if (plain && plain[1]) {
    try {
      return decodeURIComponent(plain[1].trim())
    } catch {
      return plain[1].trim()
    }
  }
  return fallback
}

/** 发起导出请求并触发浏览器下载 */
export async function downloadExport(
  url: string,
  params: Record<string, unknown>,
  fallbackFilename: string,
): Promise<DownloadResult> {
  const res = await request<AxiosResponse<Blob> | DownloadResult>(
    'GET',
    url,
    { params, responseType: 'blob' },
  )

  // 真实接口返回 AxiosResponse
  if ((res as AxiosResponse<Blob>).data instanceof Blob) {
    const ax = res as AxiosResponse<Blob>
    const filename = parseFilename(
      ax.headers?.['content-disposition'] as string | undefined,
      fallbackFilename,
    )
    return { blob: ax.data, filename }
  }
  // mock 适配器直接返回 DownloadResult
  return res as DownloadResult
}

/** 浏览器侧保存文件 */
export function saveBlob(blob: Blob, filename: string): void {
  const href = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  // 延迟回收，确保下载已开始
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}
