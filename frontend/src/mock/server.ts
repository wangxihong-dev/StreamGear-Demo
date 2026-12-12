/**
 * 手写 mock 路由与处理器（Promise + setTimeout，不引入 mock 库）。
 * 输出严格对齐 api-contract 的 envelope 与各 DTO；mockRequest 返回已解包的 data，
 * 或抛出 ApiError（与真实请求错误码完全一致）。
 */
import { ApiError } from '@/api/http'
import type { RequestOptions } from '@/api/http'
import type {
  AssetTypeItem,
  Batch,
  Claim,
  DeviceRecord,
  DuplicateInfo,
  EnabledRoomItem,
  HostPhoto,
  LedgerRow,
  MyRoomItem,
  Paged,
  PhotographerRole,
  RecordStatus,
  ReminderItem,
  ReminderSkippedRoom,
  Room,
  RoomState,
  RoomType,
  UploadResult,
} from '@/api/types'
import {
  assetTypes,
  batches,
  claims,
  getOrCreateDailyBatch,
  getRoom,
  mockBranch,
  mockFeishuFailRoomIds,
  MOCK_ADMIN_PASSWORD,
  nextClaimId,
  nextDictId,
  nextRecordId,
  nextRoomId,
  nowStr,
  records,
  rooms,
  svgThumb,
  todayStr,
} from './db'

/* ================= 通用工具 ================= */

const LATENCY = 280

function delay<T>(value: () => T, ms = LATENCY): Promise<T> {
  // 处理函数内部以 throw ApiError(fail) 表达错误，必须捕获并 reject，
  // 否则异常在 setTimeout 回调里抛出会导致 Promise 永远 pending（前端卡死）。
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      try {
        resolve(value())
      } catch (e) {
        reject(e)
      }
    }, ms)
  })
}

function fail(code: number, message: string, data?: unknown): never {
  throw new ApiError(code, message, data)
}

function activeBatchById(batchId: number) {
  return batches.find((b) => b.batch_id === batchId)
}

function assertBatchOpen(batchId: number) {
  const b = activeBatchById(batchId)
  if (b && b.status === 'closed') {
    fail(4230, '当天批次已结束，为只读状态')
  }
}

function paginate<T>(list: T[], page = 1, pageSize = 20): Paged<T> {
  const p = Math.max(1, Number(page) || 1)
  const ps = Math.min(100, Number(pageSize) || 20)
  const start = (p - 1) * ps
  return {
    page: p,
    page_size: ps,
    total: list.length,
    items: list.slice(start, start + ps),
  }
}

/** 有效记录（未软删除） */
function validRecords(roomId: number, batchId: number): DeviceRecord[] {
  return records.filter(
    (r) =>
      r.room_id === roomId &&
      r.batch_id === batchId &&
      r.is_deleted === 0,
  )
}

/** 当前有效认领 */
function activeClaim(batchId: number, roomId: number): Claim | undefined {
  return claims.find(
    (c) => c.batch_id === batchId && c.room_id === roomId && c.status === 'active',
  )
}

function toAdminRoomItem(r: Room) {
  const hasRecords =
    records.some((x) => x.room_id === r.room_id) ||
    claims.some((x) => x.room_id === r.room_id)
  return {
    room_id: r.room_id,
    room_name: r.room_name,
    room_no: r.room_no,
    room_type: r.room_type,
    floor: r.floor,
    owner_store_manager: r.owner_store_manager,
    enabled: r.enabled,
    remark: r.remark,
    has_records: hasRecords,
    updated_at: r.updated_at,
  }
}

/** 编号归一化（trim 半角/全角空格，不转大小写） */
function norm(no: string): string {
  return no.trim().replace(/^　+|　+$/g, '').trim()
}

/** 三级查重：返回 {type, duplicate} 或抛 409（同房间） */
function dedup(
  assetNo: string,
  batchId: number,
  roomId: number,
  excludeRecordId?: number,
): { status: RecordStatus; duplicate: DuplicateInfo | null; crossBatch: boolean } {
  const no = norm(assetNo)
  const other = records.filter(
    (r) =>
      r.is_deleted === 0 &&
      r.asset_no === no &&
      r.record_id !== excludeRecordId,
  )
  // 1. 同批次同房间
  const sameRoom = other.find((r) => r.batch_id === batchId && r.room_id === roomId)
  if (sameRoom) {
    fail(4090, '该设备在本房间已拍过', {
      level: 'same_room',
      existing: {
        record_id: sameRoom.record_id,
        asset_no: sameRoom.asset_no,
        tag_thumb_url: sameRoom.tag_thumb_url,
        photographer_name: sameRoom.photographer_name,
        shot_at: sameRoom.shot_at,
        status: sameRoom.status,
      },
    })
  }
  // 2. 同批次跨房间
  const crossRoom = other
    .filter((r) => r.batch_id === batchId && r.room_id !== roomId)
    .sort((a, b) => a.record_id - b.record_id)[0]
  if (crossRoom) {
    const room = getRoom(crossRoom.room_id)
    return {
      status: 'duplicate_code',
      crossBatch: false,
      duplicate: {
        level: 'cross_room',
        ref_record_id: crossRoom.record_id,
        ref_room_id: crossRoom.room_id,
        ref_room_name: room.room_name,
        ref_batch_id: crossRoom.batch_id,
        ref_batch_date:
          batches.find((b) => b.batch_id === crossRoom.batch_id)?.batch_date ??
          todayStr(),
        ref_photographer_name: crossRoom.photographer_name,
        ref_shot_at: crossRoom.shot_at,
        ref_thumb_url: crossRoom.tag_thumb_url,
      },
    }
  }
  // 3. 跨批次
  const crossBatch = other.find((r) => r.batch_id !== batchId)
  if (crossBatch) {
    const room = getRoom(crossBatch.room_id)
    return {
      status: 'normal',
      crossBatch: true,
      duplicate: {
        level: 'cross_batch',
        ref_record_id: crossBatch.record_id,
        ref_room_id: crossBatch.room_id,
        ref_room_name: room.room_name,
        ref_batch_id: crossBatch.batch_id,
        ref_batch_date:
          batches.find((b) => b.batch_id === crossBatch.batch_id)?.batch_date ??
          todayStr(),
        ref_photographer_name: crossBatch.photographer_name,
        ref_shot_at: crossBatch.shot_at,
        ref_thumb_url: crossBatch.tag_thumb_url,
      },
    }
  }
  return { status: 'normal', duplicate: null, crossBatch: false }
}

/** 解析 multipart FormData */
function parseForm(data: unknown) {
  const fields: Record<string, string> = {}
  const files: Record<string, Array<File | Blob>> = {}
  if (data instanceof FormData) {
    data.forEach((value, key) => {
      // FormDataEntryValue 为 File | string；append 进去的 Blob 会被转成 File
      if (typeof value !== 'string') {
        ;(files[key] ||= []).push(value)
      } else {
        fields[key] = value
      }
    })
  }
  return { fields, files }
}

function photoFor(assetNo: string | null, label: string, damaged = false): string {
  return svgThumb(assetNo ?? label, damaged ? '#ee0a24' : '#1989fa')
}

/** 创建一条识别/手动记录 */
function buildRecord(opts: {
  batchId: number
  roomId: number
  role: PhotographerRole
  name: string
  assetNo: string | null
  assetType?: string
  assetName?: string
  brand?: string
  sku?: string
  codeType: DeviceRecord['code_type']
  confidence: DeviceRecord['confidence']
  status: DeviceRecord['status']
  retryCount?: number
  ocrRaw?: string
  isDamaged?: boolean
  damageDesc?: string
  damagePhotos?: string[]
}): DeviceRecord {
  const room = getRoom(opts.roomId)
  const batch = activeBatchById(opts.batchId)
  const id = nextRecordId()
  const photo = photoFor(opts.assetNo, opts.assetName || opts.assetType || '无码', opts.isDamaged)
  const shot = nowStr()
  const claimType = opts.role === 'tech' ? 'zone' : 'self'
  const rec: DeviceRecord = {
    record_id: id,
    batch_id: opts.batchId,
    batch_type: batch?.batch_type ?? 'full_zone',
    room_id: opts.roomId,
    room_name: room.room_name,
    room_name_snapshot: null,
    room_no: room.room_no,
    room_type: room.room_type,
    floor: room.floor,
    claim_type: claimType,
    photographer_role: opts.role,
    photographer_name: opts.name,
    asset_no: opts.assetNo === null ? null : norm(opts.assetNo),
    asset_type: opts.assetType ?? '',
    asset_name: opts.assetName ?? '',
    brand: opts.brand ?? null,
    sku: opts.sku ?? null,
    code_type: opts.codeType,
    confidence: opts.confidence,
    status: opts.status,
    is_damaged: opts.isDamaged ? 1 : 0,
    need_recheck: 0,
    tag_photo_url: photo,
    tag_thumb_url: photo,
    damage_photo_urls: opts.isDamaged ? opts.damagePhotos ?? [photo] : [],
    damage_thumb_urls: opts.isDamaged ? opts.damagePhotos ?? [photo] : [],
    damage_desc: opts.isDamaged ? opts.damageDesc ?? null : null,
    duplicate_ref_room: null,
    duplicate_ref_record_id: null,
    dup_handle_status: 'pending',
    dup_handle_remark: null,
    dup_handle_by_name: null,
    dup_handle_at: null,
    ocr_raw_text: opts.ocrRaw ?? null,
    retry_count: opts.retryCount ?? 0,
    is_deleted: 0,
    shot_at: shot,
    submitted_at: null,
    created_at: shot,
    updated_at: shot,
  }
  // 注意：此处不直接 push，调用方需在查重（applyDedup/dedup）确认未命中
  // 同房间 4090 硬拦截后再入数组，避免硬拦截失败仍残留记录。
  return rec
}

/** 对已建记录应用查重结果（绿/手动） */
function applyDedup(rec: DeviceRecord): UploadResult {
  if (!rec.asset_no) {
    return {
      branch: 'green',
      recognition: recognitionFrom(rec, 'green'),
      record: rec,
      duplicate: null,
      cross_batch_warning: false,
    }
  }
  const d = dedup(rec.asset_no, rec.batch_id, rec.room_id, rec.record_id)
  rec.status = d.status
  if (d.duplicate) {
    rec.duplicate_ref_room = d.duplicate.ref_room_name
    rec.duplicate_ref_record_id = d.duplicate.ref_record_id
  }
  return {
    branch: 'green',
    recognition: recognitionFrom(rec, 'green'),
    record: rec,
    duplicate: d.duplicate,
    cross_batch_warning: d.crossBatch,
  }
}

function recognitionFrom(rec: DeviceRecord, branch: UploadResult['branch']) {
  return {
    asset_no: rec.asset_no ?? '',
    code_type: rec.code_type === 'none' ? null : rec.code_type,
    confidence: rec.confidence,
    asset_type: rec.asset_type ?? '',
    asset_name: rec.asset_name ?? '',
    brand: rec.brand ?? '',
    sku: rec.sku ?? '',
    ocr_raw_text: rec.ocr_raw_text ?? '',
    branch,
    suspect_positions: [] as number[],
  }
}

/* ================= 群消息纯函数（对齐 architecture 8.1） ================= */

const CN_NUM = ['一', '两', '三', '四', '五', '六', '七', '八', '九', '十']
function cnNum(n: number): string {
  if (n === 1) return '一'
  if (n === 2) return '两'
  if (n >= 3 && n <= 10) return CN_NUM[n - 1]
  return String(n)
}

function buildMessage(room: { room_name: string; room_type: RoomType }, role: PhotographerRole, list: DeviceRecord[]) {
  const valid = list.filter((r) => r.is_deleted === 0)
  const total = valid.length
  const damaged = valid.filter((r) => r.is_damaged === 1).length
  const noCode = valid.filter((r) => r.status === 'no_code').length
  const duplicate = valid.filter((r) => r.status === 'duplicate_code').length
  const stats = { total, damaged, no_code: noCode, duplicate }
  const kind = room.room_type === 'live_room' ? '直播间' : ''
  if (role === 'store_manager') {
    const text = kind
      ? `${room.room_name} 直播间设备自查：共 ${total} 台 / 损坏 ${damaged} / 无码 ${noCode}`
      : `${room.room_name} 设备自查：共 ${total} 台 / 损坏 ${damaged} / 无码 ${noCode}`
    return { text, stats }
  }
  // 技术：无码 → 损坏 → 重复
  const parts: string[] = []
  valid
    .filter((r) => r.status === 'no_code')
    .forEach((r) => parts.push(`${r.asset_name || r.asset_type || '未命名设备'}无码`))
  // 损坏按类型聚合
  const dmg = valid.filter((r) => r.is_damaged === 1)
  const byType = new Map<string, number>()
  dmg.forEach((r) => byType.set(r.asset_type || '设备', (byType.get(r.asset_type || '设备') ?? 0) + 1))
  byType.forEach((cnt, type) => {
    parts.push(cnt === 1 ? `一损坏${type}` : `${cnNum(cnt)}个${type}损坏`)
  })
  valid
    .filter((r) => r.status === 'duplicate_code')
    .forEach((r) => parts.push(`编号${r.asset_no}与${r.duplicate_ref_room}重复`))
  const detail = parts.length > 0 ? parts.join(' / ') : '无异常'
  const text = kind
    ? `${room.room_name} 直播间设备 / ${detail}`
    : `${room.room_name} 设备 / ${detail}`
  return { text, stats }
}

/* ================= 路由 ================= */

interface Ctx {
  params: Record<string, string>
  query: Record<string, unknown>
  body: unknown
  fields: Record<string, string>
  files: Record<string, Array<File | Blob>>
}

type Handler = (ctx: Ctx) => unknown

const routes: Array<[string, RegExp, string[], Handler]> = []

function route(method: string, pattern: string, handler: Handler) {
  const keys: string[] = []
  const re = new RegExp(
    '^' +
      pattern.replace(/:[^/]+/g, (m) => {
        keys.push(m.slice(1))
        return '([^/]+)'
      }) +
      '$',
  )
  routes.push([method, re, keys, handler])
}

/* ---------- 批次 ---------- */

route('GET', '/api/v1/batches/current', (c) => {
  const type = c.query.batch_type === 'daily' ? 'daily' : 'full_zone'
  const b = batches.find((x) => x.batch_type === type && x.batch_date === todayStr())
  return b ?? null
})

route('POST', '/api/v1/batches/full-zone/today', (c) => {
  const name = (c.body as { created_by_name?: string })?.created_by_name || ''
  const exist = batches.find((x) => x.batch_type === 'full_zone' && x.batch_date === todayStr())
  if (exist) return exist
  const b: Batch = {
    batch_id: Math.max(...batches.map((x) => x.batch_id)) + 1,
    batch_type: 'full_zone',
    batch_name: `${todayStr()} 集中盘点`,
    batch_date: todayStr(),
    status: 'open',
    created_by_name: name,
    closed_by_name: null,
    created_at: nowStr(),
    closed_at: null,
    is_deleted: 0,
  }
  batches.push(b)
  return b
})

route('POST', '/api/v1/admin/batches/:id/close', (c) => {
  const id = Number(c.params.id)
  const b = batches.find((x) => x.batch_id === id)
  if (!b) fail(4040, '批次不存在')
  if (b.status !== 'closed') {
    b.status = 'closed'
    b.closed_by_name = (c.body as { closed_by_name?: string })?.closed_by_name ?? ''
    b.closed_at = nowStr()
  }
  return b
})

route('GET', '/api/v1/batches', (c) => {
  const type = c.query.batch_type as string | undefined
  // 仅返回有效批次（后端已过滤软删批次），日期倒序
  let list = batches
    .filter((b) => b.is_deleted === 0)
    .sort((a, b) => (a.batch_date < b.batch_date ? 1 : -1))
  if (type) list = list.filter((b) => b.batch_type === type)
  return paginate(list, Number(c.query.page), Number(c.query.page_size))
})

/* ---------- 房间 ---------- */

route('GET', '/api/v1/rooms/enabled', (c) => {
  const ownerName = c.query.owner_name as string | undefined
  const batchId = c.query.batch_id ? Number(c.query.batch_id) : undefined
  const items: EnabledRoomItem[] = rooms
    .filter((r) => r.enabled === 1)
    .map((r) => {
      const claim =
        batchId !== undefined ? activeClaim(batchId, r.room_id) : undefined
      return {
        room_id: r.room_id,
        room_name: r.room_name,
        room_no: r.room_no,
        room_type: r.room_type,
        floor: r.floor,
        claimed_by_name: claim?.claimer_name ?? null,
        claimed_by_me: false,
        owner_is_me: ownerName ? r.owner_store_manager === ownerName : false,
      }
    })
  return { items }
})

route('GET', '/api/v1/admin/rooms', (c) => {
  let list = rooms.slice()
  const q = c.query
  if (q.room_type) list = list.filter((r) => r.room_type === q.room_type)
  if (q.floor !== undefined && q.floor !== '') list = list.filter((r) => r.floor === Number(q.floor))
  if (q.enabled !== undefined && q.enabled !== '') list = list.filter((r) => r.enabled === Number(q.enabled))
  if (q.keyword) list = list.filter((r) => r.room_name.includes(String(q.keyword)))
  list.sort((a, b) => a.room_id - b.room_id)
  return paginate(list.map(toAdminRoomItem), Number(q.page), Number(q.page_size))
})

route('GET', '/api/v1/admin/rooms/:id', (c) => {
  const r = rooms.find((x) => x.room_id === Number(c.params.id))
  if (!r) fail(4040, '房间不存在')
  return r
})

function assertRoomNameUnique(name: string, excludeId?: number) {
  const dup = rooms.find((r) => r.room_name === name && r.room_id !== excludeId)
  if (dup) fail(4092, '房间名称已存在，请加区分')
}

route('POST', '/api/v1/admin/rooms', (c) => {
  const b = c.body as Record<string, unknown>
  if (!b.room_name || !String(b.room_name).trim()) fail(4000, '房间名称不能为空')
  if (!b.room_type) fail(4000, '请选择房间类型')
  assertRoomNameUnique(String(b.room_name).trim())
  const id = nextRoomId()
  const r: Room = {
    room_id: id,
    room_name: String(b.room_name).trim(),
    room_no: b.room_no ? String(b.room_no) : null,
    room_type: b.room_type as RoomType,
    floor: b.floor === null || b.floor === undefined || b.floor === '' ? null : Number(b.floor),
    owner_store_manager: b.owner_store_manager ? String(b.owner_store_manager) : null,
    enabled: 1,
    remark: b.remark ? String(b.remark) : null,
    created_at: nowStr(),
    updated_at: nowStr(),
  }
  rooms.push(r)
  return r
})

route('PUT', '/api/v1/admin/rooms/:id', (c) => {
  const r = rooms.find((x) => x.room_id === Number(c.params.id))
  if (!r) fail(4040, '房间不存在')
  const b = c.body as Record<string, unknown>
  if (!b.room_name || !String(b.room_name).trim()) fail(4000, '房间名称不能为空')
  assertRoomNameUnique(String(b.room_name).trim(), r.room_id)
  r.room_name = String(b.room_name).trim()
  r.room_no = b.room_no ? String(b.room_no) : null
  r.room_type = b.room_type as RoomType
  r.floor = b.floor === null || b.floor === undefined || b.floor === '' ? null : Number(b.floor)
  r.owner_store_manager = b.owner_store_manager ? String(b.owner_store_manager) : null
  r.remark = b.remark ? String(b.remark) : null
  r.updated_at = nowStr()
  return r
})

route('POST', '/api/v1/admin/rooms/:id/enabled', (c) => {
  const r = rooms.find((x) => x.room_id === Number(c.params.id))
  if (!r) fail(4040, '房间不存在')
  r.enabled = Number((c.body as { enabled?: number }).enabled) === 0 ? 0 : 1
  r.updated_at = nowStr()
  return { ok: true }
})

route('POST', '/api/v1/admin/rooms/batch-disable', (c) => {
  const ids = (c.body as { room_ids?: number[] }).room_ids ?? []
  ids.forEach((id) => {
    const r = rooms.find((x) => x.room_id === id)
    if (r) {
      r.enabled = 0
      r.updated_at = nowStr()
    }
  })
  return { ok: true }
})

route('DELETE', '/api/v1/admin/rooms/:id', (c) => {
  const id = Number(c.params.id)
  const idx = rooms.findIndex((x) => x.room_id === id)
  if (idx < 0) fail(4040, '房间不存在')
  const has = records.some((x) => x.room_id === id) || claims.some((x) => x.room_id === id)
  if (has) fail(4093, '该房间已有清点记录，仅可停用')
  rooms.splice(idx, 1)
  return { ok: true }
})

/* ---------- 认领 ---------- */

route('POST', '/api/v1/claims', (c) => {
  const b = c.body as {
    batch_id: number
    claimer_name: string
    room_ids: number[]
  }
  assertBatchOpen(b.batch_id)
  const claimed: Array<{ room_id: number; room_name: string }> = []
  const conflicts: Array<{ room_id: number; room_name: string; claimer_name: string }> = []
  for (const roomId of b.room_ids) {
    const exist = activeClaim(b.batch_id, roomId)
    if (exist) {
      if (exist.claimer_name === b.claimer_name) continue // 本人幂等
      conflicts.push({ room_id: roomId, room_name: getRoom(roomId).room_name, claimer_name: exist.claimer_name })
      continue
    }
    const claim: Claim = {
      claim_id: nextClaimId(),
      batch_id: b.batch_id,
      room_id: roomId,
      claim_type: 'zone',
      claimer_name: b.claimer_name,
      status: 'active',
      claimed_at: nowStr(),
      reassigned_to_name: null,
      reassigned_by_name: null,
      reassigned_at: null,
    }
    claims.push(claim)
    claimed.push({ room_id: roomId, room_name: getRoom(roomId).room_name })
  }
  if (claimed.length === 0 && conflicts.length > 0) {
    fail(4091, `房间已被 ${conflicts[0].claimer_name} 认领`, { claimed, conflicts })
  }
  return { claimed, conflicts }
})

function myRoomItem(claim: Claim): MyRoomItem {
  const room = getRoom(claim.room_id)
  const list = validRecords(claim.room_id, claim.batch_id)
  const submittedCount = list.filter((r) => r.submitted_at).length
  const allSubmitted = list.length > 0 && submittedCount === list.length
  const recheck = list.filter((r) => r.need_recheck === 1).length
  let roomState: MyRoomItem['room_state'] = 'claimed'
  if (allSubmitted) roomState = recheck > 0 ? 'submitted_recheck' : 'submitted'
  return {
    claim_id: claim.claim_id,
    room_id: room.room_id,
    room_name: room.room_name,
    room_no: room.room_no,
    room_type: room.room_type,
    floor: room.floor,
    status: claim.status,
    claimed_at: claim.claimed_at,
    room_state: roomState,
    total_count: list.length,
    uncertain_count: list.filter((r) => r.status === 'uncertain').length,
    no_code_count: list.filter((r) => r.status === 'no_code').length,
    damaged_count: list.filter((r) => r.is_damaged === 1).length,
    duplicate_count: list.filter((r) => r.status === 'duplicate_code').length,
    recheck_count: recheck,
    submitted_at: allSubmitted ? list[0]?.submitted_at ?? null : null,
  }
}

route('GET', '/api/v1/claims/mine', (c) => {
  const batchId = Number(c.query.batch_id)
  const name = String(c.query.claimer_name)
  const items = claims
    .filter((x) => x.batch_id === batchId && x.claimer_name === name && x.status === 'active')
    .map(myRoomItem)
  return { items }
})

route('POST', '/api/v1/admin/claims/reassign', (c) => {
  const b = c.body as {
    batch_id: number
    room_id: number
    new_claimer_name: string
    operator_name: string
  }
  const old = activeClaim(b.batch_id, b.room_id)
  if (!old) fail(4040, '该房间暂无有效认领')
  old.status = 'reassigned'
  old.reassigned_to_name = b.new_claimer_name
  old.reassigned_by_name = b.operator_name
  old.reassigned_at = nowStr()
  const fresh: Claim = {
    claim_id: nextClaimId(),
    batch_id: b.batch_id,
    room_id: b.room_id,
    claim_type: 'zone',
    claimer_name: b.new_claimer_name,
    status: 'active',
    claimed_at: nowStr(),
    reassigned_to_name: null,
    reassigned_by_name: null,
    reassigned_at: null,
  }
  claims.push(fresh)
  return fresh
})

/* ---------- 店长房间 ---------- */

route('GET', '/api/v1/manager-rooms', (c) => {
  const name = String(c.query.store_manager_name)
  const items = rooms
    .filter((r) => r.enabled === 1 && r.owner_store_manager === name)
    .map((r) => ({ room_id: r.room_id, room_name: r.room_name, room_type: r.room_type, floor: r.floor }))
  return { items }
})

route('PUT', '/api/v1/manager-rooms', (c) => {
  const b = c.body as { store_manager_name: string; room_ids: number[] }
  const saved: number[] = []
  const overwritten: Array<{ room_id: number; room_name: string; from_name: string }> = []
  // 释放不再选中的本人房间
  rooms.forEach((r) => {
    if (r.owner_store_manager === b.store_manager_name && !b.room_ids.includes(r.room_id)) {
      r.owner_store_manager = null
    }
  })
  for (const roomId of b.room_ids) {
    const r = rooms.find((x) => x.room_id === roomId)
    if (!r) continue
    if (r.owner_store_manager && r.owner_store_manager !== b.store_manager_name) {
      overwritten.push({ room_id: r.room_id, room_name: r.room_name, from_name: r.owner_store_manager })
    }
    r.owner_store_manager = b.store_manager_name
    if (!saved.includes(roomId)) saved.push(roomId)
  }
  return { saved_room_ids: saved, overwritten }
})

/* ---------- 识别 / 记录 ---------- */

function resolveBatchId(
  role: PhotographerRole,
  batchIdRaw: string | undefined,
  roomId: number,
): number {
  if (role === 'store_manager') return getOrCreateDailyBatch().batch_id
  const batchId = Number(batchIdRaw)
  const claim = activeClaim(batchId, roomId)
  if (!claim) fail(4030, '该房间不是你认领的，无法拍照')
  return batchId
}

function ensureUpload(fields: Record<string, string>, files: Record<string, Array<File | Blob>>) {
  const role = fields.photographer_role as PhotographerRole
  if (!fields.photographer_name) fail(4000, '缺少拍照人信息')
  if (!files.file || files.file.length === 0) fail(4000, '请拍摄设备照片')
  return role
}

const hostPhotos: HostPhoto[] = []
let nextPhotoId = 0
route('POST', '/api/v1/host-photos/upload', async (c) => {
  const { fields, files } = c
  const role = ensureUpload(fields, files)
  const roomId = Number(fields.room_id)
  const batchId = resolveBatchId(role, fields.batch_id, roomId)
  assertBatchOpen(batchId)
  const url = await blobToDataUrl(files.file[0])
  const item = {
    host_photo_id: ++nextPhotoId,
    batch_id: batchId,
    room_id: roomId,
    photographer_name: fields.photographer_name,
    photo_url: url,
    thumb_url: url,
    shot_at: nowStr(),
  }
  hostPhotos.push(item)
  return item
})

route('DELETE', '/api/v1/host-photos/:id', (c) => {
  const index = hostPhotos.findIndex(p => p.host_photo_id === Number(c.params.id))
  const photo = hostPhotos[index]
  if (!photo) fail(4040, '主机照片不存在或已删除')
  assertBatchOpen(photo.batch_id)
  if ((c.body as {operator_name?: string}).operator_name !== photo.photographer_name) fail(4030, '只能删除本人的照片')
  if (!photo.shot_at.startsWith(todayStr())) fail(4094, '只能删除当天的照片')
  hostPhotos.splice(index, 1)
  return { host_photo_id: photo.host_photo_id }
})

route('POST', '/api/v1/recognition/upload', (c) => {
  const { fields, files } = c
  const role = ensureUpload(fields, files)
  const roomId = Number(fields.room_id)
  const batchId = resolveBatchId(role, fields.batch_id, roomId)
  assertBatchOpen(batchId)

  const branch = mockBranch()
  // 失败分支：识别超时（5040）/ 引擎预热（5030），前端应进入失败卡片可重试
  if (branch === 'timeout') {
    fail(5040, '识别超时，请重试或重拍')
  }
  if (branch === 'warmup') {
    fail(5030, '识别引擎预热中，请稍后重试')
  }
  if (branch === 'orange') {
    return {
      branch: 'orange',
      recognition: {
        asset_no: '',
        code_type: null,
        confidence: null,
        asset_type: '',
        asset_name: '',
        brand: '',
        sku: '',
        ocr_raw_text: '',
        branch: 'orange',
        suspect_positions: [],
      },
      record: null,
      duplicate: null,
      cross_batch_warning: false,
    }
  }
  if (branch === 'yellow') {
    const rec = buildRecord({
      batchId,
      roomId,
      role,
      name: fields.photographer_name,
      assetNo: '20240?1463',
      assetType: '',
      assetName: '',
      codeType: 'ocr',
      confidence: 'medium',
      status: 'uncertain',
      ocrRaw: '20240?1463',
    })
    records.push(rec)
    return {
      branch: 'yellow',
      recognition: {
        asset_no: '20240?1463',
        code_type: 'ocr',
        confidence: 'medium',
        asset_type: '',
        asset_name: '',
        brand: '',
        sku: '',
        ocr_raw_text: '20240?1463',
        branch: 'yellow',
        suspect_positions: [5],
      },
      record: rec,
      duplicate: null,
      cross_batch_warning: false,
    }
  }
  // 绿：生成新的唯一编号
  const seq = nextRecordId()
  const assetNo = `202407${String(1000 + (seq % 9000))}`
  const rec = buildRecord({
    batchId,
    roomId,
    role,
    name: fields.photographer_name,
    assetNo,
    assetType: '采集卡',
    assetName: '圆刚 GC553-g2 采集卡',
    brand: '圆刚',
    sku: 'GC553-g2',
    codeType: 'barcode',
    confidence: 'high',
    status: 'normal',
    ocrRaw: `圆刚 GC553-g2 采集卡\n${assetNo}`,
  })
  // 查重未命中同房间硬拦截（否则 applyDedup 内部抛 4090，不执行 push）
  const res = applyDedup(rec)
  records.push(rec)
  return res
})

route('POST', '/api/v1/records/manual', (c) => {
  const { fields, files } = c
  const role = ensureUpload(fields, files)
  const roomId = Number(fields.room_id)
  const batchId = resolveBatchId(role, fields.batch_id, roomId)
  assertBatchOpen(batchId)
  const assetNo = norm(fields.asset_no ?? '')
  if (!assetNo) fail(4000, '请输入资产编号')
  const rec = buildRecord({
    batchId,
    roomId,
    role,
    name: fields.photographer_name,
    assetNo,
    assetType: fields.asset_type || '',
    assetName: fields.asset_name || '',
    brand: fields.brand || '',
    sku: fields.sku || '',
    codeType: 'manual',
    confidence: 'manual',
    status: 'normal',
    retryCount: Number(fields.retry_count ?? 0),
  })
  // 同房间重复会在此抛 4090，记录不入数组
  const manualRes = applyDedup(rec)
  records.push(rec)
  return manualRes
})

route('POST', '/api/v1/records/no-code', (c) => {
  const { fields, files } = c
  const role = ensureUpload(fields, files)
  const roomId = Number(fields.room_id)
  const batchId = resolveBatchId(role, fields.batch_id, roomId)
  assertBatchOpen(batchId)
  const assetType = (fields.asset_type ?? '').trim()
  const assetName = (fields.asset_name ?? '').trim()
  if (!assetType) fail(4000, '请选择资产类型')
  if (!assetName) fail(4000, '请填写资产名称')
  const isDamaged = fields.is_damaged === '1'
  const damageFiles = files.damage_files ?? []
  if (isDamaged) {
    if (!fields.damage_desc || !fields.damage_desc.trim()) fail(4000, '损坏需上传照片并填写描述')
    if (damageFiles.length === 0) fail(4000, '损坏需上传照片并填写描述')
  }
  // 类型沉淀
  let typeItem = assetTypes.find((t) => t.type_name === assetType && t.enabled === 1)
  if (!typeItem) {
    const exist = assetTypes.find((t) => t.type_name === assetType)
    if (exist && exist.enabled === 0) {
      fail(4000, '该类型已停用，联系管理员')
    }
    typeItem = {
      dict_id: nextDictId(),
      type_name: assetType,
      source: 'user',
      enabled: 1,
      created_by_name: fields.photographer_name,
      created_at: nowStr(),
      merged_to_dict_id: null,
    }
    assetTypes.push(typeItem)
  }
  const rec = buildRecord({
    batchId,
    roomId,
    role,
    name: fields.photographer_name,
    assetNo: null,
    assetType,
    assetName,
    brand: fields.brand || '',
    sku: fields.sku || '',
    codeType: 'none',
    confidence: 'manual',
    status: 'no_code',
    isDamaged,
    damageDesc: isDamaged ? fields.damage_desc : undefined,
    damagePhotos: isDamaged ? damageFiles.map((_, i) => svgThumb(`损坏${i + 1}`, '#ee0a24')) : undefined,
  })
  records.push(rec)
  return rec
})

route('POST', '/api/v1/records/:id/confirm', (c) => {
  const rec = records.find((r) => r.record_id === Number(c.params.id))
  if (!rec) fail(4040, '记录不存在或已删除')
  if (rec.status !== 'uncertain') fail(4094, '该记录当前状态不允许确认')
  const assetNo = norm((c.body as { asset_no?: string }).asset_no ?? '')
  if (!assetNo) fail(4000, '请输入资产编号')
  const d = dedup(assetNo, rec.batch_id, rec.room_id, rec.record_id)
  rec.asset_no = assetNo
  rec.code_type = 'manual'
  rec.confidence = 'manual'
  rec.status = d.status
  if (d.duplicate) {
    rec.duplicate_ref_room = d.duplicate.ref_room_name
    rec.duplicate_ref_record_id = d.duplicate.ref_record_id
  }
  // 确认编号后待补录问题解决（10.2：补录完整后 need_recheck 清 0）
  rec.need_recheck = 0
  rec.updated_at = nowStr()
  return rec
})

route('GET', '/api/v1/rooms/:id/records', (c) => {
  const roomId = Number(c.params.id)
  const room = getRoom(roomId)
  let batchId: number
  if (c.query.batch_id !== undefined && c.query.batch_id !== '') {
    batchId = Number(c.query.batch_id)
  } else {
    batchId = getOrCreateDailyBatch().batch_id
  }
  const list = validRecords(roomId, batchId)
  // 排序：uncertain/no_code/damaged 置顶，其余 shot_at 倒序
  const top = list.filter((r) => r.status === 'uncertain' || r.status === 'no_code' || r.is_damaged === 1)
  const rest = list
    .filter((r) => !top.includes(r))
    .sort((a, b) => (a.shot_at < b.shot_at ? 1 : -1))
  const ordered = [...top, ...rest]
  const submittedAt =
    list.length > 0 && list.every((r) => r.submitted_at) ? list[0].submitted_at : null
  return {
    room_id: roomId,
    batch_id: batchId,
    room_name: room.room_name,
    room_type: room.room_type,
    total_count: list.length,
    uncertain_count: list.filter((r) => r.status === 'uncertain').length,
    no_code_count: list.filter((r) => r.status === 'no_code').length,
    damaged_count: list.filter((r) => r.is_damaged === 1).length,
    duplicate_count: list.filter((r) => r.status === 'duplicate_code').length,
    recheck_count: list.filter((r) => r.need_recheck === 1).length,
    submitted_at: submittedAt,
    host_photos: hostPhotos.filter(p => p.room_id === roomId && p.batch_id === batchId),
    items: ordered,
  }
})

function findEditableRecord(id: number, operator: string) {
  const rec = records.find((r) => r.record_id === id)
  if (!rec || rec.is_deleted === 1) fail(4040, '记录不存在或已删除')
  if (!mockAdminLoggedIn) {
    const todayDate = todayStr()
    if (!rec.shot_at.startsWith(todayDate)) fail(4094, '该记录为隔天记录，H5 不可修改，请前往 PC 补录')
    if (rec.photographer_name !== operator) fail(4030, '只能修改本人的记录')
    if (rec.submitted_at && rec.photographer_name !== operator) fail(4094, '该记录已提交，H5 不可修改')
  }
  const batch = activeBatchById(rec.batch_id)
  if (batch?.status === 'closed') fail(4230, '当天批次已结束，为只读状态')
  return rec
}

route('PUT', '/api/v1/records/:id', (c) => {
  const b = c.body as {
    operator_name: string
    asset_no?: string
    asset_type?: string
    asset_name?: string
    brand?: string
    sku?: string
  }
  const rec = findEditableRecord(Number(c.params.id), b.operator_name)
  if (b.asset_type !== undefined) rec.asset_type = b.asset_type
  if (b.asset_name !== undefined) rec.asset_name = b.asset_name
  if (b.brand !== undefined) rec.brand = b.brand
  if (b.sku !== undefined) rec.sku = b.sku
  if (b.asset_no !== undefined && b.asset_no !== '') {
    const no = norm(b.asset_no)
    const d = dedup(no, rec.batch_id, rec.room_id, rec.record_id)
    rec.asset_no = no
    rec.code_type = 'manual'
    rec.confidence = 'manual'
    rec.status = d.status
    if (d.duplicate) {
      rec.duplicate_ref_room = d.duplicate.ref_room_name
      rec.duplicate_ref_record_id = d.duplicate.ref_record_id
    }
  }
  // 后台补录（10.2）：信息补全后清待补录标记。
  // 无码记录补全口径=类型+名称；其余记录还需有资产编号。
  const complete =
    rec.asset_type.trim() !== '' &&
    rec.asset_name.trim() !== '' &&
    (rec.status === 'no_code' || (rec.asset_no && rec.asset_no.trim() !== '')) &&
    rec.status !== 'uncertain'
  if (complete) rec.need_recheck = 0
  rec.updated_at = nowStr()
  return rec
})

route('POST', '/api/v1/records/:id/damage', (c) => {
  const { fields, files } = c
  const rec = findEditableRecord(Number(c.params.id), fields.operator_name)
  if (!fields.damage_desc || !fields.damage_desc.trim()) fail(4000, '请填写损坏描述')
  if (!files.files || files.files.length === 0) fail(4000, '请至少上传 1 张损坏照片')
  const photos = files.files.map((_, i) => svgThumb(`损坏${i + 1}`, '#ee0a24'))
  rec.is_damaged = 1
  rec.damage_desc = fields.damage_desc.trim()
  rec.damage_photo_urls = photos
  rec.damage_thumb_urls = photos
  rec.updated_at = nowStr()
  return rec
})

route('POST', '/api/v1/records/:id/damage/cancel', (c) => {
  const operator = (c.body as { operator_name?: string }).operator_name ?? ''
  const rec = findEditableRecord(Number(c.params.id), operator)
  rec.is_damaged = 0
  rec.damage_desc = null
  rec.damage_photo_urls = []
  rec.damage_thumb_urls = []
  rec.updated_at = nowStr()
  return rec
})

route('DELETE', '/api/v1/records/:id', (c) => {
  const operator = (c.body as { operator_name?: string }).operator_name ?? ''
  const rec = findEditableRecord(Number(c.params.id), operator)
  if (!mockAdminLoggedIn) {
    if (rec.submitted_at && rec.status !== 'no_code') fail(4094, '已提交记录不可删除，请联系队长在 PC 删除')
    if (rec.photographer_name !== operator) fail(4030, '只能删除本人的记录')
  }
  rec.is_deleted = 1
  rec.deleted_by_name = operator
  rec.deleted_at = nowStr()
  rec.updated_at = nowStr()
  return { ok: true }
})

/* ---------- 提交与群消息 ---------- */

route('GET', '/api/v1/rooms/:id/pending', (c) => {
  const roomId = Number(c.params.id)
  let batchId = c.query.batch_id ? Number(c.query.batch_id) : getOrCreateDailyBatch().batch_id
  const list = validRecords(roomId, batchId)
  const uncertain = list.filter((r) => r.status === 'uncertain').length
  return {
    uncertain_count: uncertain,
    no_code_incomplete_count: 0,
    total_count: list.length,
    can_commit_without_force: uncertain === 0,
  }
})

function roomMessage(roomId: number, batchId: number, role: PhotographerRole) {
  const room = getRoom(roomId)
  const list = validRecords(roomId, batchId)
  const m = buildMessage(room, role, list)
  return {
    room_id: roomId,
    room_name: room.room_name,
    room_type: room.room_type,
    text: m.text,
    stats: m.stats,
  }
}

route('POST', '/api/v1/submit/preview', (c) => {
  const b = c.body as {
    batch_id?: number
    room_ids: number[]
    photographer_role: PhotographerRole
  }
  const items = b.room_ids.map((rid) => {
    const batchId = b.batch_id ?? getOrCreateDailyBatch().batch_id
    return roomMessage(rid, batchId, b.photographer_role)
  })
  return { items }
})

route('POST', '/api/v1/rooms/:id/submit', (c) => {
  const roomId = Number(c.params.id)
  const b = c.body as {
    batch_id?: number
    photographer_role: PhotographerRole
    photographer_name: string
    force: boolean
  }
  const batchId = b.batch_id ?? getOrCreateDailyBatch().batch_id
  assertBatchOpen(batchId)
  const list = validRecords(roomId, batchId)
  if (list.length === 0) fail(4000, '本房间暂无可提交的设备记录')
  const uncertain = list.filter((r) => r.status === 'uncertain')
  if (uncertain.length > 0 && !b.force) {
    fail(4001, `还有 ${uncertain.length} 项未处理：待确认 ${uncertain.length} / 无码待补全 0 / 识别失败 0`, {
      uncertain_count: uncertain.length,
      no_code_incomplete_count: 0,
    })
  }
  const room = getRoom(roomId)
  const ts = nowStr()
  list.forEach((r) => {
    r.submitted_at = ts
    r.room_name_snapshot = room.room_name
    if (b.force && r.status === 'uncertain') r.need_recheck = 1
  })
  const m = roomMessage(roomId, batchId, b.photographer_role)
  const recheck = list.filter((r) => r.need_recheck === 1).length
  return { room_id: roomId, submitted_at: ts, recheck_count: recheck, message: m }
})

/* ---------- 飞书 ---------- */

route('POST', '/api/v1/feishu/send', (c) => {
  const b = c.body as { items: Array<{ room_id: number; text: string }> }
  const failIds = mockFeishuFailRoomIds()
  const results = b.items.map((it) => {
    if (failIds.includes(it.room_id)) {
      return {
        room_id: it.room_id,
        success: false,
        feishu_code: 19024,
        error: '关键词不存在或签名错误（模拟失败）',
      }
    }
    return { room_id: it.room_id, success: true, feishu_code: 0, error: null }
  })
  return { results }
})

/* ---------- 看板 / 记录总览 ---------- */

function dashboardRows(batchId: number) {
  const batch = activeBatchById(batchId)
  if (!batch) return []
  // full_zone：以有效认领为基准；daily：以记录拍照人聚合
  const rows = []
  if (batch.batch_type === 'full_zone') {
    // 改派后同房间可能存在多条历史认领，看板只展示当前有效认领（status=active）
    const activeClaims = claims
      .filter((x) => x.batch_id === batchId && x.status === 'active')
      // 每房间仅保留最新一条 active（按 claim_id 最大）
      .reduce((map, x) => {
        const exist = map.get(x.room_id)
        if (!exist || x.claim_id > exist.claim_id) map.set(x.room_id, x)
        return map
      }, new Map())
    for (const claim of activeClaims.values()) {
      const room = getRoom(claim.room_id)
      const list = validRecords(room.room_id, batchId)
      const submitted = list.length > 0 && list.every((r) => r.submitted_at)
      const recheck = list.filter((r) => r.need_recheck === 1).length
      let state = 'claimed'
      if (submitted) state = recheck > 0 ? 'submitted_recheck' : 'submitted'
      rows.push({
        room_id: room.room_id,
        room_name: room.room_name,
        room_no: room.room_no,
        room_type: room.room_type,
        floor: room.floor,
            claimer_name: claim.claimer_name,
        claim_status: claim.status,
        room_state: state,
        device_count: list.length,
        uncertain_count: list.filter((r) => r.status === 'uncertain').length,
        no_code_count: list.filter((r) => r.status === 'no_code').length,
        damaged_count: list.filter((r) => r.is_damaged === 1).length,
        duplicate_count: list.filter((r) => r.status === 'duplicate_code').length,
        recheck_count: recheck,
        submitted_at: submitted ? list[0].submitted_at : null,
      })
    }
  } else {
    const roomIds = Array.from(new Set(records.filter((r) => r.batch_id === batchId && r.is_deleted === 0).map((r) => r.room_id)))
    for (const roomId of roomIds) {
      const room = getRoom(roomId)
      const list = validRecords(roomId, batchId)
      const names = Array.from(new Set(list.map((r) => r.photographer_name)))
      const submitted = list.length > 0 && list.every((r) => r.submitted_at)
      const recheck = list.filter((r) => r.need_recheck === 1).length
      rows.push({
        room_id: room.room_id,
        room_name: room.room_name,
        room_no: room.room_no,
        room_type: room.room_type,
        floor: room.floor,
        claimer_name: names.join('、'),
        claim_status: null,
        room_state: submitted ? (recheck > 0 ? 'submitted_recheck' : 'submitted') : 'claimed',
        device_count: list.length,
        uncertain_count: list.filter((r) => r.status === 'uncertain').length,
        no_code_count: list.filter((r) => r.status === 'no_code').length,
        damaged_count: list.filter((r) => r.is_damaged === 1).length,
        duplicate_count: list.filter((r) => r.status === 'duplicate_code').length,
        recheck_count: recheck,
        submitted_at: submitted ? list[0].submitted_at : null,
      })
    }
  }
  return rows
}

route('GET', '/api/v1/admin/dashboard', (c) => {
  const q = c.query
  let batchId = q.batch_id ? Number(q.batch_id) : batches.find((b) => b.batch_type === 'full_zone' && b.batch_date === todayStr())?.batch_id
  if (!batchId) batchId = 1
  let rows = dashboardRows(batchId)
  if (q.room_type) rows = rows.filter((r) => r.room_type === q.room_type)
  if (q.floor !== undefined && q.floor !== '') rows = rows.filter((r) => r.floor === Number(q.floor))
  if (q.claimer_name) rows = rows.filter((r) => (r.claimer_name ?? '').includes(String(q.claimer_name)))
  if (q.keyword) rows = rows.filter((r) => r.room_name.includes(String(q.keyword)))
  // 负责人汇总
  const ownerMap = new Map<string, { claimed: number; submitted: number }>()
  dashboardRows(batchId).forEach((r) => {
    if (!r.claimer_name) return
    const cur = ownerMap.get(r.claimer_name) ?? { claimed: 0, submitted: 0 }
    cur.claimed += 1
    if (r.room_state === 'submitted' || r.room_state === 'submitted_recheck') cur.submitted += 1
    ownerMap.set(r.claimer_name, cur)
  })
  const owner_summary = Array.from(ownerMap.entries()).map(([name, v]) => ({
    claimer_name: name,
    claimed_rooms: v.claimed,
    submitted_rooms: v.submitted,
  }))
  const allRows = dashboardRows(batchId)
  const totals = {
    rooms: rooms.filter((r) => r.enabled === 1).length,
    claimed_rooms: allRows.length,
    submitted_rooms: allRows.filter((r) => r.room_state === 'submitted' || r.room_state === 'submitted_recheck').length,
    devices: allRows.reduce((s, r) => s + r.device_count, 0),
    no_code: allRows.reduce((s, r) => s + r.no_code_count, 0),
    damaged: allRows.reduce((s, r) => s + r.damaged_count, 0),
    duplicate: allRows.reduce((s, r) => s + r.duplicate_count, 0),
    recheck: allRows.reduce((s, r) => s + r.recheck_count, 0),
  }
  return { batch_id: batchId, batch_type: activeBatchById(batchId)?.batch_type ?? 'full_zone', rows, owner_summary, totals }
})

function recordToRow(r: DeviceRecord) {
  return r
}

route('GET', '/api/v1/admin/records/recheck', (c) => {
  const q = c.query
  let list = records.filter((r) => r.need_recheck === 1 || r.status === 'uncertain')
  if (q.batch_id) list = list.filter((r) => r.batch_id === Number(q.batch_id))
  if (q.room_id) list = list.filter((r) => r.room_id === Number(q.room_id))
  list.sort((a, b) => (a.shot_at < b.shot_at ? 1 : -1))
  return paginate(list.map(recordToRow), Number(q.page), Number(q.page_size))
})

route('GET', '/api/v1/admin/records', (c) => {
  const q = c.query
  const includeDeleted = Number(q.include_deleted ?? 0) === 1
  let list = records.slice()
  if (!includeDeleted) list = list.filter((r) => r.is_deleted === 0)
  if (q.batch_id) list = list.filter((r) => r.batch_id === Number(q.batch_id))
  if (q.room_id) list = list.filter((r) => r.room_id === Number(q.room_id))
  if (q.status) list = list.filter((r) => r.status === q.status)
  if (q.is_damaged !== undefined && q.is_damaged !== '') list = list.filter((r) => r.is_damaged === Number(q.is_damaged))
  if (q.photographer_name) list = list.filter((r) => r.photographer_name.includes(String(q.photographer_name)))
  list.sort((a, b) => (a.shot_at < b.shot_at ? 1 : -1))
  return paginate(list, Number(q.page), Number(q.page_size))
})

/* ---------- 字典 ---------- */

route('GET', '/api/v1/asset-types', (c) => {
  const q = c.query
  let list = assetTypes.slice()
  if (Number(q.enabled_only ?? 1) === 1) list = list.filter((t) => t.enabled === 1)
  if (q.keyword) list = list.filter((t) => t.type_name.includes(String(q.keyword)))
  return { items: list }
})

route('POST', '/api/v1/asset-types', (c) => {
  const b = c.body as { type_name: string; created_by_name: string }
  const name = b.type_name.trim()
  const exist = assetTypes.find((t) => t.type_name === name)
  if (exist) {
    if (exist.enabled === 1) return exist
    fail(4000, '该类型已停用，联系管理员')
  }
  const item: AssetTypeItem = {
    dict_id: nextDictId(),
    type_name: name,
    source: 'user',
    enabled: 1,
    created_by_name: b.created_by_name,
    created_at: nowStr(),
    merged_to_dict_id: null,
  }
  assetTypes.push(item)
  return item
})

route('POST', '/api/v1/admin/asset-types/:id/disable', (c) => {
  const t = assetTypes.find((x) => x.dict_id === Number(c.params.id))
  if (!t) fail(4040, '字典项不存在')
  t.enabled = 0
  return { ok: true }
})

route('POST', '/api/v1/admin/asset-types/merge', (c) => {
  const b = c.body as { source_ids: number[]; target_id: number; operator_name: string }
  const target = assetTypes.find((t) => t.dict_id === b.target_id)
  if (!target) fail(4040, '目标类型不存在')
  b.source_ids.forEach((sid) => {
    const t = assetTypes.find((x) => x.dict_id === sid)
    if (t && t.dict_id !== b.target_id) {
      t.enabled = 0
      t.merged_to_dict_id = b.target_id
    }
  })
  return { ok: true }
})

route('GET', '/api/v1/asset-names', (c) => {
  const q = c.query
  const type = String(q.asset_type ?? '')
  const kw = String(q.keyword ?? '')
  const limit = Number(q.limit ?? 10)
  const set = new Set<string>()
  records
    .filter((r) => r.is_deleted === 0 && r.asset_type === type && r.asset_name)
    .forEach((r) => {
      if (!kw || r.asset_name.includes(kw)) set.add(r.asset_name)
    })
  return { items: Array.from(set).slice(0, limit) }
})

/* ---------- 后台口令 ---------- */

let mockAdminLoggedIn = false

route('POST', '/api/v1/admin/auth/login', (c) => {
  const password = (c.body as { password?: string }).password ?? ''
  if (password !== MOCK_ADMIN_PASSWORD) {
    fail(4011, '口令错误，请重试')
  }
  mockAdminLoggedIn = true
  const exp = new Date(Date.now() + 12 * 3600 * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  const expiresAt = `${exp.getFullYear()}-${pad(exp.getMonth() + 1)}-${pad(exp.getDate())} ${pad(exp.getHours())}:${pad(exp.getMinutes())}:${pad(exp.getSeconds())}`
  return { role: 'admin', expires_at: expiresAt }
})

route('POST', '/api/v1/admin/auth/logout', () => {
  mockAdminLoggedIn = false
  return { ok: true }
})

/* ---------- 导出（blob，mock 生成 CSV 占位） ---------- */

const EXPORT_FILES: Record<string, string> = {
  '/api/v1/admin/exports/stocktake': '盘点表',
  '/api/v1/admin/exports/duplicate': '重复编码清单',
  '/api/v1/admin/exports/damage': '损坏清单',
}

/* =====================================================================
 * v0.3 增量接口 mock（4.5~4.11 / 17.1 / 18.1~18.3 / 19.1 / 20.1~20.2 / 21.1）
 * ===================================================================== */

/** 读取入参：multipart 取解析后的 fields，否则取 JSON body */
function formInput(c: Ctx): Record<string, unknown> {
  return c.body instanceof FormData
    ? c.fields
    : ((c.body as Record<string, unknown>) ?? {})
}

/** 上传文件转 data URL（mock 内存可渲染） */
function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = () => reject(new Error('读取文件失败'))
    reader.readAsDataURL(blob)
  })
}

/** 找批次（默认排除软删） */
function findBatch(batchId: number, includeDeleted = false) {
  return batches.find(
    (b) => b.batch_id === batchId && (includeDeleted || b.is_deleted === 0),
  )
}

/** 当天集中盘点批次（full_zone） */
function todayFullZoneBatch() {
  return batches.find(
    (b) =>
      b.batch_type === 'full_zone' &&
      b.batch_date === todayStr() &&
      b.is_deleted === 0,
  )
}

/** 房间状态派生（依据有效认领与记录提交时间） */
function deriveRoomState(
  roomId: number,
  batchId: number,
): { state: RoomState; submittedAt: string | null } {
  const claim = activeClaim(batchId, roomId)
  if (!claim) return { state: 'unclaimed', submittedAt: null }
  const list = validRecords(roomId, batchId)
  const submitted = list.filter((r) => !!r.submitted_at)
  if (submitted.length === 0) return { state: 'claimed', submittedAt: null }
  const submittedAt =
    submitted.map((r) => r.submitted_at ?? '').sort().pop() ?? null
  const recheck = list.some((r) => r.need_recheck === 1)
  return {
    state: recheck ? 'submitted_recheck' : 'submitted',
    submittedAt,
  }
}

/** 房间异常汇总 */
function buildRoomSummary(roomId: number, batchId: number) {
  const list = validRecords(roomId, batchId)
  return {
    total_count: list.length,
    uncertain_count: list.filter((r) => r.status === 'uncertain').length,
    no_code_count: list.filter((r) => r.status === 'no_code').length,
    damaged_count: list.filter((r) => r.is_damaged === 1).length,
    duplicate_count: list.filter((r) => r.status === 'duplicate_code').length,
    recheck_count: list.filter((r) => r.need_recheck === 1).length,
  }
}

/** 全零汇总（无批次时） */
function zeroSummary() {
  return {
    total_count: 0,
    uncertain_count: 0,
    no_code_count: 0,
    damaged_count: 0,
    duplicate_count: 0,
    recheck_count: 0,
  }
}

/** 异常置顶排序（待确认/无码/损坏/重复在前） */
function abnormalFirst(list: DeviceRecord[]): DeviceRecord[] {
  const rank = (r: DeviceRecord) =>
    r.status === 'uncertain' ||
    r.status === 'no_code' ||
    r.is_damaged === 1 ||
    r.status === 'duplicate_code'
      ? 0
      : 1
  return [...list].sort(
    (a, b) => rank(a) - rank(b) || a.shot_at.localeCompare(b.shot_at),
  )
}

/* ---------- 4.5 自主创建批次 ---------- */

route('POST', '/api/v1/admin/batches', (c) => {
  const b = formInput(c)
  const batchType = String(b.batch_type ?? '')
  const batchDate = String(b.batch_date ?? '')
  if (batchType !== 'full_zone' && batchType !== 'daily') {
    fail(4000, '批次类型非法')
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(batchDate)) {
    fail(4000, '批次日期格式应为 YYYY-MM-DD')
  }
  const existing = batches.find(
    (x) =>
      x.batch_type === batchType &&
      x.batch_date === batchDate &&
      x.is_deleted === 0,
  )
  if (existing) {
    fail(
      4096,
      `该日期的${batchType === 'full_zone' ? '集中盘点' : '日常自查'}批次已存在`,
      existing,
    )
  }
  const batchId = Math.max(...batches.map((x) => x.batch_id)) + 1
  const defaultName =
    batchType === 'full_zone'
      ? `${batchDate} 集中盘点`
      : `${batchDate} 店长自查`
  const batch: Batch = {
    batch_id: batchId,
    batch_type: batchType,
    batch_name: b.batch_name ? String(b.batch_name) : defaultName,
    batch_date: batchDate,
    status: 'open',
    created_by_name: b.created_by_name ? String(b.created_by_name) : '队长',
    closed_by_name: null,
    created_at: nowStr(),
    closed_at: null,
    is_deleted: 0,
  }
  batches.push(batch)
  return batch
})

/* ---------- 4.6 重新打开批次 ---------- */

route('POST', '/api/v1/admin/batches/:id/reopen', (c) => {
  const batch = findBatch(Number(c.params.id), true)
  if (!batch) fail(4040, '批次不存在')
  if (batch.status === 'closed') {
    batch.status = 'open'
    batch.closed_at = null
    batch.closed_by_name = null
  }
  return batch
})

/* ---------- 4.7 删除批次（force 级联） ---------- */

route('DELETE', '/api/v1/admin/batches/:id', (c) => {
  const batchId = Number(c.params.id)
  const force = Number(c.query.force ?? 0)
  const batch = findBatch(batchId, true)
  if (!batch) fail(4040, '批次不存在')
  const deviceCount = records.filter(
    (r) => r.batch_id === batchId && r.is_deleted === 0,
  ).length
  const claimCount = claims.filter((x) => x.batch_id === batchId).length
  if (force !== 1) {
    if (deviceCount === 0 && claimCount === 0) {
      batches.splice(batches.indexOf(batch), 1)
      return {
        batch_id: batchId,
        deleted: true,
        mode: 'hard',
        device_count: 0,
        claim_count: 0,
      }
    }
    fail(4095, '该批次存在设备记录或认领，删除需级联确认', {
      batch_id: batchId,
      device_count: deviceCount,
      claim_count: claimCount,
    })
  }
  // force=1 级联软删
  batch.is_deleted = 1
  records
    .filter((r) => r.batch_id === batchId)
    .forEach((r) => {
      r.is_deleted = 1
    })
  claims
    .filter((x) => x.batch_id === batchId)
    .forEach((x) => {
      x.status = 'released'
    })
  return {
    batch_id: batchId,
    deleted: true,
    mode: 'soft',
    device_count: deviceCount,
    claim_count: claimCount,
  }
})

/* ---------- 4.10 批次详情 ---------- */

route('GET', '/api/v1/batches/:id', (c) => {
  const batch = findBatch(Number(c.params.id))
  if (!batch) fail(4040, '批次不存在')
  return batch
})

/* ---------- 17.1 房间详情 ---------- */

route('GET', '/api/v1/admin/rooms/:id/detail', (c) => {
  const roomId = Number(c.params.id)
  const room = getRoom(roomId)
  if (!room) fail(4040, '房间不存在')
  const batchId =
    c.query.batch_id !== undefined
      ? Number(c.query.batch_id)
      : (todayFullZoneBatch()?.batch_id ?? null)
  const batch = batchId !== null ? findBatch(batchId, true) : null
  const page = Number(c.query.page ?? 1)
  const pageSize = Number(c.query.page_size ?? 20)
  const claimRaw = batchId !== null ? activeClaim(batchId, roomId) : undefined
  const { state, submittedAt } =
    batchId !== null
      ? deriveRoomState(roomId, batchId)
      : { state: 'unclaimed' as RoomState, submittedAt: null }
  const summary = batchId !== null ? buildRoomSummary(roomId, batchId) : zeroSummary()
  const list = batchId !== null ? abnormalFirst(validRecords(roomId, batchId)) : []
  const paged = paginate(list, page, pageSize)
  return {
    room: {
      room_id: room.room_id,
      room_name: room.room_name,
      room_no: room.room_no,
      room_type: room.room_type,
      floor: room.floor,
      owner_store_manager: room.owner_store_manager,
      enabled: room.enabled,
      remark: room.remark,
    },
    batch: batch
      ? {
          batch_id: batch.batch_id,
          batch_type: batch.batch_type,
          batch_name: batch.batch_name,
          batch_date: batch.batch_date,
          status: batch.status,
        }
      : null,
    batch_id: batchId,
    claim: claimRaw
      ? {
          claim_id: claimRaw.claim_id,
          claim_type: claimRaw.claim_type,
          claimer_name: claimRaw.claimer_name,
          status: claimRaw.status,
          claimed_at: claimRaw.claimed_at,
        }
      : null,
    room_state: state,
    submitted_at: submittedAt,
    summary,
    page: paged.page,
    page_size: paged.page_size,
    total: paged.total,
    items: paged.items,
  }
})

/* ---------- 18.1 后台手动新增设备 ---------- */

route('POST', '/api/v1/admin/rooms/:id/records', async (c) => {
  const roomId = Number(c.params.id)
  const room = getRoom(roomId)
  if (!room) fail(4040, '房间不存在')
  const b = formInput(c)
  if (b.batch_id === undefined || b.batch_id === '') {
    fail(4000, '请先选择或创建批次')
  }
  const batchId = Number(b.batch_id)
  const batch = findBatch(batchId)
  if (!batch) fail(4040, '批次不存在')
  if (batch.status === 'closed') fail(4230, '批次已结束，无法新增设备')
  const assetType = String(b.asset_type ?? '').trim()
  const assetName = String(b.asset_name ?? '').trim()
  if (!assetType) fail(4000, '资产类型必填')
  if (!assetName) fail(4000, '资产名称必填')
  const isDamaged = Number(b.is_damaged ?? 0) === 1 ? 1 : 0
  const damageDesc = String(b.damage_desc ?? '').trim()
  if (isDamaged === 1 && !damageDesc) fail(4000, '损坏需填写损坏描述')
  const tagFile = c.files['file']?.[0]
  const damageFiles = c.files['damage_files'] ?? []
  if (isDamaged === 1 && damageFiles.length === 0) {
    fail(4000, '损坏需至少 1 张损坏照片')
  }
  const assetNo = String(b.asset_no ?? '').trim()
  let status: RecordStatus = 'normal'
  let dupRefRoom: string | null = null
  let dupRefRecordId: number | null = null
  if (assetNo) {
    const other = records.find((r) => r.is_deleted === 0 && r.asset_no === assetNo)
    if (other) {
      status = 'duplicate_code'
      dupRefRoom = other.room_name
      dupRefRecordId = other.record_id
    }
  } else {
    status = 'no_code'
  }
  const tagUrl = tagFile ? await blobToDataUrl(tagFile) : null
  const damageUrls = await Promise.all(damageFiles.map(blobToDataUrl))
  const ts = nowStr()
  const record: DeviceRecord = {
    record_id: nextRecordId(),
    batch_id: batchId,
    batch_type: batch.batch_type,
    room_id: roomId,
    room_name: room.room_name,
    room_name_snapshot: null,
    room_no: room.room_no,
    room_type: room.room_type,
    floor: room.floor,
    claim_type: 'self',
    photographer_role: 'store_manager',
    photographer_name: String(b.operator_name ?? '队长'),
    asset_no: assetNo || null,
    asset_type: assetType,
    asset_name: assetName,
    brand: String(b.brand ?? '').trim() || null,
    sku: String(b.sku ?? '').trim() || null,
    code_type: assetNo ? 'manual' : 'none',
    confidence: 'manual',
    status,
    is_damaged: isDamaged,
    need_recheck: 0,
    tag_photo_url: tagUrl,
    tag_thumb_url: tagUrl,
    damage_photo_urls: damageUrls,
    damage_thumb_urls: damageUrls,
    damage_desc: isDamaged ? damageDesc : null,
    duplicate_ref_room: dupRefRoom,
    duplicate_ref_record_id: dupRefRecordId,
    dup_handle_status: 'pending',
    dup_handle_remark: null,
    dup_handle_by_name: null,
    dup_handle_at: null,
    ocr_raw_text: null,
    retry_count: 0,
    is_deleted: 0,
    submitted_at: null,
    created_at: ts,
    updated_at: ts,
    shot_at: ts,
  }
  records.push(record)
  return { record, duplicate: null, cross_batch_warning: false }
})

/* ---------- 18.2 后台编辑补全 ---------- */

route('PUT', '/api/v1/admin/records/:id', async (c) => {
  const recordId = Number(c.params.id)
  const record = records.find((r) => r.record_id === recordId && r.is_deleted === 0)
  if (!record) fail(4040, '记录不存在')
  const b = formInput(c)
  if (b.asset_no !== undefined) {
    const no = String(b.asset_no).trim()
    if (no) {
      const other = records.find(
        (r) => r.is_deleted === 0 && r.asset_no === no && r.record_id !== recordId,
      )
      if (other) {
        record.status = 'duplicate_code'
        record.duplicate_ref_room = other.room_name
        record.duplicate_ref_record_id = other.record_id
      } else {
        record.asset_no = no
        if (record.status === 'no_code' || record.status === 'uncertain') {
          record.status = 'normal'
          record.code_type = 'manual'
        }
      }
    } else {
      record.asset_no = null
      record.status = 'no_code'
      record.code_type = 'none'
    }
  }
  if (b.asset_type !== undefined) record.asset_type = String(b.asset_type).trim()
  if (b.asset_name !== undefined) record.asset_name = String(b.asset_name).trim()
  if (b.brand !== undefined) record.brand = String(b.brand).trim() || null
  if (b.sku !== undefined) record.sku = String(b.sku).trim() || null
  const tagFile = c.files['tag_file']?.[0]
  if (tagFile) {
    const url = await blobToDataUrl(tagFile)
    record.tag_photo_url = url
    record.tag_thumb_url = url
  }
  if (b.is_damaged !== undefined) {
    if (Number(b.is_damaged) !== 1) {
      record.is_damaged = 0
      record.damage_desc = null
      record.damage_photo_urls = []
      record.damage_thumb_urls = []
    } else {
      record.is_damaged = 1
      const desc =
        b.damage_desc !== undefined
          ? String(b.damage_desc).trim()
          : record.damage_desc ?? ''
      if (!desc) fail(4000, '损坏需填写损坏描述')
      record.damage_desc = desc
      let kept: string[]
      if (b.keep_damage_urls !== undefined) {
        try {
          kept = JSON.parse(String(b.keep_damage_urls)) as string[]
        } catch {
          kept = []
        }
      } else {
        kept = record.damage_photo_urls
      }
      record.damage_photo_urls = record.damage_photo_urls.filter((u) =>
        kept.includes(u),
      )
      record.damage_thumb_urls = record.damage_thumb_urls.filter((u) =>
        kept.includes(u),
      )
      const newOnes = await Promise.all(
        (c.files['damage_files'] ?? []).map(blobToDataUrl),
      )
      record.damage_photo_urls.push(...newOnes)
      record.damage_thumb_urls.push(...newOnes)
      if (record.damage_photo_urls.length === 0) {
        fail(4000, '损坏需至少 1 张损坏照片')
      }
    }
  }
  record.updated_at = nowStr()
  return { record, duplicate: null, cross_batch_warning: false }
})

/* ---------- 18.3 重复编码处理 ---------- */

route('PUT', '/api/v1/admin/records/:id/dup-handle', (c) => {
  const record = records.find(
    (r) => r.record_id === Number(c.params.id) && r.is_deleted === 0,
  )
  if (!record) fail(4040, '记录不存在')
  if (record.status !== 'duplicate_code') {
    fail(4094, '仅重复编码记录可处理')
  }
  const b = (c.body as Record<string, unknown>) ?? {}
  const operator = String(b.operator_name ?? '').trim()
  if (!operator) fail(4000, 'operator_name 必填')
  const status = String(b.dup_handle_status ?? '')
  if (status !== 'pending' && status !== 'relabeled' && status !== 'resolved') {
    fail(4000, 'dup_handle_status 非法')
  }
  record.dup_handle_status = status
  record.dup_handle_remark = String(b.dup_handle_remark ?? '').trim() || null
  record.dup_handle_by_name = operator
  record.dup_handle_at = nowStr()
  record.updated_at = nowStr()
  return record
})

/* ---------- 19.1 待办工作台 ---------- */

function todoCountsFor(batchId: number) {
  const recs = records.filter((r) => r.batch_id === batchId && r.is_deleted === 0)
  const unsubmitted = rooms.filter(
    (r) => deriveRoomState(r.room_id, batchId).state === 'claimed',
  ).length
  return {
    uncertain: recs.filter((r) => r.status === 'uncertain').length,
    duplicate_code: recs.filter((r) => r.status === 'duplicate_code').length,
    no_code: recs.filter((r) => r.status === 'no_code').length,
    damaged: recs.filter((r) => r.is_damaged === 1).length,
    recheck: recs.filter((r) => r.need_recheck === 1).length,
    unsubmitted,
  }
}

route('GET', '/api/v1/admin/todos', (c) => {
  const batchId =
    c.query.batch_id !== undefined
      ? Number(c.query.batch_id)
      : (todayFullZoneBatch()?.batch_id ?? 1)
  const counts = todoCountsFor(batchId)
  const type = c.query.type !== undefined ? String(c.query.type) : undefined
  if (!type) return { batch_id: batchId, counts, items: [] }
  const page = Number(c.query.page ?? 1)
  const pageSize = Number(c.query.page_size ?? 20)
  let items: unknown[]
  if (type === 'unsubmitted') {
    items = rooms
      .filter((r) => deriveRoomState(r.room_id, batchId).state === 'claimed')
      .map((r) => {
        const claim = activeClaim(batchId, r.room_id)
        const deviceCount = records.filter(
          (x) =>
            x.batch_id === batchId &&
            x.room_id === r.room_id &&
            x.is_deleted === 0,
        ).length
        return {
          todo_type: 'unsubmitted',
          room_id: r.room_id,
          room_name: r.room_name,
          room_state: 'claimed',
            claimer_name: claim?.claimer_name ?? null,
          device_count: deviceCount,
          submitted_at: null,
          jump: { batch_id: batchId, room_id: r.room_id, record_id: null },
        }
      })
  } else {
    items = records
      .filter((r) => {
        if (r.batch_id !== batchId || r.is_deleted !== 0) return false
        if (type === 'uncertain') return r.status === 'uncertain'
        if (type === 'duplicate_code') return r.status === 'duplicate_code'
        if (type === 'no_code') return r.status === 'no_code'
        if (type === 'damaged') return r.is_damaged === 1
        if (type === 'recheck') return r.need_recheck === 1
        return false
      })
      .map((r) => ({
        todo_type: type,
        room_id: r.room_id,
        room_name: r.room_name,
        record_id: r.record_id,
        asset_no: r.asset_no,
        asset_type: r.asset_type,
        asset_name: r.asset_name,
        status: r.status,
        is_damaged: r.is_damaged,
        photographer_name: r.photographer_name,
        shot_at: r.shot_at,
        tag_thumb_url: r.tag_thumb_url,
        duplicate_ref_room: r.duplicate_ref_room,
        dup_handle_status: r.dup_handle_status,
        jump: { batch_id: batchId, room_id: r.room_id, record_id: r.record_id },
      }))
  }
  const paged = paginate(items, page, pageSize)
  return {
    batch_id: batchId,
    counts,
    type,
    page: paged.page,
    page_size: paged.page_size,
    total: paged.total,
    items: paged.items,
  }
})

/* ---------- 20.1 台账搜索 ---------- */

route('GET', '/api/v1/admin/ledger/search', (c) => {
  const keyword = String(c.query.keyword ?? '').trim()
  if (!keyword) fail(4000, '请输入编号或名称关键字')
  const scopeBatch =
    c.query.batch_id !== undefined
      ? Number(c.query.batch_id)
      : (todayFullZoneBatch()?.batch_id ?? null)
  const rows: LedgerRow[] = []
  records
    .filter((r) => r.is_deleted === 0)
    .forEach((r) => {
      const matchNo = !!r.asset_no && r.asset_no.includes(keyword)
      const matchName = !!r.asset_name && r.asset_name.includes(keyword)
      if (!matchNo && !matchName) return
      // 无码结果仅在范围批次内
      if (!r.asset_no && r.batch_id !== scopeBatch) return
      const batch = findBatch(r.batch_id, true)
      rows.push({
        asset_no: r.asset_no,
        trackable: !!r.asset_no,
        record_id: r.record_id,
        asset_type: r.asset_type,
        asset_name: r.asset_name,
        brand: r.brand,
        sku: r.sku,
        status: r.status,
        is_damaged: r.is_damaged,
        room_id: r.room_id,
        room_name: r.room_name,
        batch_id: r.batch_id,
        batch_name: batch?.batch_name ?? '',
        batch_date: batch?.batch_date ?? '',
        photographer_name: r.photographer_name,
        shot_at: r.shot_at,
      })
    })
  return paginate(
    rows,
    Number(c.query.page ?? 1),
    Number(c.query.page_size ?? 20),
  )
})

/* ---------- 20.2 历史轨迹 ---------- */

route('GET', '/api/v1/admin/ledger/history', (c) => {
  const assetNo = String(c.query.asset_no ?? '').trim()
  if (!assetNo) fail(4000, 'asset_no 必填')
  const items = records
    .filter((r) => r.asset_no === assetNo)
    .sort((a, b) => b.shot_at.localeCompare(a.shot_at))
    .map((r) => {
      const batch = findBatch(r.batch_id, true)
      return {
        record_id: r.record_id,
        batch_id: r.batch_id,
        batch_name: batch?.batch_name ?? '',
        batch_date: batch?.batch_date ?? '',
        batch_type: batch?.batch_type ?? 'full_zone',
        room_id: r.room_id,
        room_name: r.room_name,
        status: r.status,
        is_damaged: r.is_damaged,
        photographer_name: r.photographer_name,
        photographer_role: r.photographer_role,
        shot_at: r.shot_at,
        submitted_at: r.submitted_at,
      }
    })
  return { asset_no: assetNo, total: items.length, items }
})

/* ---------- 21.1 催办文案 ---------- */

route('POST', '/api/v1/admin/reminders', (c) => {
  const b = (c.body as Record<string, unknown>) ?? {}
  const batchId = Number(b.batch_id)
  if (!batchId) fail(4000, 'batch_id 必填')
  const roomIds = Array.isArray(b.room_ids)
    ? (b.room_ids as number[]).map(Number)
    : []
  const claimerNames = Array.isArray(b.claimer_names)
    ? (b.claimer_names as string[]).map(String)
    : []
  if (roomIds.length === 0 && claimerNames.length === 0) {
    fail(4000, '请选择房间或负责人')
  }
  const set = new Set<number>(roomIds)
  if (claimerNames.length) {
    claims
      .filter(
        (x) =>
          x.batch_id === batchId &&
          x.status === 'active' &&
          claimerNames.includes(x.claimer_name),
      )
      .forEach((x) => set.add(x.room_id))
  }
  const items: ReminderItem[] = []
  const skippedRooms: ReminderSkippedRoom[] = []
  Array.from(set).forEach((rid) => {
    const room = getRoom(rid)
    if (!room) return
    const { state } = deriveRoomState(rid, batchId)
    const claim = activeClaim(batchId, rid)
    if (state === 'submitted' || state === 'submitted_recheck') {
      skippedRooms.push({ room_id: rid, room_name: room.room_name, reason: '已提交' })
      return
    }
    const text =
      state === 'unclaimed'
        ? `房间 ${room.room_name} 尚未认领，请尽快认领并完成设备清点。`
        : `${room.room_name} 房间设备清点尚未提交，请尽快完成并提交。`
    items.push({
      room_id: rid,
      room_name: room.room_name,
      room_state: state,
      claimer_name: claim?.claimer_name ?? null,
      text,
    })
  })
  return {
    batch_id: batchId,
    items,
    merged_text: items.map((i) => i.text).join('\n'),
    skipped_rooms: skippedRooms,
  }
})

/* ================= 入口 ================= */

export async function mockRequest<T>(
  method: string,
  url: string,
  opts: RequestOptions,
): Promise<T> {
  const [pathname, search = ''] = url.split('?')
  const query: Record<string, unknown> = { ...(opts.params ?? {}) }
  if (search) {
    new URLSearchParams(search).forEach((v, k) => {
      query[k] = v
    })
  }

  // 导出二进制
  if (opts.responseType === 'blob') {
    return (await delay(() => {
      const baseName = EXPORT_FILES[pathname] ?? '导出'
      const blob = new Blob([`${baseName}\n（mock 占位文件，联调后由后端生成 xlsx/zip）\n`], {
        type: 'text/csv;charset=utf-8',
      })
      return { blob, filename: `${baseName}_mock.csv` }
    })) as T
  }

  const { fields, files } = parseForm(opts.data)

  for (const [m, re, keys, handler] of routes) {
    if (m !== method) continue
    const match = re.exec(pathname)
    if (!match) continue
    const params: Record<string, string> = {}
    keys.forEach((k, i) => (params[k] = decodeURIComponent(match[i + 1])))
    const ctx: Ctx = { params, query, body: opts.data, fields, files }
    return (await delay(() => {
      // ctxQuery 仅为上方 GET current 便捷取参，改用闭包 query
      return handler(ctx)
    })) as T
  }

  // 未匹配
  return delay(() => fail(4040, `mock 未实现接口：${method} ${pathname}`) as unknown as T)
}
