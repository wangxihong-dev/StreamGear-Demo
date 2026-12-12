<template>
  <div class="page room-detail">
    <div class="page__header">
      <div class="room-detail__heading">
        <el-button link @click="goBack">
          <el-icon><arrow-left /></el-icon> 返回
        </el-button>
        <h2 class="page__title">
          {{ detail?.room.room_name ?? '房间详情' }}
        </h2>
      </div>
      <el-button type="primary" :disabled="!detail?.batch_id" @click="openCreate">
        <el-icon><plus /></el-icon> 新增设备
      </el-button>
    </div>

    <template v-if="detail">
      <!-- 顶部信息卡 -->
      <el-card v-loading="loading" class="room-detail__card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>房间信息</span>
            <el-select
              v-model="selectedBatch"
              style="width: 250px"
              :loading="batchLoading"
              @change="onBatchChange"
            >
              <el-option
                v-for="b in batchOptions"
                :key="b.batch_id"
                :label="b.batch_name"
                :value="b.batch_id"
              />
            </el-select>
          </div>
        </template>
        <el-descriptions :column="3" border>
          <el-descriptions-item label="房间名称">
            {{ detail.room.room_name }}
          </el-descriptions-item>
          <el-descriptions-item label="房间类型">
            {{ ROOM_TYPE_LABEL[detail.room.room_type] }}
          </el-descriptions-item>
          <el-descriptions-item label="楼层">
            {{ floorLabel(detail.room.floor) }}
          </el-descriptions-item>
          <el-descriptions-item label="房间编号">
            {{ detail.room.room_no ?? '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="归属店长">
            {{ detail.room.owner_store_manager ?? '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="当前批次">
            {{ detail.batch?.batch_name ?? '无批次' }}
          </el-descriptions-item>
          <el-descriptions-item label="当前认领">
            <span v-if="detail.claim">
              {{ detail.claim.claimer_name }}
            </span>
            <span v-else>无</span>
          </el-descriptions-item>
          <el-descriptions-item label="认领时间">
            {{ formatTime(detail.claim?.claimed_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="房间状态">
            <el-tag :type="stateTagType(detail.room_state)" size="small">
              {{ ROOM_STATE_LABEL[detail.room_state] }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="提交时间">
            {{ formatTime(detail.submitted_at) }}
          </el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- 异常汇总 -->
      <el-card class="room-detail__card" shadow="never">
        <template #header><span>异常汇总</span></template>
        <div class="summary">
          <div class="summary__item">
            <div class="summary__num">{{ detail.summary.total_count }}</div>
            <div class="summary__label">总数</div>
          </div>
          <div class="summary__item summary--warn">
            <div class="summary__num">{{ detail.summary.uncertain_count }}</div>
            <div class="summary__label">待确认</div>
          </div>
          <div class="summary__item">
            <div class="summary__num">{{ detail.summary.no_code_count }}</div>
            <div class="summary__label">无码</div>
          </div>
          <div class="summary__item summary--danger">
            <div class="summary__num">{{ detail.summary.damaged_count }}</div>
            <div class="summary__label">损坏</div>
          </div>
          <div class="summary__item">
            <div class="summary__num">{{ detail.summary.duplicate_count }}</div>
            <div class="summary__label">重复</div>
          </div>
          <div class="summary__item">
            <div class="summary__num">{{ detail.summary.recheck_count }}</div>
            <div class="summary__label">待补录</div>
          </div>
        </div>
      </el-card>

      <!-- 设备明细 -->
      <el-card class="room-detail__card" shadow="never">
        <template #header><span>设备明细</span></template>
        <el-table
          :data="detail.items"
          v-loading="loading"
          row-key="record_id"
          :row-class-name="rowClass"
        >
          <el-table-column label="照片" width="80">
            <template #default="{ row }">
              <el-image
                v-if="row.tag_thumb_url || row.tag_photo_url"
                :src="photoUrl(row.tag_thumb_url || row.tag_photo_url)"
                fit="cover"
                class="row-photo"
                :preview-src-list="photosOf(row as DeviceRecord)"
                preview-teleported
              />
              <span v-else class="row-photo--none">—</span>
            </template>
          </el-table-column>
          <el-table-column label="编号" width="130">
            <template #default="{ row }">
              {{ row.asset_no ?? '—' }}
            </template>
          </el-table-column>
          <el-table-column label="类型" prop="asset_type" width="120" />
          <el-table-column label="名称" prop="asset_name" min-width="160" show-overflow-tooltip />
          <el-table-column label="品牌" width="100">
            <template #default="{ row }">
              {{ row.brand ?? '—' }}
            </template>
          </el-table-column>
          <el-table-column label="SKU" width="110">
            <template #default="{ row }">
              {{ row.sku ?? '—' }}
            </template>
          </el-table-column>
          <el-table-column label="状态" width="120">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)" size="small">
                {{ RECORD_STATUS_LABEL[row.status as RecordStatus] }}
              </el-tag>
              <el-tag
                v-if="row.is_damaged === 1"
                type="danger"
                size="small"
                class="row-dmg"
              >
                损坏
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="拍照人" prop="photographer_name" width="90" />
          <el-table-column label="拍照时间" width="160">
            <template #default="{ row }">
              {{ formatTime(row.shot_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="250" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openEdit(row as DeviceRecord)">
                编辑补全
              </el-button>
              <el-button
                v-if="row.status === 'duplicate_code'"
                link
                type="warning"
                size="small"
                @click="openDup(row as DeviceRecord)"
              >
                重复处理
              </el-button>
              <el-button link type="danger" size="small" @click="onDelete(row as DeviceRecord)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination
          class="room-detail__pagination"
          background
          layout="total, prev, pager, next"
          :current-page="detail.page"
          :page-size="detail.page_size"
          :total="detail.total"
          @current-change="onPageChange"
        />
      </el-card>
    </template>

    <el-empty v-else-if="!loading" description="房间不存在" />

    <!-- 弹窗 -->
    <AdminRecordCreateDialog
      v-model="createVisible"
      :room-id="roomId"
      :batch-id="detail?.batch_id ?? null"
      @saved="reload"
    />
    <AdminRecordEditDialog
      v-model="editVisible"
      :record="activeRecord"
      @saved="reload"
    />
    <DupHandleDialog
      v-model="dupVisible"
      :record="activeRecord"
      @saved="reload"
    />
  </div>
</template>

<script setup lang="ts">
/**
 * F-18 房间详情（api-contract 17.1）：
 * 信息卡（房间/批次/认领/状态/提交）、批次切换、异常汇总、设备明细分页（异常置顶）；
 * 新增设备（18.1）、编辑补全（18.2）、删除（8.8）、重复处理（18.3）；
 * 保存/处理后重查本页（计数、看板由后端实时派生）。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Plus } from '@element-plus/icons-vue'
import { getRoomDetail } from '@/api/roomDetail'
import { listBatches } from '@/api/batches'
import { softDeleteRecord } from '@/api/records'
import {
  RECORD_STATUS_LABEL,
  ROOM_STATE_LABEL,
  ROOM_TYPE_LABEL,
  floorLabel,
  formatTime,
  photoUrl,
} from '@/utils/format'
import type {
  Batch,
  DeviceRecord,
  RecordStatus,
  RoomDetail,
  RoomState,
} from '@/api/types'
import AdminRecordCreateDialog from '@/components/admin/AdminRecordCreateDialog.vue'
import AdminRecordEditDialog from '@/components/admin/AdminRecordEditDialog.vue'
import DupHandleDialog from '@/components/admin/DupHandleDialog.vue'

const route = useRoute()
const router = useRouter()

const roomId = computed(() => Number(route.params.id))
const loading = ref(false)
const detail = ref<RoomDetail | null>(null)

// 批次切换
const batchLoading = ref(false)
const batchOptions = ref<Batch[]>([])
const selectedBatch = ref<number | null>(null)

// 弹窗
const createVisible = ref(false)
const editVisible = ref(false)
const dupVisible = ref(false)
const activeRecord = ref<DeviceRecord | null>(null)
// 待办跳转定位：弹窗关闭后回到正常分页
const locateConsumed = ref(false)

async function loadBatchOptions() {
  batchLoading.value = true
  try {
    const res = await listBatches({ page: 1, page_size: 100 })
    batchOptions.value = res.items
  } finally {
    batchLoading.value = false
  }
}

async function load() {
  loading.value = true
  try {
    const batchId =
      route.query.batch_id !== undefined
        ? Number(route.query.batch_id)
        : undefined
    // 定位记录时一次性拉取较多条目以便找到目标；否则正常分页
    const locateId =
      route.query.record_id !== undefined && route.query.record_id !== ''
        ? Number(route.query.record_id)
        : null
    const page = locateId ? 1 : Number(route.query.page ?? 1)
    detail.value = await getRoomDetail(roomId.value, {
      batch_id: batchId,
      page,
      // 后端 page_size 上限 100（契约）；定位时一次拉满以找到目标记录
      page_size: locateId ? 100 : 20,
    })
    selectedBatch.value = detail.value.batch_id
    if (locateId) {
      const action = route.query.action
      const rec = detail.value.items.find((r) => r.record_id === locateId)
      if (rec) {
        activeRecord.value = rec
        locateConsumed.value = true
        // 清理定位 query，关闭弹窗后回到正常分页（用命名路由，避免 base 路径解析问题）
        await router.replace({
          name: 'RoomDetail',
          params: { id: String(roomId.value) },
          query: batchId ? { batch_id: String(batchId) } : {},
        })
        if (action === 'dup') dupVisible.value = true
        else if (action === 'edit') editVisible.value = true
      }
    }
  } finally {
    loading.value = false
  }
}

/** 切换批次：更新 URL 并重新加载（命名路由） */
async function onBatchChange(id: number | string | boolean) {
  const batchId = Number(id)
  await router.replace({
    name: 'RoomDetail',
    params: { id: String(roomId.value) },
    query: { batch_id: String(batchId) },
  })
  load()
}

function onPageChange(p: number) {
  router.replace({
    name: 'RoomDetail',
    params: { id: String(roomId.value) },
    query: {
      ...(detail.value?.batch_id
        ? { batch_id: String(detail.value.batch_id) }
        : {}),
      page: String(p),
    },
  })
  load()
}

/* ---------------- 标签样式 ---------------- */

function statusTagType(s: RecordStatus) {
  if (s === 'uncertain') return 'warning'
  if (s === 'duplicate_code') return 'danger'
  if (s === 'no_code') return 'info'
  return 'success'
}
function stateTagType(s: RoomState) {
  if (s === 'unclaimed') return 'info'
  if (s === 'claimed') return 'warning'
  if (s === 'submitted_recheck') return 'warning'
  return 'success'
}

/** 异常行高亮；并对 query.record_id 定位的记录加高亮 */
function rowClass({ row }: { row: DeviceRecord }) {
  const classes: string[] = []
  if (
    row.status === 'uncertain' ||
    row.status === 'no_code' ||
    row.status === 'duplicate_code' ||
    row.is_damaged === 1
  ) {
    classes.push('row--abnormal')
  }
  if (route.query.record_id && row.record_id === Number(route.query.record_id)) {
    classes.push('row--locate')
  }
  return classes.join(' ')
}

/* ---------------- 照片预览 ---------------- */

/** 该记录全部照片（标签照 + 损坏照），点击缩略图由 el-image 内置预览放大 */
function photosOf(row: DeviceRecord): string[] {
  return [row.tag_photo_url]
    .filter((u): u is string => !!u)
    .concat(row.damage_photo_urls ?? [])
    .map((u) => photoUrl(u))
}

/* ---------------- 操作 ---------------- */

function openCreate() {
  if (!detail.value?.batch_id) {
    ElMessage.warning('当前无批次，请先创建批次')
    return
  }
  createVisible.value = true
}

function openEdit(row: DeviceRecord) {
  activeRecord.value = row
  editVisible.value = true
}

function openDup(row: DeviceRecord) {
  activeRecord.value = row
  dupVisible.value = true
}

async function onDelete(row: DeviceRecord) {
  try {
    await ElMessageBox.confirm(
      `确认删除设备「${row.asset_name || row.asset_type}」？`,
      '删除记录',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await softDeleteRecord(row.record_id, '队长')
  ElMessage.success('记录已删除')
  load()
}

/** 保存/处理后重查（计数、看板由后端派生） */
function reload() {
  load()
}

/** 待办跳转弹窗关闭后，若仅为定位而拉取大页，则回到正常分页 */
watch([editVisible, dupVisible], ([ne, nd], [oe, od]) => {
  if ((oe || od) && !ne && !nd && locateConsumed.value) {
    locateConsumed.value = false
    load()
  }
})

function goBack() {
  router.back()
}

onMounted(async () => {
  await loadBatchOptions()
  await load()
})
</script>

<style scoped lang="scss">
.room-detail {
  &__heading {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  &__card {
    margin-bottom: 16px;
  }
  &__pagination {
    margin-top: 16px;
    justify-content: flex-end;
  }
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.color-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  margin-right: 6px;
}
.summary {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}
.summary__item {
  flex: 1;
  min-width: 90px;
  text-align: center;
  padding: 12px 8px;
  border-radius: 8px;
  background: var(--el-fill-color-light);

  &--warn {
    background: rgba(230, 162, 60, 0.12);
  }
  &--danger {
    background: rgba(245, 108, 108, 0.12);
  }
}
.summary__num {
  font-size: 24px;
  font-weight: 700;
}
.summary__label {
  font-size: 13px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}
.row-photo {
  width: 48px;
  height: 48px;
  border-radius: 4px;
  cursor: pointer;
  &--none {
    color: var(--el-text-color-placeholder);
  }
}
.row-dmg {
  margin-left: 4px;
}
:deep(.row--locate) {
  background: rgba(64, 158, 255, 0.12) !important;
}
</style>
