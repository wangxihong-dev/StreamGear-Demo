/**
 * StreamGear 接口类型定义
 * 所有字段名、枚举值、错误码严格对齐 docs/api-contract.md（v1.0 冻结口径），禁止自造。
 */

/* ============ 枚举（api-contract 1.3 / PRD 9.x） ============ */

export type BatchType = 'full_zone' | 'daily'
export type BatchStatus = 'open' | 'closed'
export type RoomType = 'live_room' | 'storage' | 'other'
export type ClaimType = 'zone' | 'self'
export type ClaimStatus = 'active' | 'reassigned' | 'released'
export type PhotographerRole = 'tech' | 'store_manager'
export type CodeType = 'barcode' | 'qrcode' | 'ocr' | 'manual' | 'none'
export type Confidence = 'high' | 'medium' | 'manual'
export type RecordStatus = 'normal' | 'no_code' | 'duplicate_code' | 'uncertain'
export type Branch = 'green' | 'yellow' | 'orange'
export type RoomState = 'unclaimed' | 'claimed' | 'submitted' | 'submitted_recheck'
/** 三级查重层级（api-contract 3.5） */
export type DuplicateLevel = 'same_room' | 'cross_room' | 'cross_batch'
/** 重复编码处理状态（api-contract 1.3，F-23，PRD 9.9） */
export type DupHandleStatus = 'pending' | 'relabeled' | 'resolved'
/** 待办类型（api-contract 1.3，F-21；仅查询参数，非库存枚举） */
export type TodoType =
  | 'uncertain'
  | 'duplicate_code'
  | 'no_code'
  | 'damaged'
  | 'recheck'
  | 'unsubmitted'

/* ============ 统一响应体（1.1） ============ */

export interface Envelope<T> {
  code: number
  message: string
  data: T
}

/** 分页结果（1.4） */
export interface Paged<T> {
  page: number
  page_size: number
  total: number
  items: T[]
}

/* ============ 批次（第 4 章 / 8.2） ============ */

export interface Batch {
  batch_id: number
  batch_type: BatchType
  batch_name: string
  batch_date: string
  status: BatchStatus
  created_by_name: string | null
  closed_by_name: string | null
  created_at: string
  closed_at: string | null
  /** 软删除标记；所有列表/看板/H5 默认只返回 is_deleted=0（api-contract 3.7） */
  is_deleted: 0 | 1
}

/** 4.7 删除批次结果（hard=空批次物理删除 / soft=级联软删） */
export interface DeleteBatchResult {
  batch_id: number
  deleted: boolean
  mode: 'hard' | 'soft'
  device_count: number
  claim_count: number
}

/** 4095 批次非空 data 体（api-contract 4.7） */
export interface BatchNotEmptyData {
  batch_id: number
  device_count: number
  claim_count: number
}

/* ============ 房间（3.1 / 8.3） ============ */

export interface Room {
  room_id: number
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  owner_store_manager: string | null
  enabled: 0 | 1
  remark: string | null
  created_at: string
  updated_at: string
}

/** 5.1 H5 启用房间列表项（含认领/店长归属） */
export interface EnabledRoomItem {
  room_id: number
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  claimed_by_name: string | null
  claimed_by_me: boolean
  owner_is_me: boolean
}

/** 5.2 后台房间列表项 */
export interface AdminRoomItem {
  room_id: number
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  owner_store_manager: string | null
  enabled: 0 | 1
  remark: string | null
  has_records: boolean
  updated_at: string
}

/** 5.4/5.5 房间新增/编辑请求体 */
export interface RoomSavePayload {
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  owner_store_manager: string | null
  remark: string | null
}

/* ============ 认领（3.2 / 第 6 章） ============ */

export interface Claim {
  claim_id: number
  batch_id: number
  room_id: number
  claim_type: ClaimType
  claimer_name: string
  status: ClaimStatus
  claimed_at: string
  reassigned_to_name: string | null
  reassigned_by_name: string | null
  reassigned_at: string | null
}

/** 6.1 认领结果 */
export interface ClaimResult {
  claimed: Array<{ room_id: number; room_name: string }>
  conflicts: Array<{ room_id: number; room_name: string; claimer_name: string }>
}

/** 6.2 我的房间项 */
export interface MyRoomItem {
  claim_id: number
  room_id: number
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  status: ClaimStatus
  claimed_at: string
  room_state: RoomState
  total_count: number
  uncertain_count: number
  no_code_count: number
  damaged_count: number
  duplicate_count: number
  recheck_count: number
  submitted_at: string | null
}

/* ============ 店长房间（第 7 章） ============ */

export interface ManagerRoomItem {
  room_id: number
  room_name: string
  room_type: RoomType
  floor: number | null
}

/** 7.2 保存店长房间结果 */
export interface SaveManagerRoomsResult {
  saved_room_ids: number[]
  overwritten: Array<{ room_id: number; room_name: string; from_name: string }>
}

/* ============ 设备记录（3.3 / 8.1） ============ */

export interface DeviceRecord {
  record_id: number
  batch_id: number
  batch_type: BatchType
  room_id: number
  room_name: string
  room_name_snapshot: string | null
  room_no: string | null
  room_type: RoomType
  floor: number | null
  claim_type: ClaimType
  photographer_role: PhotographerRole
  photographer_name: string
  asset_no: string | null
  asset_type: string
  asset_name: string
  brand: string | null
  sku: string | null
  code_type: CodeType
  confidence: Confidence
  status: RecordStatus
  is_damaged: 0 | 1
  need_recheck: 0 | 1
  /** 标签/设备照片原图；18.1 未传照片时为 null（api-contract 18.1） */
  tag_photo_url: string | null
  tag_thumb_url: string | null
  damage_photo_urls: string[]
  damage_thumb_urls: string[]
  damage_desc: string | null
  duplicate_ref_room: string | null
  duplicate_ref_record_id: number | null
  /** 重复编码处理闭环字段（api-contract 3.3，F-23，PRD 9.9） */
  dup_handle_status: DupHandleStatus
  dup_handle_remark: string | null
  dup_handle_by_name: string | null
  dup_handle_at: string | null
  ocr_raw_text: string | null
  retry_count: number
  is_deleted: 0 | 1
  deleted_by_name?: string | null
  deleted_at?: string | null
  shot_at: string
  submitted_at: string | null
  created_at: string
  updated_at: string
}

/** 3.4 识别结果 */
export interface RecognitionPayload {
  asset_no: string
  code_type: CodeType | null
  confidence: Confidence | null
  asset_type: string
  asset_name: string
  brand: string
  sku: string
  ocr_raw_text: string
  branch: Branch
  suspect_positions: number[]
}

/** 3.5 重复附加信息 */
export interface DuplicateInfo {
  level: DuplicateLevel
  ref_record_id: number
  ref_room_id: number
  ref_room_name: string
  ref_batch_id: number
  ref_batch_date: string
  ref_photographer_name: string
  ref_shot_at: string
  ref_thumb_url: string | null
}

/** 4090 硬拦截已拍记录（8.1 ④） */
export interface ExistingRecord {
  record_id: number
  asset_no: string
  tag_thumb_url: string | null
  photographer_name: string
  shot_at: string
  status: RecordStatus
}

/** 8.1 上传识别响应 */
export interface UploadResult {
  branch: Branch
  recognition: RecognitionPayload
  record: DeviceRecord | null
  duplicate: DuplicateInfo | null
  cross_batch_warning: boolean
}

/** 18.1 手动新增 / 18.2 编辑补全响应（8.1 上传响应子集，无 branch/recognition） */
export interface AdminRecordSaveResult {
  record: DeviceRecord
  duplicate: DuplicateInfo | null
  cross_batch_warning: boolean
}

/** 4090 data 体 */
export interface HardBlockData {
  level: 'same_room'
  existing: ExistingRecord
}

/** 8.5 本房间记录列表 */
export interface RoomRecordsData {
  host_photos?: HostPhoto[]
  room_id: number
  batch_id: number | null
  room_name: string
  room_type: RoomType
  total_count: number
  uncertain_count: number
  no_code_count: number
  damaged_count: number
  duplicate_count: number
  recheck_count: number
  submitted_at: string | null
  items: DeviceRecord[]
}

/** 主机独立照片：只做完整性校验，不进入设备记录或资产编码查重。 */
export interface HostPhoto {
  host_photo_id: number
  batch_id: number
  room_id: number
  photographer_name: string
  photo_url: string
  thumb_url: string
  shot_at: string
}

/** 9.1 未处理项检查 */
export interface PendingData {
  uncertain_count: number
  no_code_incomplete_count: number
  total_count: number
  can_commit_without_force: boolean
}

/* ============ 提交与群消息（第 9 章） ============ */

/** 消息统计（每房间） */
export interface MessageStats {
  total: number
  damaged: number
  no_code: number
  duplicate: number
}

/** 单房间消息项 */
export interface MessageItem {
  room_id: number
  room_name: string
  room_type: RoomType
  text: string
  stats: MessageStats
}

/** 9.2 预览响应 */
export interface PreviewResult {
  items: MessageItem[]
}

/** 9.3 提交响应 */
export interface SubmitResult {
  export_path?: string
  room_id: number
  submitted_at: string
  recheck_count: number
  message: MessageItem
}

/** 9.4 单条发送结果 */
export interface FeishuSendItem {
  room_id: number
  success: boolean
  feishu_code: number
  error: string | null
}

export interface FeishuSendResult {
  results: FeishuSendItem[]
}

/* ============ 看板（10.1） ============ */

export interface DashboardRow {
  room_id: number
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  claimer_name: string | null
  claim_status: ClaimStatus | null
  room_state: RoomState
  device_count: number
  uncertain_count: number
  no_code_count: number
  damaged_count: number
  duplicate_count: number
  recheck_count: number
  submitted_at: string | null
}

export interface OwnerSummary {
  claimer_name: string
  claimed_rooms: number
  submitted_rooms: number
}

export interface DashboardTotals {
  rooms: number
  claimed_rooms: number
  submitted_rooms: number
  devices: number
  no_code: number
  damaged: number
  duplicate: number
  recheck: number
}

export interface DashboardData {
  batch_id: number
  batch_type: BatchType
  rows: DashboardRow[]
  owner_summary: OwnerSummary[]
  totals: DashboardTotals
}

/* ============ 字典（第 11 章） ============ */

export interface AssetTypeItem {
  dict_id: number
  type_name: string
  source: 'preset' | 'user'
  enabled: 0 | 1
  created_by_name?: string | null
  created_at?: string
  merged_to_dict_id?: number | null
}

/* ============ 后台口令（第 13 章） ============ */

export interface LoginResult {
  role: 'admin'
  expires_at: string
}

/* ============ 房间详情（第 17 章，F-18） ============ */

/** 17.1 房间信息（主数据子集） */
export interface RoomDetailRoom {
  room_id: number
  room_name: string
  room_no: string | null
  room_type: RoomType
  floor: number | null
  owner_store_manager: string | null
  enabled: 0 | 1
  remark: string | null
}

/** 17.1 批次信息（精简） */
export interface RoomDetailBatch {
  batch_id: number
  batch_type: BatchType
  batch_name: string
  batch_date: string
  status: BatchStatus
}

/** 17.1 当前认领（精简） */
export interface RoomDetailClaim {
  claim_id: number
  claim_type: ClaimType
  claimer_name: string
  status: ClaimStatus
  claimed_at: string
}

/** 17.1 异常汇总（与 8.5/10.1/19.1 同一套查询） */
export interface RoomSummary {
  total_count: number
  uncertain_count: number
  no_code_count: number
  damaged_count: number
  duplicate_count: number
  recheck_count: number
}

/** 17.1 房间详情 */
export interface RoomDetail {
  room: RoomDetailRoom
  batch: RoomDetailBatch | null
  batch_id: number | null
  claim: RoomDetailClaim | null
  room_state: RoomState
  submitted_at: string | null
  summary: RoomSummary
  page: number
  page_size: number
  total: number
  items: DeviceRecord[]
}

/* ============ 待办工作台（第 19 章，F-21） ============ */

/** 19.1 六类待办计数 */
export interface TodoCounts {
  uncertain: number
  duplicate_code: number
  no_code: number
  damaged: number
  recheck: number
  unsubmitted: number
}

/** 待办跳转定位（17.1） */
export interface TodoJump {
  batch_id: number
  room_id: number
  record_id: number | null
}

/** 记录类待办条目（uncertain/duplicate_code/no_code/damaged/recheck） */
export interface RecordTodoItem {
  todo_type: TodoType
  room_id: number
  room_name: string
  record_id: number
  asset_no: string | null
  asset_type: string
  asset_name: string
  status: RecordStatus
  is_damaged: 0 | 1
  photographer_name: string
  shot_at: string
  tag_thumb_url: string | null
  duplicate_ref_room: string | null
  dup_handle_status: DupHandleStatus | null
  jump: TodoJump
}

/** 未提交房间类待办条目（unsubmitted） */
export interface UnsubmittedTodoItem {
  todo_type: 'unsubmitted'
  room_id: number
  room_name: string
  room_state: RoomState
  claimer_name: string | null
  device_count: number
  submitted_at: string | null
  jump: TodoJump
}

export type TodoItem = RecordTodoItem | UnsubmittedTodoItem

/** 19.1 待办聚合响应 */
export interface TodosData {
  batch_id: number
  counts: TodoCounts
  type?: TodoType
  page?: number
  page_size?: number
  total?: number
  items: TodoItem[]
}

/* ============ 全局台账（第 20 章，F-22） ============ */

/** 20.1 台账搜索行 */
export interface LedgerRow {
  asset_no: string | null
  trackable: boolean
  record_id: number
  asset_type: string
  asset_name: string
  brand: string | null
  sku: string | null
  status: RecordStatus
  is_damaged: 0 | 1
  room_id: number
  room_name: string
  batch_id: number
  batch_name: string
  batch_date: string
  photographer_name: string
  shot_at: string
}

/** 20.1 台账搜索分页结果 */
export type LedgerSearchData = Paged<LedgerRow>

/** 20.2 历史轨迹条目 */
export interface LedgerHistoryItem {
  record_id: number
  batch_id: number
  batch_name: string
  batch_date: string
  batch_type: BatchType
  room_id: number
  room_name: string
  status: RecordStatus
  is_damaged: 0 | 1
  photographer_name: string
  photographer_role: PhotographerRole
  shot_at: string
  submitted_at: string | null
}

/** 20.2 设备历史轨迹 */
export interface LedgerHistory {
  asset_no: string
  total: number
  items: LedgerHistoryItem[]
}

/* ============ 催办文案（第 21 章，F-24） ============ */

/** 21.1 单条催办文案 */
export interface ReminderItem {
  room_id: number
  room_name: string
  room_state: RoomState
  claimer_name: string | null
  text: string
}

/** 21.1 已跳过（已提交）房间 */
export interface ReminderSkippedRoom {
  room_id: number
  room_name: string
  reason: string
}

/** 21.1 催办文案结果 */
export interface ReminderResult {
  batch_id: number
  items: ReminderItem[]
  merged_text: string
  skipped_rooms: ReminderSkippedRoom[]
}

/* ============ 错误码（第 2 节） ============ */

export const ErrorCode = {
  SUCCESS: 0,
  PARAM_INVALID: 4000,
  NEED_CONFIRM: 4001,
  UNAUTHORIZED: 4010,
  BAD_PASSWORD: 4011,
  FORBIDDEN: 4030,
  NOT_FOUND: 4040,
  HARD_DUPLICATE: 4090,
  CLAIM_CONFLICT: 4091,
  ROOM_NAME_DUP: 4092,
  ROOM_HAS_RECORDS: 4093,
  STATE_NOT_ALLOWED: 4094,
  BATCH_NOT_EMPTY: 4095,
  BATCH_EXISTS: 4096,
  BATCH_CLOSED: 4230,
  FILE_TOO_LARGE: 4130,
  UNSUPPORTED_MEDIA: 4150,
  ENGINE_WARMUP: 5030,
  RECOGNIZE_TIMEOUT: 5040,
  SERVER_ERROR: 5000,
} as const
