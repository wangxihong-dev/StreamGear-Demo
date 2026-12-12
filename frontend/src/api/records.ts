/** 设备记录接口（api-contract 8.5~8.8，F-09） */
import { del, get, post, put, request } from './http'
import type { DeviceRecord, RoomRecordsData } from './types'

/** 8.5 本房间记录列表（离场自查）；店长不传 batch_id */
export function getRoomRecords(
  roomId: number,
  batchId?: number,
): Promise<RoomRecordsData> {
  return get<RoomRecordsData>(
    `/api/v1/rooms/${roomId}/records`,
    batchId !== undefined && batchId !== null ? { batch_id: batchId } : {},
  )
}

/** 8.6 编辑记录（只传需要改的字段） */
export function updateRecord(
  recordId: number,
  payload: {
    operator_name: string
    asset_no?: string
    asset_type?: string
    asset_name?: string
    brand?: string
    sku?: string
  },
): Promise<DeviceRecord> {
  return put<DeviceRecord>(`/api/v1/records/${recordId}`, payload)
}

/** 8.7 标记损坏（multipart：damage_desc + files≥1 + operator_name） */
export function markDamage(
  recordId: number,
  params: {
    damage_desc: string
    files: Array<File | Blob>
    operator_name: string
  },
): Promise<DeviceRecord> {
  const form = new FormData()
  form.append('damage_desc', params.damage_desc)
  form.append('operator_name', params.operator_name)
  params.files.forEach((f, i) => form.append('files', f, `damage_${i + 1}.jpg`))
  return request<DeviceRecord>('POST', `/api/v1/records/${recordId}/damage`, {
    data: form,
    timeout: 35000,
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/** 8.7 取消损坏 */
export function cancelDamage(
  recordId: number,
  operatorName: string,
): Promise<DeviceRecord> {
  return post<DeviceRecord>(`/api/v1/records/${recordId}/damage/cancel`, {
    operator_name: operatorName,
  })
}

/** 8.8 软删除误拍（H5 当天本人 / PC 队长） */
export function softDeleteRecord(
  recordId: number,
  operatorName: string,
): Promise<unknown> {
  return del<unknown>(`/api/v1/records/${recordId}`, {
    operator_name: operatorName,
  })
}
