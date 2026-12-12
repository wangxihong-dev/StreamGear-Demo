/** 催办文案接口（api-contract 21.1，F-24）【admin】；仅生成不发送 */
import { post } from './http'
import type { ReminderResult } from './types'

/**
 * 21.1 生成未提交催办文案
 * @param roomIds 勾选的未提交房间；与 claimerNames 至少传一个，否则 4000
 * @param claimerNames 勾选的负责人，展开为其名下 active 认领的全部未提交房间
 */
export function createReminders(params: {
  batch_id: number
  room_ids?: number[]
  claimer_names?: string[]
}): Promise<ReminderResult> {
  return post<ReminderResult>('/api/v1/admin/reminders', params)
}
