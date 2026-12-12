/**
 * 前端 mock 内存数据库（仅在 VITE_USE_MOCK=true 时使用）。
 * 结构严格照抄 api-contract 的 DTO；包含绿/黄/橙、409 硬拦截、cross_room、cross_batch
 * 等各类分支种子数据。刷新页面即重置（纯内存，不做持久化）。
 */
import type {
  AssetTypeItem,
  Batch,
  BatchType,
  Claim,
  DeviceRecord,
  PhotographerRole,
  Room,
  RoomType,
} from '@/api/types'
import type { DupHandleStatus } from '@/api/types'

/* ---------- 时间工具 ---------- */

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}

export function nowStr(): string {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(
    d.getHours(),
  )}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

export function todayStr(): string {
  const d = new Date()
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** 生成一张内联 SVG 缩略图（mock 无后端时也能显示图片） */
export function svgThumb(label: string, bg = '#1989fa'): string {
  const text = String(label).replace(/[<>&"]/g, '')
  const svg =
    `<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'>` +
    `<rect width='100%' height='100%' fill='${bg}'/>` +
    `<text x='50%' y='48%' fill='#fff' font-size='22' text-anchor='middle' font-family='sans-serif'>设备标签</text>` +
    `<text x='50%' y='58%' fill='#fff' font-size='18' text-anchor='middle' font-family='sans-serif'>${text}</text>` +
    `</svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

/* ---------- 自增 ID ---------- */
let recordSeq = 200010
let claimSeq = 200
let dictSeq = 100
let roomSeq = 5000

export function nextRecordId(): number {
  return ++recordSeq
}
export function nextClaimId(): number {
  return ++claimSeq
}
export function nextDictId(): number {
  return ++dictSeq
}
export function nextRoomId(): number {
  return ++roomSeq
}

/* ---------- 房间（预置号段 + 两个库房，仅 mock 用） ---------- */

function buildRooms(): Room[] {
  const rooms: Room[] = []
  let id = 0
  const segments: Array<[number, number]> = [
    [7101, 7122],
    [7201, 7231],
    [7332, 7362],
  ]
  for (const [start, end] of segments) {
    const floor = Math.floor(start / 100)
    for (let no = start; no <= end; no++) {
      id += 1
      const name = String(no)
      rooms.push({
        room_id: id,
        room_name: name,
        room_no: name,
        room_type: 'live_room',
        floor,
        owner_store_manager: null,
        enabled: 1,
        remark: null,
        created_at: '2026-10-18 09:00:00',
        updated_at: '2026-10-18 09:00:00',
      })
    }
  }
  // mock 额外两个库房（真实后端由管理员在 F-17 新增）
  const extra: Array<[string, number, string | null]> = [
    ['演示库房', 72, null],
    ['备用库房', 71, null],
  ]
  for (const [name, floor, owner] of extra) {
    id += 1
    rooms.push({
      room_id: id,
      room_name: name,
      room_no: null,
      room_type: 'storage',
      floor,
      owner_store_manager: owner,
      enabled: 1,
      remark: '直播设备总库',
      created_at: '2026-10-18 09:00:00',
      updated_at: '2026-10-18 09:00:00',
    })
  }
  return rooms
}

export const rooms: Room[] = buildRooms()

/** 按房间号/名称快速找房间 */
export function findRoomByName(name: string): Room | undefined {
  return rooms.find((r) => r.room_name === name)
}
export function getRoom(roomId: number): Room {
  const r = rooms.find((x) => x.room_id === roomId)
  if (!r) throw new Error(`mock room not found: ${roomId}`)
  return r
}

/* ---------- 资产类型（11 预置） ---------- */

export const assetTypes: AssetTypeItem[] = [
  '补光灯',
  '相机',
  '镜头',
  '采集卡',
  '监视器',
  '支架',
  '麦克风',
  '路由器',
  '灯罩',
  '散热器',
  '观摩台',
].map((name, i) => ({
  dict_id: i + 1,
  type_name: name,
  source: 'preset' as const,
  enabled: 1 as const,
  created_by_name: null,
  created_at: '2026-10-18 09:00:00',
  merged_to_dict_id: null,
}))

/* ---------- 批次 ---------- */

const today = todayStr()

export const batches: Batch[] = [
  {
    batch_id: 1,
    batch_type: 'full_zone',
    batch_name: `${today} 集中盘点`,
    batch_date: today,
    status: 'open',
    created_by_name: '刘队长',
    closed_by_name: null,
    created_at: `${today} 09:00:00`,
    closed_at: null,
    is_deleted: 0,
  },
  {
    batch_id: 2,
    batch_type: 'daily',
    batch_name: `${today} 店长自查`,
    batch_date: today,
    status: 'open',
    created_by_name: null,
    closed_by_name: null,
    created_at: `${today} 09:00:00`,
    closed_at: null,
    is_deleted: 0,
  },
]

export function getOrCreateDailyBatch(): Batch {
  let b = batches.find((x) => x.batch_type === 'daily' && x.batch_date === today)
  if (!b) {
    b = {
      batch_id: Math.max(...batches.map((x) => x.batch_id)) + 1,
      batch_type: 'daily',
      batch_name: `${today} 店长自查`,
      batch_date: today,
      status: 'open',
      created_by_name: null,
      closed_by_name: null,
      created_at: nowStr(),
      closed_at: null,
        is_deleted: 0,
    }
    batches.push(b)
  }
  return b
}

/* ---------- 认领 ---------- */

const R7208 = findRoomByName('7208')!
const R7209 = findRoomByName('7209')!
const R7222 = findRoomByName('7222')!
const R7101 = findRoomByName('7101')!
const R7102 = findRoomByName('7102')!

export const claims: Claim[] = [
  {
    claim_id: 101,
    batch_id: 1,
    room_id: R7208.room_id,
    claim_type: 'zone',
    claimer_name: '张三',
    status: 'active',
    claimed_at: `${today} 09:10:00`,
    reassigned_to_name: null,
    reassigned_by_name: null,
    reassigned_at: null,
  },
  {
    claim_id: 102,
    batch_id: 1,
    room_id: R7209.room_id,
    claim_type: 'zone',
    claimer_name: '李四',
    status: 'active',
    claimed_at: `${today} 09:12:00`,
    reassigned_to_name: null,
    reassigned_by_name: null,
    reassigned_at: null,
  },
  {
    claim_id: 103,
    batch_id: 1,
    room_id: R7222.room_id,
    claim_type: 'zone',
    claimer_name: '王五',
    status: 'active',
    claimed_at: `${today} 09:15:00`,
    reassigned_to_name: null,
    reassigned_by_name: null,
    reassigned_at: null,
  },
]

/* ---------- 设备记录 ---------- */

function rec(partial: Partial<DeviceRecord> & {
  record_id: number
  batch_id: number
  room_id: number
  room_name: string
  room_type: RoomType
  photographer_role: PhotographerRole
  photographer_name: string
  asset_no: string | null
  status: DeviceRecord['status']
  code_type: DeviceRecord['code_type']
  confidence: DeviceRecord['confidence']
  claim_type: DeviceRecord['claim_type']
}): DeviceRecord {
  const room = getRoom(partial.room_id)
  const photo = svgThumb(partial.asset_no ?? partial.asset_name ?? '无码')
  const shot = partial.shot_at ?? `${today} 10:20:0${partial.record_id % 10}`
  return {
    batch_type: partial.batch_id === 1 ? 'full_zone' : 'daily',
    room_name_snapshot: null,
    room_no: room.room_no,
    floor: room.floor,
    asset_type: '',
    asset_name: '',
    brand: null,
    sku: null,
    is_damaged: 0,
    need_recheck: 0,
    tag_photo_url: photo,
    tag_thumb_url: photo,
    damage_photo_urls: [],
    damage_thumb_urls: [],
    damage_desc: null,
    duplicate_ref_room: null,
    duplicate_ref_record_id: null,
    dup_handle_status: 'pending',
    dup_handle_remark: null,
    dup_handle_by_name: null,
    dup_handle_at: null,
    ocr_raw_text: null,
    retry_count: 0,
    is_deleted: 0,
    submitted_at: null,
    created_at: shot,
    updated_at: shot,
    shot_at: shot,
    ...partial,
  }
}

export const records: DeviceRecord[] = [
  // 7208：一台正常采集卡（同房间重复拍 2091071463 -> 409）
  rec({
    record_id: 102456,
    batch_id: 1,
    room_id: R7208.room_id,
    room_name: R7208.room_name,
    room_type: 'live_room',
    claim_type: 'zone',
    photographer_role: 'tech',
    photographer_name: '张三',
    asset_no: '2091071463',
    asset_type: '采集卡',
    asset_name: '圆刚 GC553-g2 采集卡',
    brand: '圆刚',
    sku: 'GC553-g2',
    code_type: 'barcode',
    confidence: 'high',
    status: 'normal',
    ocr_raw_text: 'AVerMedia 圆刚 GC553-g2 采集卡\n2091071463',
    shot_at: `${today} 10:00:00`,
  }),
  // 7208：无码散热器
  rec({
    record_id: 102457,
    batch_id: 1,
    room_id: R7208.room_id,
    room_name: R7208.room_name,
    room_type: 'live_room',
    claim_type: 'zone',
    photographer_role: 'tech',
    photographer_name: '张三',
    asset_no: null,
    asset_type: '散热器',
    asset_name: '散热器',
    code_type: 'none',
    confidence: 'manual',
    status: 'no_code',
    shot_at: `${today} 10:05:00`,
  }),
  // 7208：损坏补光灯（normal + is_damaged）
  (() => {
    const dmg = svgThumb('损坏', '#ee0a24')
    return rec({
      record_id: 102458,
      batch_id: 1,
      room_id: R7208.room_id,
      room_name: R7208.room_name,
      room_type: 'live_room',
        claim_type: 'zone',
      photographer_role: 'tech',
      photographer_name: '张三',
      asset_no: '2091071200',
      asset_type: '补光灯',
      asset_name: '金贝 LED 补光灯',
      brand: '金贝',
      code_type: 'barcode',
      confidence: 'high',
      status: 'normal',
      is_damaged: 1,
      tag_photo_url: dmg,
      tag_thumb_url: dmg,
      damage_photo_urls: [dmg],
      damage_thumb_urls: [dmg],
      damage_desc: '灯罩破裂',
      shot_at: `${today} 10:08:00`,
    })
  })(),
  // 7222：金贝补光灯老码 10995631（其他房间再拍 -> cross_room）
  rec({
    record_id: 102460,
    batch_id: 1,
    room_id: R7222.room_id,
    room_name: R7222.room_name,
    room_type: 'live_room',
    claim_type: 'zone',
    photographer_role: 'tech',
    photographer_name: '王五',
    asset_no: '10995631',
    asset_type: '补光灯',
    asset_name: '金贝 LED 补光灯',
    brand: '金贝',
    code_type: 'barcode',
    confidence: 'high',
    status: 'normal',
    shot_at: `${today} 09:40:00`,
  }),
  // 7209：与 7222 重复编号 10995631 的补光灯（duplicate_code，待处理），用于走查 18.3
  rec({
    record_id: 102461,
    batch_id: 1,
    room_id: R7209.room_id,
    room_name: R7209.room_name,
    room_type: 'live_room',
    claim_type: 'zone',
    photographer_role: 'tech',
    photographer_name: '李四',
    asset_no: '10995631',
    asset_type: '补光灯',
    asset_name: '金贝 LED 补光灯',
    brand: '金贝',
    code_type: 'barcode',
    confidence: 'high',
    status: 'duplicate_code',
    duplicate_ref_room: R7222.room_name,
    duplicate_ref_record_id: 102460,
    dup_handle_status: 'pending',
    shot_at: `${today} 09:55:00`,
  }),
  // daily 批次 7101：店长李四记录（跨批次编号 2091070760）
  rec({
    record_id: 200001,
    batch_id: 2,
    room_id: R7101.room_id,
    room_name: R7101.room_name,
    room_type: 'live_room',
    claim_type: 'self',
    photographer_role: 'store_manager',
    photographer_name: '李四',
    asset_no: '2091070760',
    asset_type: '补光灯',
    asset_name: '金贝 LED 补光灯',
    brand: '金贝',
    code_type: 'barcode',
    confidence: 'high',
    status: 'normal',
    shot_at: `${today} 08:30:00`,
  }),
]

// 店长李四长期负责 7101、7102
R7101.owner_store_manager = '李四'
R7102.owner_store_manager = '李四'

export const ROOM_TYPES: RoomType[] = ['live_room', 'storage', 'other']

/**
 * mock 识别分支控制（控制台）：
 *   localStorage.setItem('streamgear_mock_branch','yellow' | 'orange' | 'timeout' | 'warmup')
 * timeout/warmup 用于走查识别失败卡片（5040/5030）与重试，其余情况默认 green。
 */
export type MockBranch = 'green' | 'yellow' | 'orange' | 'timeout' | 'warmup'
export function mockBranch(): MockBranch {
  const v = (typeof localStorage !== 'undefined'
    ? localStorage.getItem('streamgear_mock_branch')
    : '') as MockBranch | null
  if (v === 'yellow' || v === 'orange' || v === 'timeout' || v === 'warmup') return v
  return 'green'
}

/** 模拟飞书失败房间（逗号分隔 room_id），默认全部成功 */
export function mockFeishuFailRoomIds(): number[] {
  const raw =
    typeof localStorage !== 'undefined'
      ? localStorage.getItem('streamgear_mock_feishu_fail')
      : ''
  if (!raw) return []
  return raw
    .split(',')
    .map((s) => Number(s.trim()))
    .filter((n) => !Number.isNaN(n))
}

export const MOCK_ADMIN_PASSWORD = 'admin'
