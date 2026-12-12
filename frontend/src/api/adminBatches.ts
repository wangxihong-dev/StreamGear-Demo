/**
 * 后台批次管理接口（api-contract 4.5~4.7，F-02）【admin】
 * 自主创建、重新打开、删除（force 级联）。
 */
import { del, post } from './http'
import type { Batch, BatchType, DeleteBatchResult } from './types'

/** 4.5 自主创建批次（支持任意日期；同日期同类型已存在 -> 4096） */
export function createBatch(payload: {
  batch_type: BatchType
  batch_date: string
  batch_name?: string
  created_by_name?: string
}): Promise<Batch> {
  return post<Batch>('/api/v1/admin/batches', payload)
}

/** 4.6 重新打开批次（closed→open；已 open 幂等返回原批次） */
export function reopenBatch(batchId: number): Promise<Batch> {
  return post<Batch>(`/api/v1/admin/batches/${batchId}/reopen`, {})
}

/** 4.7 删除批次（force=0 空批次物理删除；非空返回 4095；force=1 级联软删） */
export function deleteBatch(
  batchId: number,
  force = 0,
): Promise<DeleteBatchResult> {
  return del<DeleteBatchResult>(
    `/api/v1/admin/batches/${batchId}`,
    undefined,
    { params: { force } },
  )
}
