/** 房间接口（api-contract 第 5 章，F-03 / F-04 / F-17） */
import { del, get, post, put } from './http'
import type {
  AdminRoomItem,
  EnabledRoomItem,
  Paged,
  Room,
  RoomSavePayload,
  RoomType,
} from './types'

/** 5.1 H5 启用房间列表（技术视图传 batch_id；店长视图传 owner_name） */
export function getEnabledRooms(params: {
  batch_id?: number
  owner_name?: string
}): Promise<{ items: EnabledRoomItem[] }> {
  return get<{ items: EnabledRoomItem[] }>('/api/v1/rooms/enabled', params as Record<string, unknown>)
}

/** 5.2 后台房间列表（筛选+搜索） */
export function adminListRooms(params: {
  room_type?: RoomType
  floor?: number
  enabled?: 0 | 1
  keyword?: string
  page?: number
  page_size?: number
}): Promise<Paged<AdminRoomItem>> {
  return get<Paged<AdminRoomItem>>('/api/v1/admin/rooms', params as Record<string, unknown>)
}

/** 5.3 房间详情 */
export function getAdminRoom(roomId: number): Promise<Room> {
  return get<Room>(`/api/v1/admin/rooms/${roomId}`)
}

/** 5.4 新增房间 */
export function createRoom(payload: RoomSavePayload): Promise<Room> {
  return post<Room>('/api/v1/admin/rooms', payload)
}

/** 5.5 编辑房间（全量更新） */
export function updateRoom(roomId: number, payload: RoomSavePayload): Promise<Room> {
  return put<Room>(`/api/v1/admin/rooms/${roomId}`, payload)
}

/** 5.6 单个启用/停用 */
export function setRoomEnabled(roomId: number, enabled: 0 | 1): Promise<unknown> {
  return post<unknown>(`/api/v1/admin/rooms/${roomId}/enabled`, { enabled })
}

/** 5.6 批量停用跳号房间 */
export function batchDisableRooms(roomIds: number[]): Promise<unknown> {
  return post<unknown>('/api/v1/admin/rooms/batch-disable', { room_ids: roomIds })
}

/** 5.7 强制删除时的范围选项（v0.3.1，管理员在 4093 弹窗内选择） */
export type RoomDeleteScope = 'current_batch' | 'all_history'

/** 5.7 删除房间结果（v0.3.1）：空房硬删 / 仅当前批次 / 全部历史 / 该批次无数据 */
export interface RoomDeleteResult {
  mode: 'hard' | 'current_batch' | 'all_history' | 'noop'
  room_id: number
  batch_id?: number
  deleted_record_count?: number
  released_claim_count?: number
  room_deleted?: boolean
}

/** 5.7 4093 返回的删除影响面（供前端弹"删除范围"对话框） */
export interface RoomDeleteUsage {
  room_id: number
  room_name: string
  /** 跨所有批次的有效设备记录数 */
  record_count: number
  /** active 认领数 */
  claim_count: number
  /** 有效记录覆盖的批次数 */
  batch_count: number
  /** 当天批次影响面；无当天批次时为 null（此时"仅当前批次"不可选） */
  current_batch: {
    batch_id: number
    batch_name: string
    record_count: number
    claim_count: number
  } | null
}

/**
 * 5.7 删除房间（v0.3.1 增强）：
 * - 不传 opts：行为等同一期，空房物理硬删；非空房后端返 4093（data 即 RoomDeleteUsage）；
 * - force=1 时必须带 scope；scope=current_batch 还需带 batch_id。
 */
export function deleteRoom(
  roomId: number,
  opts?: { force?: 0 | 1; scope?: RoomDeleteScope; batch_id?: number },
): Promise<RoomDeleteResult> {
  return del<RoomDeleteResult>(
    `/api/v1/admin/rooms/${roomId}`,
    undefined,
    opts ? { params: opts as Record<string, unknown> } : undefined,
  )
}
