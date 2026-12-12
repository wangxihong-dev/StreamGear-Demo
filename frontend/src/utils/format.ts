/**
 * 枚举中文文案、颜色、时间与照片 URL 等展示工具
 * 枚举取值严格对齐 api-contract 1.3 / PRD 第 9 章。
 */
import type {
  BatchStatus,
  BatchType,
  ClaimStatus,
  CodeType,
  Confidence,
  PhotographerRole,
  RecordStatus,
  RoomState,
  RoomType,
} from '@/api/types'

export const ROOM_TYPE_LABEL: Record<RoomType, string> = {
  live_room: '直播间',
  storage: '库房',
  other: '其他',
}

export const ROOM_TYPE_OPTIONS: Array<{ value: RoomType; label: string }> = [
  { value: 'live_room', label: '直播间' },
  { value: 'storage', label: '库房' },
  { value: 'other', label: '其他' },
]

export const BATCH_TYPE_LABEL: Record<BatchType, string> = {
  full_zone: '集中盘点',
  daily: '日常自查',
}

export const BATCH_STATUS_LABEL: Record<BatchStatus, string> = {
  open: '进行中',
  closed: '已结束',
}

export const CLAIM_STATUS_LABEL: Record<ClaimStatus, string> = {
  active: '有效',
  reassigned: '已改派',
  released: '已释放',
}

export const ROLE_LABEL: Record<PhotographerRole, string> = {
  tech: '技术人员',
  store_manager: '店长',
}

export const CODE_TYPE_LABEL: Record<CodeType, string> = {
  barcode: '条形码',
  qrcode: '二维码',
  ocr: '文字识别',
  manual: '人工输入',
  none: '无码',
}

export const CONFIDENCE_LABEL: Record<Confidence, string> = {
  high: '自动识别',
  medium: '待确认',
  manual: '人工确认',
}

export const RECORD_STATUS_LABEL: Record<RecordStatus, string> = {
  normal: '正常',
  no_code: '无码',
  duplicate_code: '重复编码',
  uncertain: '待确认',
}

/** 看板房间状态文案 */
export const ROOM_STATE_LABEL: Record<RoomState, string> = {
  unclaimed: '未认领',
  claimed: '清点中',
  submitted: '已提交',
  submitted_recheck: '已提交（含待补录）',
}

/** 楼层展示（库房可能无楼层） */
export function floorLabel(floor: number | null): string {
  if (floor === null || floor === undefined) return '其他楼层'
  return `${floor} 楼`
}

/** 房间展示名（带类型后缀，库房/其他需要类型标签时用） */
export function roomDisplayType(roomType: RoomType): string {
  return ROOM_TYPE_LABEL[roomType]
}

/**
 * 时间格式：后端统一返回 'YYYY-MM-DD HH:mm:ss'。
 * @param input 完整时间
 * @param mode full=原样；time=只取 HH:mm；date=只取 YYYY-MM-DD
 */
export function formatTime(
  input: string | null | undefined,
  mode: 'full' | 'time' | 'date' = 'full',
): string {
  if (!input) return '—'
  const trimmed = input.trim()
  const [date, time] = trimmed.split(' ')
  if (mode === 'date') return date ?? trimmed
  if (mode === 'time') return time ? time.slice(0, 5) : ''
  if (time) return `${date} ${time.slice(0, 8)}`
  return date ?? trimmed
}

/** 记录是否属于"异常/待处理"（清单红色置顶） */
export function isAbnormalRecord(r: {
  status: RecordStatus
  is_damaged: number
}): boolean {
  return r.status === 'uncertain' || r.status === 'no_code' || r.is_damaged === 1
}

/** 照片 URL：后端返回的均为 /uploads 开头的内部相对路径（dev 代理 / prod 同源） */
export function photoUrl(url: string | null | undefined): string {
  if (!url) return ''
  if (/^(https?:)?\/\//.test(url) || url.startsWith('data:') || url.startsWith('blob:')) {
    return url
  }
  return url.startsWith('/') ? url : `/${url}`
}

/** 无码设备名称兜底：名称为空取类型（群消息"XX无码"口径） */
export function recordDisplayName(r: {
  asset_name: string
  asset_type: string
}): string {
  return r.asset_name || r.asset_type || '未命名设备'
}

/** 简单防抖（搜索框用） */
export function debounce<A extends unknown[]>(
  fn: (...args: A) => void,
  wait = 300,
): (...args: A) => void {
  let timer: ReturnType<typeof setTimeout> | null = null
  return (...args: A) => {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => fn(...args), wait)
  }
}

export function localDate(): string {
  const d = new Date()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${mm}-${dd}`
}
