/** 认领接口（api-contract 第 6 章，F-03 / F-13） */
import { get, post } from './http'
import type { ClaimResult, MyRoomItem } from './types'

/** 6.1 提交认领（含追加认领，同一接口） */
export function submitClaim(payload: {
  batch_id: number
  claimer_name: string
  room_ids: number[]
}): Promise<ClaimResult> {
  return post<ClaimResult>('/api/v1/claims', payload)
}

/** 6.2 查询我的房间 */
export function getMyRooms(
  batchId: number,
  claimerName: string,
): Promise<{ items: MyRoomItem[] }> {
  return get<{ items: MyRoomItem[] }>('/api/v1/claims/mine', {
    batch_id: batchId,
    claimer_name: claimerName,
  })
}

/** 6.3 房间改派【admin】 */
export function reassignRoom(payload: {
  batch_id: number
  room_id: number
  new_claimer_name: string
  operator_name: string
}): Promise<unknown> {
  return post<unknown>('/api/v1/admin/claims/reassign', payload)
}
