/** 看板与待补录接口（api-contract 第 10 章，F-11 / F-12 / F-13）【admin】 */
import { get } from './http'
import type {
  DashboardData,
  DeviceRecord,
  Paged,
  PhotographerRole,
  RecordStatus,
  RoomType,
} from './types'

/** 10.1 批次进度看板 */
export function getDashboard(params: {
  batch_id?: number
  room_type?: RoomType
  floor?: number
  claimer_name?: string
  keyword?: string
}): Promise<DashboardData> {
  return get<DashboardData>('/api/v1/admin/dashboard', params as Record<string, unknown>)
}

/** 10.3 后台记录总览（补录/删除入口） */
export function getAdminRecords(params: {
  batch_id?: number
  room_id?: number
  status?: RecordStatus
  is_damaged?: 0 | 1
  photographer_name?: string
  include_deleted?: 0 | 1
  page?: number
  page_size?: number
}): Promise<Paged<DeviceRecord>> {
  return get<Paged<DeviceRecord>>('/api/v1/admin/records', params as Record<string, unknown>)
}

export type { PhotographerRole }
