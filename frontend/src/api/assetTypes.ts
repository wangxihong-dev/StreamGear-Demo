/** 资产类型字典接口（api-contract 第 11 章，F-16） */
import { get, post } from './http'
import type { AssetTypeItem } from './types'

/** 11.1 类型搜索列表（H5 只取 enabled；后台管理传 enabled_only=0） */
export function searchAssetTypes(params: {
  keyword?: string
  enabled_only?: 0 | 1
}): Promise<{ items: AssetTypeItem[] }> {
  return get<{ items: AssetTypeItem[] }>('/api/v1/asset-types', params as Record<string, unknown>)
}

/** 11.2 手填新增（同名启用幂等返回既有项） */
export function createAssetType(payload: {
  type_name: string
  created_by_name: string
}): Promise<AssetTypeItem> {
  return post<AssetTypeItem>('/api/v1/asset-types', payload)
}

/** 11.3 停用【admin】 */
export function disableAssetType(dictId: number): Promise<unknown> {
  return post<unknown>(`/api/v1/admin/asset-types/${dictId}/disable`)
}

/** 11.4 合并【admin】 */
export function mergeAssetTypes(payload: {
  source_ids: number[]
  target_id: number
  operator_name: string
}): Promise<unknown> {
  return post<unknown>('/api/v1/admin/asset-types/merge', payload)
}

/** 11.5 资产名称自动补全（同类型历史名称去重） */
export function autocompleteAssetNames(params: {
  asset_type: string
  keyword?: string
  limit?: number
}): Promise<{ items: string[] }> {
  return get<{ items: string[] }>('/api/v1/asset-names', params as Record<string, unknown>)
}
