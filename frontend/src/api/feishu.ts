/** 飞书发送接口（api-contract 9.4，始终 200，逐条结果） */
import { post } from './http'
import type { FeishuSendResult, PhotographerRole } from './types'

/** 9.4 以用户确认后的最终文本发送（逐条结果，失败不影响提交与复制） */
export function sendFeishu(payload: {
  photographer_role: PhotographerRole
  items: Array<{ room_id: number; text: string }>
}): Promise<FeishuSendResult> {
  return post<FeishuSendResult>('/api/v1/feishu/send', payload)
}
