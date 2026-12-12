/** 导出接口（api-contract 第 12 章，F-14 / F-15，均 admin、GET 二进制） */
import { downloadExport, saveBlob, type DownloadResult } from '@/utils/download'
import type { RoomType } from './types'

export interface ExportQuery {
  batch_id: number
  room_type?: RoomType
  floor?: number
  /** 勾选导出的房间，逗号分隔 */
  room_ids?: number[]
}

function buildQuery(q: ExportQuery): Record<string, unknown> {
  const params: Record<string, unknown> = { batch_id: q.batch_id }
  if (q.room_type) params.room_type = q.room_type
  if (q.floor !== undefined && q.floor !== null) params.floor = q.floor
  if (q.room_ids && q.room_ids.length > 0) params.room_ids = q.room_ids.join(',')
  return params
}

/** 12.1 按房间盘点表（单房 xlsx / 多房 zip） */
export async function exportStocktake(q: ExportQuery): Promise<DownloadResult> {
  const r = await downloadExport(
    '/api/v1/admin/exports/stocktake',
    buildQuery(q),
    '按房间盘点表.zip',
  )
  saveBlob(r.blob, r.filename)
  return r
}

/** 12.3 重复编码清单 */
export async function exportDuplicate(q: ExportQuery): Promise<DownloadResult> {
  const r = await downloadExport(
    '/api/v1/admin/exports/duplicate',
    buildQuery(q),
    '重复编码清单.xlsx',
  )
  saveBlob(r.blob, r.filename)
  return r
}

/** 12.4 损坏清单（缩略图内嵌） */
export async function exportDamage(q: ExportQuery): Promise<DownloadResult> {
  const r = await downloadExport(
    '/api/v1/admin/exports/damage',
    buildQuery(q),
    '损坏清单.xlsx',
  )
  saveBlob(r.blob, r.filename)
  return r
}
