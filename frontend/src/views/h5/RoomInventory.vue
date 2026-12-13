<template>
  <div class="inv">
    <van-nav-bar
      :title="roomName"
      left-text="返回"
      left-arrow
      @click-left="onBack"
      @click-right="goSubmit"
    >
      <template #right>
        <span class="inv__submit">完成提交</span>
      </template>
    </van-nav-bar>

    <!-- 顶部统计（Q-30 口径） -->
    <div class="inv__stats">
      <div class="stat"><b>{{ stats.total_count }}</b><span>总台数</span></div>
      <div class="stat" :class="{ 'stat--alert': stats.uncertain_count > 0 }">
        <b>{{ stats.uncertain_count }}</b><span>待确认</span>
      </div>
      <div class="stat" :class="{ 'stat--alert': stats.no_code_count > 0 }">
        <b>{{ stats.no_code_count }}</b><span>无码</span>
      </div>
      <div class="stat" :class="{ 'stat--alert': stats.damaged_count > 0 }">
        <b>{{ stats.damaged_count }}</b><span>损坏</span>
      </div>
      <div class="stat" :class="{ 'stat--alert': stats.duplicate_count > 0 }">
        <b>{{ stats.duplicate_count }}</b><span>重复</span>
      </div>
      <div class="stat" :class="{ 'stat--alert': stats.recheck_count > 0 }">
        <b>{{ stats.recheck_count }}</b><span>待补录</span>
      </div>
    </div>

    <div v-if="roomContext.room?.submitted_at" class="inv__submitted">
      已于 {{ formatTime(roomContext.room.submitted_at) }} 提交；当天仍可继续修改，重新提交即可。
    </div>

    <div ref="listAnchor" class="inv__scroll">
      <HostPhotoPanel
        :saved="stats.host_photos"
        @busy="hostBusy = $event"
        @uploaded="onHostUploaded"
        @deleted="onHostDeleted"
        :room-id="roomId"
        :batch-id="batchId"
        :photographer-role="identity.role ?? 'tech'"
        :photographer-name="identity.name"
        :disabled="readOnly || submitting"
      />

      <!-- 上传队列：识别中 / 失败卡片 -->
      <div v-for="q in queue" :key="q.id" :id="`upload-${q.id}`" class="queue">
        <img :src="q.url" class="queue__thumb" alt="上传照片" />
        <div class="queue__body">
          <template v-if="q.state === 'recognizing'">
            <div class="queue__status">
              <van-loading size="16px" /> 识别中…
            </div>
            <div class="queue__hint">照片已保留，请等待识别结果</div>
          </template>
          <template v-else>
            <div class="queue__status queue__status--fail">上传失败</div>
            <div class="queue__hint">{{ q.err || '网络异常，请重试' }}</div>
            <div class="queue__ops">
              <van-button size="small" type="primary" round :loading="q.retrying" @click="retryQueue(q)">
                重试
              </van-button>
              <van-button size="small" plain round @click="removeQueue(q.id)">移除</van-button>
            </div>
          </template>
        </div>
      </div>

      <!-- 已拍清单 -->
      <div v-if="loading" class="sg-empty">
        <van-loading size="24px">加载中…</van-loading>
      </div>
      <template v-else>
        <RecordCard
          v-for="r in orderedRecords"
          :key="r.record_id"
          :record="r"
          :can-edit="canEditRecord(r) && !submitting"
          :deleting="deletingRecord === r.record_id"
          @view="viewRecord(r)"
          @edit="openEdit(r)"
          @damage="openDamage(r)"
          @cancel-damage="openCancelDamage(r)"
          @delete="onDelete(r)"
        />
        <van-button v-if="loadError" block plain round @click="loadRecords">重新加载清单</van-button>
        <div v-else-if="!records.length && !queue.length" class="sg-empty">
          还没有拍摄记录，点击下方“拍标签”开始清点。
        </div>
      </template>
    </div>

    <!-- 底部固定操作条 -->
    <div class="inv__bar">
      <div v-if="labelPreparing || queue.length" class="inv__progress" role="status" aria-live="polite">
        <span v-if="labelPreparing">已收到照片，正在处理…</span>
        <button v-else-if="queue.some(q => q.state === 'failed')" type="button" @click="showFailedUpload">照片已保留 · 查看失败原因并重试</button>
        <span v-else>已收到照片，正在上传识别…</span>
      </div>
      <van-button class="inv__nocode" :disabled="readOnly || submitting" plain round icon="add-o" @click="openNoCode(false)">
        无码登记
      </van-button>
      <PhotoInput
        ref="photoInputRef"
        @compressing="labelPreparing = $event"
        class="inv__photo"
        :disabled="readOnly || submitting || queue.some(q => q.state === 'recognizing')"
        @select="onPicked"
      />
    </div>

    <!-- 黄分支确认 -->
    <YellowConfirm
      v-model:show="yellow.show"
      :initial="yellow.assetNo"
      :suspect="yellow.suspect"
      :photo="yellow.photo"
      :submitting="yellow.submitting"
      @submit="onYellowSubmit"
      @retake="onYellowRetake"
    />

    <!-- 橙分支重拍 -->
    <OrangePanel
      v-model:show="orange.show"
      :retry-count="orange.retryCount"
      :photo-url="orange.url"
      @retake="onOrangeRetake"
      @manual="openManual"
      @no-code="openNoCode(true)"
    />

    <!-- 手动输入编号 -->
    <ManualInput
      v-model:show="manual.show"
      :photo-url="orange.url"
      :retry-count="orange.retryCount"
      :submitting="manual.submitting"
      @submit="onManualSubmit"
    />

    <!-- 无码登记 -->
    <NoCodeForm
      v-model:show="noCode.show"
      :prefill-file="noCode.prefillFile"
      :submitting="noCode.submitting"
      @save="onNoCodeSave"
    />

    <!-- 损坏标记/取消 -->
    <DamageDialog
      v-model:show="damage.show"
      :mode="damage.mode"
      :submitting="damage.submitting"
      @save="onDamageSave"
      @cancel="onDamageCancel"
    />

    <!-- 编辑记录 -->
    <EditRecord
      v-model:show="edit.show"
      :record="edit.record"
      :submitting="edit.submitting"
      @save="onEditSave"
    />

    <!-- 4090 硬拦截 -->
    <HardBlockDialog v-model:show="hard.show" :existing="hard.existing" @close="hard.show = false" />

    <!-- F-11 未处理项确认（force 二次确认） -->
    <van-popup
      v-model:show="pendingDlg.show"
      round
      :close-on-click-overlay="false"
      class="pending-pop"
    >
      <div class="pending-pop__title">还有未处理项</div>
      <div class="pending-pop__tip">以下问题尚未处理，提交后将转队长在 PC 补录：</div>
      <ul class="pending-pop__list">
        <li v-if="pendingDlg.uncertain > 0">
          <span class="pending-pop__num">{{ pendingDlg.uncertain }}</span>
          待确认编号（黄）
        </li>
        <li v-if="pendingDlg.noCodeIncomplete > 0">
          <span class="pending-pop__num">{{ pendingDlg.noCodeIncomplete }}</span>
          无码待补全
        </li>
        <li v-if="pendingDlg.failedLocal > 0">
          <span class="pending-pop__num">{{ pendingDlg.failedLocal }}</span>
          识别失败（可重试/重拍）
        </li>
      </ul>
      <div class="pending-pop__ops">
        <van-button block round @click="onPendingBack">返回处理</van-button>
        <van-button
          block
          round
          type="danger"
          :loading="submitting"
          loading-text="提交中…"
          @click="doSubmit(true)"
        >
          仍要提交
        </van-button>
      </div>
    </van-popup>
  </div>
</template>

<script setup lang="ts">
/**
 * F-05~F-09 房间清点核心页：
 * 拍照/相册 → 本地压缩 → 上传识别（识别中/失败重试）→ 绿黄橙灰四分支
 * 本房间清单（统计、红色置顶、查看大图、改编号/类型/名称、损坏正交、误拍软删）。
 */
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast, showConfirmDialog, showImagePreview } from 'vant'
import { useIdentityStore } from '@/stores/identity'
import { useCurrentBatchStore } from '@/stores/currentBatch'
import { useRoomContextStore } from '@/stores/roomContext'
import { ApiError } from '@/api/http'
import { ErrorCode } from '@/api/types'
import {
  uploadRecognition,
  createManualRecord,
  createNoCodeRecord,
  confirmYellowRecord,
} from '@/api/recognition'
import {
  getRoomRecords,
  updateRecord,
  markDamage,
  cancelDamage,
  softDeleteRecord,
} from '@/api/records'
import { getPending, submitRoom } from '@/api/submit'
import type {
  DeviceRecord,
  HostPhoto,
  ExistingRecord,
  HardBlockData,
  RoomRecordsData,
  UploadResult,
} from '@/api/types'
import { formatTime, localDate, photoUrl } from '@/utils/format'
import { newPhotoRequestId, toLocalUrl } from '@/utils/compress'
import type { NoCodePayload } from '@/components/h5/NoCodeForm.vue'
import type { EditPayload } from '@/components/h5/EditRecord.vue'
import PhotoInput from '@/components/h5/PhotoInput.vue'
import HostPhotoPanel from '@/components/h5/HostPhotoPanel.vue'
import RecordCard from '@/components/h5/RecordCard.vue'
import YellowConfirm from '@/components/h5/YellowConfirm.vue'
import OrangePanel from '@/components/h5/OrangePanel.vue'
import ManualInput from '@/components/h5/ManualInput.vue'
import NoCodeForm from '@/components/h5/NoCodeForm.vue'
import DamageDialog from '@/components/h5/DamageDialog.vue'
import EditRecord from '@/components/h5/EditRecord.vue'
import HardBlockDialog from '@/components/h5/HardBlockDialog.vue'

const route = useRoute()
const router = useRouter()
const identity = useIdentityStore()
const batchStore = useCurrentBatchStore()
const roomContext = useRoomContextStore()

const hostBusy = ref(false)
const labelPreparing = ref(false)
const photoInputRef = ref<InstanceType<typeof PhotoInput> | null>(null)

const roomId = computed(() => {
  const q = Number(route.query.room_id)
  if (!Number.isNaN(q) && q > 0) return q
  return roomContext.room?.room_id ?? 0
})
const batchId = computed<number | undefined>(() => {
  // 店长：无 batch_id（daily 后端解析）
  if (identity.role === 'store_manager') return stats.batch_id ?? undefined
  const q = route.query.batch_id
  if (q !== undefined && q !== null && q !== '') return Number(q)
  return roomContext.room?.batch_id ?? undefined
})
const roomName = computed(
  () =>
    stats.room_name ||
    roomContext.room?.room_name ||
    `房间 ${roomId.value}`,
)

/** 只读：技术人员所在批次已结束 */
const readOnly = computed(() => identity.role === 'tech' && batchStore.isClosed)

const loading = ref(true)
const records = ref<DeviceRecord[]>([])
const stats = reactive<RoomRecordsData>({
  room_id: 0,
  batch_id: null,
  room_name: '',
  room_type: 'live_room',
  total_count: 0,
  uncertain_count: 0,
  no_code_count: 0,
  damaged_count: 0,
  duplicate_count: 0,
  recheck_count: 0,
  submitted_at: null,
  items: [],
})

/* ---------------- 上传队列（识别中/失败，无离线队列，仅手动重试） ---------------- */
interface QueueItem {
  id: number
  file: File
  url: string
  state: 'recognizing' | 'failed'
  err: string
  retrying: boolean
}
let queueSeq = 1
const queue = ref<QueueItem[]>([])

function onPicked(file: File) {
  // 用 reactive 包装，使异步回调里对 q.state 的直接修改能触发视图更新
  // （直接 mutate push 进 ref 的原始对象不会触发响应式，会导致失败卡片停留在“识别中”）。
  const item: QueueItem = reactive({
    id: queueSeq++,
    file,
    url: toLocalUrl(file),
    state: 'recognizing',
    err: '',
    retrying: false,
  })
  queue.value.push(item)
  void runUpload(item)
}

function showFailedUpload() {
  const failed = queue.value.find(item => item.state === 'failed')
  if (failed) document.getElementById(`upload-${failed.id}`)?.scrollIntoView({ block: 'center' })
}

function retryQueue(q: QueueItem) {
  if (q.state !== 'failed') return
  q.state = 'recognizing'
  q.err = ''
  q.retrying = true
  void runUpload(q)
}

function removeQueue(id: number) {
  const idx = queue.value.findIndex((x) => x.id === id)
  if (idx >= 0) {
    URL.revokeObjectURL(queue.value[idx].url)
    queue.value.splice(idx, 1)
  }
}

/** 上传识别公共参数 */
function baseParams() {
  return {
    room_id: roomId.value,
    photographer_role: identity.role as 'tech' | 'store_manager',
    photographer_name: identity.name,
    batch_id: batchId.value,
  }
}

async function runUpload(q: QueueItem) {
  try {
    const res = await uploadRecognition({ file: q.file, ...baseParams() })
    removeQueue(q.id)
    await handleUploadResult(res, q.file)
  } catch (e) {
    handleUploadError(e, q)
  }
}

/** 处理识别结果（绿/黄/橙），供上传与手动输入复用 */
async function handleUploadResult(res: UploadResult, lastFile: File) {
  const branch = res.branch
  if (branch === 'green') {
    resetOrange()
    if (!res.duplicate && !res.cross_batch_warning) showToast('标签已识别，设备已登记')
    await loadRecords()
    handleDuplicate(res)
  } else if (branch === 'yellow' && res.record) {
    resetOrange()
    yellow.show = true
    yellow.record = res.record
    yellow.assetNo = res.recognition.asset_no
    yellow.suspect = res.recognition.suspect_positions ?? []
    yellow.photo = res.record.tag_photo_url || toLocalUrl(lastFile)
    await loadRecords()
  } else if (branch === 'orange') {
    // 橙分支不建记录；retryCount 仅统计“重拍失败”次数：
    // 首次识别失败是初始尝试（不计重拍），之后每次橙失败对应一次重拍。
    if (orange.lastFile) orange.retryCount += 1
    orange.lastFile = lastFile
    if (orange.url) URL.revokeObjectURL(orange.url)
    orange.url = toLocalUrl(lastFile)
    orange.show = true
  }
}

/** 绿/手动后的跨房间/跨批次提示 */
function handleDuplicate(res: UploadResult) {
  const dup = res.duplicate
  if (dup?.level === 'cross_room') {
    showConfirmDialog({
      title: '跨房间重复编码',
      message: `编号 ${res.recognition.asset_no} 与 ${dup.ref_room_name} 房间重复，已记为异常。`,
      confirmButtonText: '知道了',
      showCancelButton: false,
    }).catch(() => {})
  } else if (dup?.level === 'cross_batch' || res.cross_batch_warning) {
    showToast(`编号 ${res.recognition.asset_no} 在其他批次已出现`)
  }
}

/** 上传失败归一：识别超时/引擎预热/5xx 进入失败卡片，其余按错误码提示 */
function handleUploadError(e: unknown, q: QueueItem) {
  q.retrying = false
  if (e instanceof ApiError) {
    if (e.code === ErrorCode.HARD_DUPLICATE) {
      removeQueue(q.id)
      showHardBlock(e.data as HardBlockData)
      return
    }
    if (
      e.code === ErrorCode.RECOGNIZE_TIMEOUT ||
      e.code === ErrorCode.ENGINE_WARMUP ||
      e.code === ErrorCode.SERVER_ERROR ||
      e.code === ErrorCode.FILE_TOO_LARGE ||
      e.code === ErrorCode.UNSUPPORTED_MEDIA ||
      e.httpStatus === 0
    ) {
      q.state = 'failed'
      q.err = e.message
      return
    }
  }
  // 网络/超时等：失败卡片保留照片
  q.state = 'failed'
  q.err = e instanceof ApiError ? e.message : '网络异常，请重试'
}

/* ---------------- 黄分支 ---------------- */
const yellow = reactive({
  show: false,
  record: null as DeviceRecord | null,
  assetNo: '',
  suspect: [] as number[],
  photo: '',
  submitting: false,
})

async function onYellowSubmit(assetNo: string) {
  if (!yellow.record || yellow.submitting) return
  yellow.submitting = true
  try {
    const rec = await confirmYellowRecord(yellow.record.record_id, {
      asset_no: assetNo,
      photographer_name: identity.name,
    })
    yellow.show = false
    if (rec.status === 'duplicate_code') {
      showConfirmDialog({
        title: '跨房间重复编码',
        message: `编号 ${rec.asset_no} 与 ${rec.duplicate_ref_room ?? '其他房间'} 重复，已记为异常。`,
        confirmButtonText: '知道了',
        showCancelButton: false,
      }).catch(() => {})
    }
    await loadRecords()
  } catch (e) {
    if (e instanceof ApiError && e.code === ErrorCode.HARD_DUPLICATE) {
      // 草稿保留 uncertain，用户可继续改
      showHardBlock(e.data as HardBlockData)
    } else if (e instanceof ApiError && e.code === ErrorCode.STATE_NOT_ALLOWED) {
      showToast(e.message || '该记录已处理，无法再确认')
    } else if (e instanceof ApiError) {
      showToast(e.message)
    }
  } finally {
    yellow.submitting = false
  }
}

function onYellowRetake() {
  yellow.show = false
  // 转重拍（橙）：uncertain 草稿保留
  photoInputRef.value?.triggerCamera()
}

/* ---------------- 橙分支（本地计数） ---------------- */
/** 手动输入门槛：与 OrangePanel 同一阈值（v0.3.1 由 3 降为 1，契约 8.2） */
const ORANGE_MANUAL_THRESHOLD = 1

const orange = reactive({
  show: false,
  retryCount: 0,
  lastFile: null as File | null,
  url: '',
})

function resetOrange() {
  orange.show = false
  orange.retryCount = 0
  orange.lastFile = null
  if (orange.url) URL.revokeObjectURL(orange.url)
  orange.url = ''
}

function onOrangeRetake() {
  orange.show = false
  photoInputRef.value?.triggerCamera()
}

/* ---------------- 手动输入编号（重拍达阈值后） ---------------- */
const manual = reactive({ show: false, submitting: false })

function openManual() {
  if (orange.retryCount < ORANGE_MANUAL_THRESHOLD) {
    showToast(`请先重拍 ${ORANGE_MANUAL_THRESHOLD} 次后再手动输入`)
    return
  }
  orange.show = false
  manual.show = true
}

async function onManualSubmit(assetNo: string) {
  if (!orange.lastFile) {
    showToast('缺少标签照片，请重新拍摄')
    return
  }
  manual.submitting = true
  try {
    const res = await createManualRecord({
      file: orange.lastFile,
      ...baseParams(),
      asset_no: assetNo,
      retry_count: orange.retryCount,
    })
    manual.show = false
    resetOrange()
    await loadRecords()
    handleDuplicate(res)
  } catch (e) {
    if (e instanceof ApiError && e.code === ErrorCode.HARD_DUPLICATE) {
      manual.show = false
      showHardBlock(e.data as HardBlockData)
    } else if (e instanceof ApiError) {
      showToast(e.message)
    }
  } finally {
    manual.submitting = false
  }
}

/* ---------------- 无码登记（灰） ---------------- */
const noCode = reactive({
  requestId: '',
  show: false,
  prefillFile: null as File | null,
  submitting: false,
})

function openNoCode(fromOrange = false) {
  if (fromOrange) {
    orange.show = false
    noCode.prefillFile = orange.lastFile
  } else {
    noCode.prefillFile = null
  }
  noCode.requestId = newPhotoRequestId()
  noCode.show = true
}

async function onNoCodeSave(p: NoCodePayload) {
  if (noCode.submitting) return
  noCode.submitting = true
  try {
    await createNoCodeRecord({
      file: p.deviceFile,
      request_id: noCode.requestId,
      ...baseParams(),
      asset_type: p.asset_type,
      asset_name: p.asset_name,
      brand: p.brand,
      sku: p.sku,
      is_damaged: p.is_damaged,
      damage_desc: p.damage_desc,
      damage_files: p.damage_files,
    })
    noCode.show = false
    resetOrange()
    showToast('无码记录已保存')
    await loadRecords()
  } catch (e) {
    if (e instanceof ApiError) {
      showToast(e.message || '保存失败，请检查必填项')
    }
  } finally {
    noCode.submitting = false
  }
}

/* ---------------- 4090 硬拦截弹窗 ---------------- */
const hard = reactive({ show: false, existing: null as ExistingRecord | null })
function showHardBlock(data: unknown) {
  const d = data as HardBlockData | null
  if (d?.existing) {
    hard.existing = d.existing
    hard.show = true
  }
}

/* ---------------- 损坏标记/取消（8.7，正交） ---------------- */
const damage = reactive({
  show: false,
  mode: 'mark' as 'mark' | 'cancel',
  record: null as DeviceRecord | null,
  submitting: false,
})

function openDamage(r: DeviceRecord) {
  damage.mode = 'mark'
  damage.record = r
  damage.show = true
}
function openCancelDamage(r: DeviceRecord) {
  damage.mode = 'cancel'
  damage.record = r
  damage.show = true
}

async function onDamageSave(desc: string, files: Array<File | Blob>) {
  if (!damage.record) return
  damage.submitting = true
  try {
    await markDamage(damage.record.record_id, {
      damage_desc: desc,
      files,
      operator_name: identity.name,
    })
    damage.show = false
    showToast('已标记损坏')
    await loadRecords()
  } catch (e) {
    if (e instanceof ApiError) showToast(e.message)
  } finally {
    damage.submitting = false
  }
}

async function onDamageCancel() {
  if (!damage.record) return
  damage.submitting = true
  try {
    await cancelDamage(damage.record.record_id, identity.name)
    damage.show = false
    showToast('已取消损坏标记')
    await loadRecords()
  } catch (e) {
    if (e instanceof ApiError) showToast(e.message)
  } finally {
    damage.submitting = false
  }
}

/* ---------------- 编辑记录（8.6） ---------------- */
const edit = reactive({
  show: false,
  record: null as DeviceRecord | null,
  submitting: false,
})

function openEdit(r: DeviceRecord) {
  edit.record = r
  edit.show = true
}

async function onEditSave(payload: EditPayload) {
  if (!edit.record) return
  if (Object.keys(payload).length === 0) {
    edit.show = false
    return
  }
  edit.submitting = true
  try {
    const rec = await updateRecord(edit.record.record_id, {
      operator_name: identity.name,
      ...payload,
    })
    edit.show = false
    if (rec.status === 'duplicate_code') {
      showConfirmDialog({
        title: '跨房间重复编码',
        message: `编号 ${rec.asset_no} 与 ${rec.duplicate_ref_room ?? '其他房间'} 重复，已记为异常。`,
        confirmButtonText: '知道了',
        showCancelButton: false,
      }).catch(() => {})
    }
    await loadRecords()
  } catch (e) {
    if (e instanceof ApiError && e.code === ErrorCode.HARD_DUPLICATE) {
      edit.show = false
      showHardBlock(e.data as HardBlockData)
    } else if (e instanceof ApiError) {
      showToast(e.message)
    }
  } finally {
    edit.submitting = false
  }
}

/* ---------------- 误拍软删除（8.8） ---------------- */
const deletingRecord = ref<number | null>(null)
async function onDelete(r: DeviceRecord) {
  if (deletingRecord.value !== null || submitting.value) return
  try {
    await showConfirmDialog({
      title: '删除误拍记录',
      message: `${r.asset_name || r.asset_no || '该设备'} · ${formatTime(r.shot_at)}。删除后，清单和新导出的表格都会移除这条记录。`,
      confirmButtonText: '删除',
      confirmButtonColor: '#ee0a24',
    })
  } catch {
    return
  }
  try {
    deletingRecord.value = r.record_id
    await softDeleteRecord(r.record_id, identity.name)
    records.value = records.value.filter(item => item.record_id !== r.record_id)
    showToast('已删除')
    await loadRecords()
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.code === ErrorCode.STATE_NOT_ALLOWED || e.code === ErrorCode.FORBIDDEN) {
        showToast(e.message || '该记录已提交或非本人所拍，无法在手机端删除，请联系队长在后台处理')
      } else {
        showToast(e.message)
      }
    } else {
      showToast('删除失败，请重试')
    }
  } finally {
    deletingRecord.value = null
  }
}

/* ---------------- 查看大图 ---------------- */
function viewRecord(r: DeviceRecord) {
  const imgs = [r.tag_photo_url]
    .filter(Boolean)
    .concat(r.damage_photo_urls ?? [])
    .map((u) => photoUrl(u))
  if (imgs.length) showImagePreview(imgs)
}

/* ---------------- 权限：当天本人可改（Q-12），隔天只读 ---------------- */
function canEditRecord(r: DeviceRecord): boolean {
  if (readOnly.value) return false
  if (r.photographer_name !== identity.name) return false
  return formatTime(r.shot_at, 'date') === localDate()
}

/* ---------------- 清单加载 ---------------- */
function onHostUploaded(item: HostPhoto) {
  stats.host_photos = [...(stats.host_photos ?? []), item]
  void loadRecords()
}
function onHostDeleted(id: number) {
  stats.host_photos = (stats.host_photos ?? []).filter(p => p.host_photo_id !== id)
  void loadRecords()
}
let latestLoad = 0
const loaded = ref(false)
const loadError = ref(false)
async function loadRecords() {
  const request = ++latestLoad
  loading.value = !loaded.value
  loadError.value = false
  try {
    const data = await getRoomRecords(roomId.value, batchId.value)
    if (request !== latestLoad) return
    loaded.value = true
    Object.assign(stats, data)
    records.value = data.items
    if (data.submitted_at) roomContext.setSubmitted(data.submitted_at)
  } catch (e) {
    if (request !== latestLoad) return
    loadError.value = true
    showToast(e instanceof ApiError ? e.message : '清单刷新失败，请重试')
  } finally {
    if (request === latestLoad) loading.value = false
  }
}

/**
 * 清单排序（F-09 / Q-30）：
 * 待确认(uncertain) 置顶，随后无码、损坏、重复、待补录等异常项，
 * 其余正常记录按拍照时间倒序；异常组内同样按拍照时间倒序。
 */
function recordPriority(r: DeviceRecord): number {
  if (r.status === 'uncertain') return 0
  if (r.status === 'no_code') return 1
  if (r.is_damaged === 1) return 2
  if (r.status === 'duplicate_code') return 3
  if (r.need_recheck === 1) return 4
  return 5
}
const orderedRecords = computed(() =>
  [...records.value]
    .sort((a, b) => {
      const pa = recordPriority(a)
      const pb = recordPriority(b)
      if (pa !== pb) return pa - pb
      return (b.shot_at || '').localeCompare(a.shot_at || '')
    }),
)

onMounted(loadRecords)

/* ---------------- 离开拦截（F-09 step5） ---------------- */
function onBack() {
  if (deletingRecord.value !== null || hostBusy.value || labelPreparing.value || queue.value.some(q => q.state === 'recognizing')) {
    showToast('请等照片保存完成；上传失败时可重试或移除')
    return
  }
  const failed = queue.value.filter((q) => q.state === 'failed').length
  const pending = stats.uncertain_count + failed
  if (pending > 0) {
    showConfirmDialog({
      title: '还有未处理项',
      message: `还有 ${pending} 项未处理（待确认 ${stats.uncertain_count}、上传失败 ${failed}），确定离开吗？`,
      confirmButtonText: '仍要离开',
      cancelButtonText: '继续处理',
    })
      .then(() => router.back())
      .catch(() => {})
    return
  }
  router.back()
}

/* ---------------- 完成提交（F-10/F-11） ---------------- */

/** 提交中：锁定“完成提交”按钮，避免重复提交 */
const submitting = ref(false)

/** F-11 未处理项弹窗：服务端待确认/无码待补全 + 前端本地识别失败（失败卡片） */
const pendingDlg = reactive({
  show: false,
  uncertain: 0,
  noCodeIncomplete: 0,
  /** 本地橙分支/上传失败片（服务端无记录，仅前端补充） */
  failedLocal: 0,
})

/** 清单列表锚点，“返回处理”时滚动到置顶异常项 */
const listAnchor = ref<HTMLElement | null>(null)

function goMessages(exportPath?: string) {
  router.push({
    path: '/messages',
    query: {
      ...(exportPath ? { submitted_batch: String(stats.batch_id ?? batchId.value) } : {}),
      room_id: String(roomId.value),
      ...(batchId.value ? { batch_id: String(batchId.value) } : {}),
    },
  })
}

/** 真正提交（force=false 首次；force=true 为“仍要提交”） */
async function doSubmit(force: boolean) {
  const role = identity.role
  if (!role) return
  submitting.value = true
  try {
    const res = await submitRoom(roomId.value, {
      ...(batchId.value ? { batch_id: batchId.value } : {}),
      photographer_role: role,
      photographer_name: identity.name,
      force,
    })
    roomContext.setSubmitted(res.submitted_at)
    pendingDlg.show = false
    showToast('已提交')
    goMessages(res.export_path)
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.code === ErrorCode.NEED_CONFIRM) {
        // 提交瞬间仍有未处理项（与 pending 检查存在竞态）：弹出 F-11
        const d = (e.data ?? {}) as { uncertain_count?: number; no_code_incomplete_count?: number }
        pendingDlg.uncertain = d.uncertain_count ?? 0
        pendingDlg.noCodeIncomplete = d.no_code_incomplete_count ?? 0
        pendingDlg.failedLocal = queue.value.filter((q) => q.state === 'failed').length
        pendingDlg.show = true
        return
      }
      // 隔天只读 / 无权限 / 批次已结束：给出明确文案，不允许提交
      if (
        e.code === ErrorCode.STATE_NOT_ALLOWED ||
        e.code === ErrorCode.FORBIDDEN ||
        e.code === ErrorCode.BATCH_CLOSED
      ) {
        pendingDlg.show = false
        showToast(e.message)
        return
      }
      showToast(e.message)
    }
  } finally {
    submitting.value = false
  }
}

/** 点击“完成提交”：先查未处理项（9.1），再决定是否弹 F-11 */
async function goSubmit() {
  if (readOnly.value) {
    showToast('当前批次已结束，仅可查看')
    return
  }
  if (deletingRecord.value !== null || hostBusy.value || labelPreparing.value || noCode.submitting || queue.value.length) {
    showToast('请等待照片保存，失败的照片请先重试或移除')
    return
  }
  if (submitting.value) return
  submitting.value = true
  try {
    const p = await getPending(roomId.value, {
      ...(batchId.value ? { batch_id: batchId.value } : {}),
      operator_name: identity.name,
    })
    // 本地识别失败片：失败卡片中未重试成功、未移除的张数
    const failedLocal = queue.value.filter((q) => q.state === 'failed').length
    const hasPending =
      p.uncertain_count > 0 || p.no_code_incomplete_count > 0 || failedLocal > 0
    if (hasPending) {
      pendingDlg.uncertain = p.uncertain_count
      pendingDlg.noCodeIncomplete = p.no_code_incomplete_count
      pendingDlg.failedLocal = failedLocal
      pendingDlg.show = true
      return
    }
    await doSubmit(false)
  } catch (e) {
    if (e instanceof ApiError) showToast(e.message)
  } finally {
    submitting.value = false
  }
}

/** F-11 “返回处理”：关闭弹窗并定位到置顶异常项 */
function onPendingBack() {
  pendingDlg.show = false
  nextTick(() => {
    listAnchor.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    window.scrollTo({ top: 0, behavior: 'smooth' })
  })
}
</script>

<style scoped lang="scss">
.inv {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  padding-bottom: 120px;

  &__submit {
    color: var(--sg-primary);
    font-size: 14px;
    font-weight: 600;
  }

  &__stats {
    display: flex;
    background: #fff;
    border-bottom: 1px solid #f2f3f5;
    padding: 14px 4px;
    font-variant-numeric: tabular-nums;
  }

  .stat {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    b {
      font-size: 18px;
      font-weight: 700;
    }
    span {
      font-size: 11px;
      color: var(--sg-text-2);
      margin-top: 2px;
    }
    &--alert b {
      color: var(--sg-danger);
    }
  }

  &__submitted {
    background: rgba(7, 193, 96, 0.1);
    color: #07c160;
    font-size: 12px;
    padding: 8px 14px;
  }

  &__scroll {
    flex: 1;
    padding: 12px;
  }

  &__bar {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    background: #fff;
    border-top: 1px solid #f2f3f5;
    padding: 10px 12px calc(10px + env(safe-area-inset-bottom));
    display: flex;
    align-items: center;
    gap: 10px;
  }

  &__progress {
    position: absolute;
    bottom: 100%; left: 0; right: 0;
    text-align: center; padding: 8px;
    background: #edf5ff; color: #184a78; font-size: 14px;
    button { border: 0; background: transparent; color: inherit; font: inherit; text-decoration: underline; }
  }

  &__nocode {
    flex-shrink: 0;
    height: 52px;
    color: var(--sg-primary);
    border-color: #b8d3ed;
  }

  &__photo {
    flex: 1;
  }
}

.queue {
  display: flex;
  gap: 10px;
  background: #fff;
  border: 1px dashed #ff9700;
  border-radius: 10px;
  padding: 10px;
  margin-bottom: 10px;

  &__thumb {
    width: 72px;
    height: 72px;
    border-radius: 8px;
    object-fit: cover;
    background: #f7f8fa;
  }

  &__body {
    flex: 1;
  }

  &__status {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 15px;
    font-weight: 600;
    &--fail {
      color: var(--sg-danger);
    }
  }

  &__hint {
    font-size: 12px;
    color: var(--sg-text-2);
    margin: 4px 0 8px;
  }

  &__ops {
    display: flex;
    gap: 8px;
  }
}

/* F-11 未处理项弹窗 */
.pending-pop {
  width: 86%;
  max-width: 360px;
  padding: 20px 18px 18px;
  box-sizing: border-box;

  &__title {
    font-size: 17px;
    font-weight: 700;
    text-align: center;
    margin-bottom: 8px;
  }

  &__tip {
    font-size: 13px;
    color: #646566;
    text-align: center;
    margin-bottom: 14px;
  }

  &__list {
    margin: 0 0 18px;
    padding: 0;
    list-style: none;

    li {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 15px;
      padding: 10px 12px;
      background: #fff7e8;
      border-radius: 8px;
      margin-bottom: 8px;
    }
  }

  &__num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 22px;
    height: 22px;
    padding: 0 6px;
    border-radius: 11px;
    background: var(--sg-danger);
    color: #fff;
    font-size: 13px;
    font-weight: 700;
  }

  &__ops {
    display: flex;
    gap: 10px;

    .van-button {
      flex: 1;
    }
  }
}
</style>
