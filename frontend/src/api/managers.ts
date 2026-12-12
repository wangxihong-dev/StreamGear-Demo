/** 店长长期负责房间接口（api-contract 第 7 章，F-04） */
import { get, put } from './http'
import type { ManagerRoomItem, SaveManagerRoomsResult } from './types'

/** 7.1 查询店长长期负责房间 */
export function getManagerRooms(
  storeManagerName: string,
): Promise<{ items: ManagerRoomItem[] }> {
  return get<{ items: ManagerRoomItem[] }>('/api/v1/manager-rooms', {
    store_manager_name: storeManagerName,
  })
}

/** 7.2 保存店长负责房间（全量覆盖，可能返回 overwritten 覆盖提示） */
export function saveManagerRooms(payload: {
  store_manager_name: string
  room_ids: number[]
}): Promise<SaveManagerRoomsResult> {
  return put<SaveManagerRoomsResult>('/api/v1/manager-rooms', payload)
}
