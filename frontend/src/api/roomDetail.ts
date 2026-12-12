/** 房间详情接口（api-contract 17.1，F-18）【admin】 */
import { get } from './http'
import type { RoomDetail } from './types'

/**
 * 17.1 房间详情（信息卡 + 异常汇总 + 设备明细分页）
 * @param roomId 房间 ID
 * @param batchId 可选批次；缺省取当天集中盘点，当天无 full_zone 时 batch_id=null
 * @param page / pageSize 设备明细分页
 */
export function getRoomDetail(
  roomId: number,
  params?: {
    batch_id?: number
    page?: number
    page_size?: number
  },
): Promise<RoomDetail> {
  return get<RoomDetail>(
    `/api/v1/admin/rooms/${roomId}/detail`,
    params as Record<string, unknown> | undefined,
  )
}
