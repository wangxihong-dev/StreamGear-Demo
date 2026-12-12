<template>
  <div>
    <!-- 顶部汇总 -->
    <el-row :gutter="12" class="stat-row">
      <el-col :span="6" v-for="c in statCards" :key="c.label">
        <el-card shadow="never" class="stat-card">
          <div class="stat-card__num">{{ c.value }}</div>
          <div class="stat-card__label">{{ c.label }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never" class="admin-card">
      <!-- 筛选 -->
      <el-form :inline="true" class="admin-toolbar" @submit.prevent>
        <el-form-item label="批次">
          <el-input-number v-model="batchId" :min="1" :controls="false" placeholder="默认今日" style="width: 110px" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="filters.room_type" placeholder="全部" clearable style="width: 110px">
            <el-option v-for="o in ROOM_TYPE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="楼层">
          <el-input-number v-model="filters.floor" :min="1" :controls="false" placeholder="全部" clearable style="width: 100px" />
        </el-form-item>
        <el-form-item label="认领人">
          <el-input v-model="filters.claimer_name" placeholder="认领人" clearable style="width: 120px" />
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="房间号/名称" clearable style="width: 150px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
        <el-form-item>
          <el-button
            type="warning"
            :disabled="selectedRows.length === 0"
            @click="openReminder"
          >
            未提交催办（{{ selectedRows.length }}）
          </el-button>
        </el-form-item>
      </el-form>

      <!-- 房间行 -->
      <el-table
        :data="data?.rows ?? []"
        v-loading="loading"
        size="small"
        stripe
        :row-class-name="rowClass"
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="46" />
        <el-table-column label="房间" min-width="150">
          <template #default="{ row }">
            <div class="room-cell">
              <el-button
                link
                type="primary"
                class="room-cell__name"
                @click="goDetail(row as DashboardRow)"
              >
                {{ row.room_name }}
              </el-button>
              <el-tag size="small" effect="plain">{{ roomTypeLabel(row.room_type) }}</el-tag>
              <span class="room-cell__floor">{{ row.floor ? row.floor + ' 楼' : '' }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="认领人" prop="claimer_name" width="100">
          <template #default="{ row }">{{ row.claimer_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="150">
          <template #default="{ row }">
            <el-tag :type="stateTagType(row.room_state)" size="small">{{ roomStateLabel(row.room_state) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="设备" prop="device_count" width="60" align="center" />
        <el-table-column label="待确认" prop="uncertain_count" width="70" align="center" />
        <el-table-column label="无码" prop="no_code_count" width="60" align="center" />
        <el-table-column label="损坏" prop="damaged_count" width="60" align="center">
          <template #default="{ row }">
            <span :class="{ 'cell-danger': row.damaged_count > 0 }">{{ row.damaged_count }}</span>
          </template>
        </el-table-column>
        <el-table-column label="重复" prop="duplicate_count" width="60" align="center">
          <template #default="{ row }">
            <span :class="{ 'cell-danger': row.duplicate_count > 0 }">{{ row.duplicate_count }}</span>
          </template>
        </el-table-column>
        <el-table-column label="待补录" prop="recheck_count" width="70" align="center">
          <template #default="{ row }">
            <span :class="{ 'cell-danger': row.recheck_count > 0 }">{{ row.recheck_count }}</span>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" width="170">
          <template #default="{ row }">{{ row.submitted_at || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="190" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="goDetail(row as DashboardRow)">详情</el-button>
            <el-button
              v-if="row.room_state === 'claimed' || row.room_state === 'unclaimed'"
              link
              type="warning"
              size="small"
              @click="remindOne(row as DashboardRow)"
            >
              催办
            </el-button>
            <el-button link type="primary" size="small" @click="openReassign(row as DashboardRow)">改派</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 负责人汇总 -->
      <div class="owner-summary" v-if="data?.owner_summary?.length">
        <div class="owner-summary__title">负责人汇总</div>
        <el-tag v-for="o in data.owner_summary" :key="o.claimer_name" type="info" class="owner-tag">
          {{ o.claimer_name }}：认领 {{ o.claimed_rooms }} / 已提交 {{ o.submitted_rooms }}
        </el-tag>
      </div>
    </el-card>

    <!-- 改派弹窗（F-13 / 6.3） -->
    <el-dialog v-model="reassign.show" title="房间改派" width="420px">
      <el-form label-width="92px">
        <el-form-item label="房间">
          <span>{{ reassign.row?.room_name }}</span>
        </el-form-item>
        <el-form-item label="新认领人" required>
          <el-input v-model="reassign.name" placeholder="请输入新认领人姓名" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reassign.show = false">取消</el-button>
        <el-button type="primary" :loading="reassign.saving" @click="confirmReassign">确认改派</el-button>
      </template>
    </el-dialog>

    <!-- 未提交催办文案（F-24 / 21.1，仅复制） -->
    <ReminderDialog
      v-model="reminder.show"
      :batch-id="reminder.batchId"
      :room-ids="reminder.roomIds"
    />
  </div>
</template>

<script setup lang="ts">
/** F-12 进度看板（10.1）：筛选、房间行计数与高亮、负责人汇总、改派（F-13/6.3） */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getDashboard } from '@/api/dashboard'
import { reassignRoom } from '@/api/claims'
import { ApiError } from '@/api/http'
import type { DashboardData, DashboardRow, RoomState, RoomType } from '@/api/types'
import {
  ROOM_TYPE_LABEL,
  ROOM_TYPE_OPTIONS,
  ROOM_STATE_LABEL,
} from '@/utils/format'
import ReminderDialog from '@/components/admin/ReminderDialog.vue'

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const data = ref<DashboardData | null>(null)
const batchId = ref<number | undefined>(
  route.query.batch_id ? Number(route.query.batch_id) : undefined,
)

const filters = reactive<{
  room_type?: RoomType
  floor?: number
  claimer_name?: string
  keyword?: string
}>({})

const statCards = computed(() => {
  const t = data.value?.totals
  return [
    { label: '房间总数', value: t?.rooms ?? 0 },
    { label: '已认领 / 已提交', value: t ? `${t.claimed_rooms} / ${t.submitted_rooms}` : '0 / 0' },
    { label: '设备总数', value: t?.devices ?? 0 },
    { label: '无码 / 损坏 / 重复 / 待补录', value: t ? `${t.no_code} / ${t.damaged} / ${t.duplicate} / ${t.recheck}` : '0 / 0 / 0 / 0' },
  ]
})

async function load() {
  loading.value = true
  try {
    data.value = await getDashboard({
      batch_id: batchId.value,
      room_type: filters.room_type,
      floor: filters.floor,
      claimer_name: filters.claimer_name || undefined,
      keyword: filters.keyword || undefined,
    })
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  filters.room_type = undefined
  filters.floor = undefined
  filters.claimer_name = ''
  filters.keyword = ''
  load()
}

/** 未提交/含待补录/含重复高亮 */
function rowClass({ row }: { row: DashboardRow }): string {
  if (row.room_state === 'unclaimed' || row.room_state === 'claimed') return 'row-unsubmitted'
  if (row.room_state === 'submitted_recheck') return 'row-recheck'
  return ''
}

function roomTypeLabel(t: RoomType): string {
  return ROOM_TYPE_LABEL[t]
}
function roomStateLabel(s: RoomState): string {
  return ROOM_STATE_LABEL[s]
}

function stateTagType(s: RoomState): 'success' | 'warning' | 'info' | 'danger' {
  if (s === 'submitted') return 'success'
  if (s === 'submitted_recheck') return 'warning'
  if (s === 'claimed') return 'danger'
  return 'info'
}

/* ---------- 改派 ---------- */
const reassign = reactive<{
  show: boolean
  row: DashboardRow | null
  name: string
  saving: boolean
}>({ show: false, row: null, name: '', saving: false })

function openReassign(row: DashboardRow) {
  reassign.row = row
  reassign.name = row.claimer_name || ''
  reassign.show = true
}

async function confirmReassign() {
  if (!reassign.row || !reassign.name.trim()) {
    ElMessage.warning('请填写新认领人')
    return
  }
  reassign.saving = true
  try {
    await reassignRoom({
      batch_id: data.value?.batch_id ?? Number(route.query.batch_id ?? 1),
      room_id: reassign.row.room_id,
      new_claimer_name: reassign.name.trim(),
      operator_name: '队长',
    })
    ElMessage.success('改派成功')
    reassign.show = false
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    reassign.saving = false
  }
}

/* ---------- 房间详情钻取 ---------- */

/** 房间名/详情 → 房间详情（17.1，带 batch_id/room_id；命名路由） */
function goDetail(row: DashboardRow) {
  const b = data.value?.batch_id
  router.push({
    name: 'RoomDetail',
    params: { id: String(row.room_id) },
    query: b ? { batch_id: String(b) } : {},
  })
}

/* ---------- 未提交催办（F-24 / 21.1） ---------- */

const selectedRows = ref<DashboardRow[]>([])
const reminder = reactive<{
  show: boolean
  batchId: number
  roomIds: number[]
}>({ show: false, batchId: 0, roomIds: [] })

function onSelectionChange(rows: unknown[]) {
  selectedRows.value = rows as DashboardRow[]
}

/** 批量催办：已提交房间会由后端归入 skipped_rooms */
function openReminder() {
  if (!data.value?.batch_id) {
    ElMessage.warning('请先选择批次')
    return
  }
  reminder.batchId = data.value.batch_id
  reminder.roomIds = selectedRows.value.map((r) => r.room_id)
  reminder.show = true
}

/** 行内催办 */
function remindOne(row: DashboardRow) {
  if (!data.value?.batch_id) {
    ElMessage.warning('请先选择批次')
    return
  }
  reminder.batchId = data.value.batch_id
  reminder.roomIds = [row.room_id]
  reminder.show = true
}

watch(
  () => route.query.batch_id,
  (v) => {
    batchId.value = v ? Number(v) : undefined
    load()
  },
)

onMounted(load)
</script>

<style scoped lang="scss">
.stat-row {
  margin-bottom: 14px;
}
.stat-card {
  text-align: center;
  :deep(.el-card__body) {
    padding: 16px;
  }
}
.stat-card__num {
  font-size: 26px;
  font-weight: 700;
  color: #1f2d3d;
}
.stat-card__label {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
}
.color-dot {
  display: inline-block;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: 1px solid rgba(0, 0, 0, 0.1);
}
.room-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  &__name {
    font-weight: 600;
  }
  &__floor {
    color: #909399;
    font-size: 12px;
  }
}
.cell-danger {
  color: var(--el-color-danger);
  font-weight: 700;
}
.owner-summary {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed #e4e7ed;
  &__title {
    font-size: 13px;
    color: #606266;
    margin-bottom: 8px;
  }
}
.owner-tag {
  margin: 0 8px 8px 0;
}
:deep(.row-unsubmitted) {
  background-color: #fef0f0 !important;
}
:deep(.row-recheck) {
  background-color: #fdf6ec !important;
}
</style>
