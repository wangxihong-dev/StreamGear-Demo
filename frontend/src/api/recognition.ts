/** 识别与记录创建接口（api-contract 8.1~8.4，F-05~F-08） */
import { post, upload } from './http'
import type { PhotographerRole, DeviceRecord, UploadResult } from './types'

/** 8.1 公共字段 */
interface UploadBase {
  file: File | Blob
  room_id: number
  photographer_role: PhotographerRole
  photographer_name: string
  /** 技术人员必填；店长不传 */
  batch_id?: number
}

/** 8.1 上传识别（绿/黄/橙总入口） */
export function uploadRecognition(params: UploadBase): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', params.file, 'tag.jpg')
  form.append('room_id', String(params.room_id))
  form.append('photographer_role', params.photographer_role)
  form.append('photographer_name', params.photographer_name)
  if (params.batch_id !== undefined && params.batch_id !== null) {
    form.append('batch_id', String(params.batch_id))
  }
  return upload<UploadResult>('/api/v1/recognition/upload', form, { timeout: 155000 })
}

/** 8.2 橙分支手动输入编号建记录 */
export function createManualRecord(
  params: UploadBase & {
    asset_no: string
    retry_count: number
    asset_type?: string
    asset_name?: string
    brand?: string
    sku?: string
  },
): Promise<UploadResult> {
  const form = new FormData()
  form.append('file', params.file, 'tag.jpg')
  form.append('room_id', String(params.room_id))
  form.append('photographer_role', params.photographer_role)
  form.append('photographer_name', params.photographer_name)
  if (params.batch_id !== undefined && params.batch_id !== null) {
    form.append('batch_id', String(params.batch_id))
  }
  form.append('asset_no', params.asset_no)
  form.append('retry_count', String(params.retry_count))
  if (params.asset_type) form.append('asset_type', params.asset_type)
  if (params.asset_name) form.append('asset_name', params.asset_name)
  if (params.brand) form.append('brand', params.brand)
  if (params.sku) form.append('sku', params.sku)
  return upload<UploadResult>('/api/v1/records/manual', form)
}

/** 8.3 无码登记（灰分支） */
export function createNoCodeRecord(
  params: UploadBase & {
    asset_type: string
    asset_name: string
    brand?: string
    sku?: string
    is_damaged?: boolean
    damage_desc?: string
    request_id: string
    damage_files?: Array<File | Blob>
  },
): Promise<DeviceRecord> {
  const form = new FormData()
  form.append('file', params.file, 'device.jpg')
  form.append('room_id', String(params.room_id))
  form.append('photographer_role', params.photographer_role)
  form.append('photographer_name', params.photographer_name)
  if (params.batch_id !== undefined && params.batch_id !== null) {
    form.append('batch_id', String(params.batch_id))
  }
  form.append('request_id', params.request_id)
  form.append('asset_type', params.asset_type)
  form.append('asset_name', params.asset_name)
  if (params.brand) form.append('brand', params.brand)
  if (params.sku) form.append('sku', params.sku)
  if (params.is_damaged) {
    form.append('is_damaged', '1')
    if (params.damage_desc) form.append('damage_desc', params.damage_desc)
    ;(params.damage_files ?? []).forEach((f, i) =>
      form.append('damage_files', f, `damage_${i + 1}.jpg`),
    )
  }
  return upload<DeviceRecord>('/api/v1/records/no-code', form)
}

/** 8.4 黄分支确认/修改 */
export function confirmYellowRecord(
  recordId: number,
  payload: { asset_no: string; photographer_name: string },
): Promise<DeviceRecord> {
  return post<DeviceRecord>(`/api/v1/records/${recordId}/confirm`, payload)
}
