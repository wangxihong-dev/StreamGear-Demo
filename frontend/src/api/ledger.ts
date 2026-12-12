/** 全局台账接口（api-contract 20.1/20.2，F-22）【admin】 */
import { get } from './http'
import type { LedgerHistory, LedgerSearchData } from './types'

/**
 * 20.1 台账跨批次搜索
 * @param keyword 编号或名称关键字（trim 后 ≥1 字符，否则 4000）
 * @param batchId 仅用于无码结果的范围限定；缺省当天集中盘点
 */
export function searchLedger(params: {
  keyword: string
  batch_id?: number
  page?: number
  page_size?: number
}): Promise<LedgerSearchData> {
  return get<LedgerSearchData>(
    '/api/v1/admin/ledger/search',
    params as Record<string, unknown>,
  )
}

/** 20.2 设备历史轨迹（asset_no 必填非空；空值/无码查询 -> 4000） */
export function getLedgerHistory(assetNo: string): Promise<LedgerHistory> {
  return get<LedgerHistory>('/api/v1/admin/ledger/history', {
    asset_no: assetNo,
  })
}
