/** 批次接口（api-contract 第 4 章，F-02） */
import { get, post } from './http'
import type { Batch, BatchType, Paged } from './types'

/** 4.1 查询当前批次（当天无 full_zone 时 data 为 null；daily 未懒创建也为 null） */
export function getCurrentBatch(batchType: BatchType = 'full_zone'): Promise<Batch | null> {
  return get<Batch | null>('/api/v1/batches/current', { batch_type: batchType })
}

/** 4.2 一键创建当天集中盘点批次（幂等） */
export function createTodayFullZone(createdByName: string): Promise<Batch> {
  return post<Batch>('/api/v1/batches/full-zone/today', { created_by_name: createdByName })
}

/** 4.3 结束批次【admin】（幂等） */
export function closeBatch(batchId: number, closedByName: string): Promise<Batch> {
  return post<Batch>(`/api/v1/admin/batches/${batchId}/close`, { closed_by_name: closedByName })
}

/** 4.4 历史批次列表（按 batch_date 倒序） */
export function listBatches(params: {
  batch_type?: BatchType
  page?: number
  page_size?: number
}): Promise<Paged<Batch>> {
  return get<Paged<Batch>>('/api/v1/batches', params as Record<string, unknown>)
}
