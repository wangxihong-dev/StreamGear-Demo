/**
 * 后台设备管理接口（api-contract 18.1~18.3，F-19/F-20/F-23）【admin】
 * 18.1 手动新增（multipart / JSON）、18.2 编辑补全（含损坏与照片管理）、18.3 重复编码处理。
 */
import { put, request } from './http'
import type {
  AdminRecordSaveResult,
  DeviceRecord,
  DupHandleStatus,
} from './types'

/* ---------------- 18.1 手动新增设备 ---------------- */

/** 18.1 手动新增设备参数（multipart 与 JSON 共用字段 + multipart 文件字段） */
export interface AdminCreateRecordParams {
  /** 目标批次（系统中不存在任何批次时后端返回 4000） */
  batch_id: number
  /** 有编号填写；留空 = 无码登记 */
  asset_no?: string
  /** 资产类型（必填，字典项名称） */
  asset_type: string
  /** 资产名称（必填） */
  asset_name: string
  brand?: string
  sku?: string
  is_damaged?: 0 | 1
  /** 损坏描述（is_damaged=1 时必填） */
  damage_desc?: string
  operator_name?: string
  /** 标签/设备照片（可选，1 张；有编号为标签照，无码为设备照） */
  file?: File | Blob
  /** 损坏照片（is_damaged=1 时 ≥1 张） */
  damage_files?: Array<File | Blob>
}

/** 18.1 后台手动新增设备（含照片走 multipart，纯文本走 JSON） */
export function adminCreateRecord(
  roomId: number,
  params: AdminCreateRecordParams,
): Promise<AdminRecordSaveResult> {
  const hasFiles = !!(params.file || params.damage_files?.length)
  if (!hasFiles) {
    // 纯文本 JSON 模式（不能传任何照片）
    const { file, damage_files, ...rest } = params
    void file
    void damage_files
    return request<AdminRecordSaveResult>(
      'POST',
      `/api/v1/admin/rooms/${roomId}/records`,
      { data: rest },
    )
  }
  const form = new FormData()
  form.append('batch_id', String(params.batch_id))
  if (params.asset_no) form.append('asset_no', params.asset_no)
  form.append('asset_type', params.asset_type)
  form.append('asset_name', params.asset_name)
  if (params.brand) form.append('brand', params.brand)
  if (params.sku) form.append('sku', params.sku)
  if (params.is_damaged !== undefined)
    form.append('is_damaged', String(params.is_damaged))
  if (params.damage_desc) form.append('damage_desc', params.damage_desc)
  if (params.operator_name) form.append('operator_name', params.operator_name)
  if (params.file) form.append('file', params.file, 'tag.jpg')
  params.damage_files?.forEach((f, i) =>
    form.append('damage_files', f, `damage_${i + 1}.jpg`),
  )
  return request<AdminRecordSaveResult>(
    'POST',
    `/api/v1/admin/rooms/${roomId}/records`,
    {
      data: form,
      timeout: 35000,
      headers: { 'Content-Type': 'multipart/form-data' },
    },
  )
}

/* ---------------- 18.2 编辑补全 ---------------- */

/** 18.2 编辑补全参数（8.6 文本字段超集 + 照片字段仅 multipart） */
export interface AdminUpdateRecordParams {
  /** 操作者（必填） */
  operator_name: string
  asset_no?: string
  asset_type?: string
  asset_name?: string
  brand?: string
  sku?: string
  /** 标记/取消损坏；取消（0）时后端清空描述与损坏照片 */
  is_damaged?: 0 | 1
  damage_desc?: string
  /** 追加损坏照片（与保留集合并） */
  damage_files?: Array<File | Blob>
  /** 全量保留集：现有损坏照片中要保留的 URL；缺省=全部保留；传 []=清空 */
  keep_damage_urls?: string[]
  /** 更换/补传标签/设备照片（1 张） */
  tag_file?: File | Blob
}

/** 18.2 后台编辑补全（涉及照片/保留集走 multipart，纯文本走 JSON） */
export function adminUpdateRecord(
  recordId: number,
  params: AdminUpdateRecordParams,
): Promise<AdminRecordSaveResult> {
  const hasPhotoOps =
    !!params.tag_file ||
    !!params.damage_files?.length ||
    params.keep_damage_urls !== undefined
  if (!hasPhotoOps) {
    const { damage_files, tag_file, keep_damage_urls, ...rest } = params
    void damage_files
    void tag_file
    void keep_damage_urls
    return put<AdminRecordSaveResult>(
      `/api/v1/admin/records/${recordId}`,
      rest,
    )
  }
  const form = new FormData()
  form.append('operator_name', params.operator_name)
  if (params.asset_no !== undefined) form.append('asset_no', params.asset_no)
  if (params.asset_type !== undefined)
    form.append('asset_type', params.asset_type)
  if (params.asset_name !== undefined)
    form.append('asset_name', params.asset_name)
  if (params.brand !== undefined) form.append('brand', params.brand)
  if (params.sku !== undefined) form.append('sku', params.sku)
  if (params.is_damaged !== undefined)
    form.append('is_damaged', String(params.is_damaged))
  if (params.damage_desc !== undefined)
    form.append('damage_desc', params.damage_desc)
  // keep_damage_urls 以 JSON 字符串传递（后端兼容多值/JSON 字符串）
  if (params.keep_damage_urls !== undefined) {
    form.append('keep_damage_urls', JSON.stringify(params.keep_damage_urls))
  }
  if (params.tag_file) form.append('tag_file', params.tag_file, 'tag.jpg')
  params.damage_files?.forEach((f, i) =>
    form.append('damage_files', f, `damage_${i + 1}.jpg`),
  )
  return request<AdminRecordSaveResult>(
    'PUT',
    `/api/v1/admin/records/${recordId}`,
    {
      data: form,
      timeout: 35000,
      headers: { 'Content-Type': 'multipart/form-data' },
    },
  )
}

/* ---------------- 18.3 重复编码处理 ---------------- */

/** 18.3 重复编码处理（仅 status=duplicate_code 记录可处理，否则 4094） */
export function dupHandleRecord(
  recordId: number,
  params: {
    operator_name: string
    dup_handle_status: DupHandleStatus
    dup_handle_remark?: string
  },
): Promise<DeviceRecord> {
  return put<DeviceRecord>(
    `/api/v1/admin/records/${recordId}/dup-handle`,
    params,
  )
}
