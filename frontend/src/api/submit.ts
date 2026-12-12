/** 提交与群消息预览接口（api-contract 9.1~9.3、9.5，F-10 / F-11） */
import { get, post } from './http'
import type {
  BatchType,
  PendingData,
  PhotographerRole,
  PreviewResult,
  SubmitResult,
} from './types'

/** 9.1 未处理项检查 */
export function getPending(
  roomId: number,
  params: { batch_id?: number; operator_name: string },
): Promise<PendingData> {
  return get<PendingData>(
    `/api/v1/rooms/${roomId}/pending`,
    params as unknown as Record<string, unknown>,
  )
}

/** 9.2 提交预览（纯生成，不改状态，可多房间） */
export function previewSubmit(payload: {
  batch_id?: number
  room_ids: number[]
  photographer_role: PhotographerRole
  photographer_name: string
}): Promise<PreviewResult> {
  return post<PreviewResult>('/api/v1/submit/preview', payload)
}

/** 9.3 房间提交（逐间，写状态）；force=true 时未处理项转待补录 */
export function submitRoom(
  roomId: number,
  payload: {
    batch_id?: number
    photographer_role: PhotographerRole
    photographer_name: string
    force: boolean
  },
): Promise<SubmitResult> {
  return post<SubmitResult>(`/api/v1/rooms/${roomId}/submit`, payload)
}

/** 批次类型引用（供页面判断） */
export type { BatchType }
