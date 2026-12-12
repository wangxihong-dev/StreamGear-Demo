<template>
  <div class="page todos">
    <div class="page__header">
      <h2 class="page__title">待办工作台</h2>
      <el-select
        v-model="batchId"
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

    <el-card shadow="never" v-loading="loading">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane
          v-for="t in TABS"
          :key="t.type"
          :name="t.type"
        >
          <template #label>
            <span class="todos__tab">
              {{ t.label }}
              <span class="todos__count">{{ counts[t.type] }}</span>
            </span>
          </template>
        </el-tab-pane>
      </el-tabs>

      <!-- 记录类待办 -->
      <el-table
        v-if="activeTab !== 'unsubmitted'"
        :data="recordItems"
        row-key="record_id"
      >
        <el-table-column label="照片" width="70">
          <template #default="{ row }">
            <el-image
              v-if="row.tag_thumb_url"
              :src="photoUrl(row.tag_thumb_url)"
              fit="cover"
              class="todo-photo"
              :preview-src-list="[photoUrl(row.tag_thumb_url)]"
              preview-teleported
            />
            <span v-else class="todo-photo--none">—</span>
          </template>
        </el-table-column>
        <el-table-column label="房间" prop="room_name" width="110" />
        <el-table-column label="编号" min-width="130">
          <template #default="{ row }">
            <span v-if="row.asset_no">{{ row.asset_no }}</span>
            <el-tag v-else size="small" type="info">无码</el-tag>
            <span v-if="row.duplicate_ref_room" class="todos__dup">
              与「{{ row.duplicate_ref_room }}」重复
            </span>
          </template>
        </el-table-column>
        <el-table-column label="类型" prop="asset_type" width="100" />
        <el-table-column label="名称" prop="asset_name" min-width="140" show-overflow-tooltip />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="recordTagType(row.status)" size="small">
              {{ RECORD_STATUS_LABEL[row.status as RecordStatus] }}
            </el-tag>
            <el-tag v-if="row.is_damaged === 1" type="danger" size="small" class="todos__dmg">
              损坏
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="拍照人" prop="photographer_name" width="90" />
        <el-table-column label="拍照时间" width="160">
          <template #default="{ row }">{{ formatTime(row.shot_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="goRecord(row as RecordTodoItem)">
              去处理
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 未提交待办 -->
      <div v-else>
        <div class="todos__toolbar">
          <el-button
            type="primary"
            :disabled="selectedRooms.length === 0"
            @click="openReminder"
          >
            批量催办（{{ selectedRooms.length }}）
          </el-button>
        </div>
        <el-table
          :data="unsubmittedItems"
          row-key="room_id"
          @selection-change="onSelectionChange"
        >
          <el-table-column type="selection" width="46" />
          <el-table-column label="房间" prop="room_name" width="140" />
          <el-table-column label="认领人" prop="claimer_name" width="110" />
          <el-table-column label="设备数" prop="device_count" width="90" />
          <el-table-column label="状态" width="120">
            <template #default="{ row }">
              <el-tag :type="roomStateTagType(row.room_state)" size="small">
                {{ ROOM_STATE_LABEL[row.room_state as RoomState] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="180" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="goRoom(row as UnsubmittedTodoItem)">
                查看房间
              </el-button>
              <el-button link type="warning" size="small" @click="remindOne(row as UnsubmittedTodoItem)">
                催办
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <el-empty v-if="!loading && items.length === 0" description="该分类暂无待办" />

      <el-pagination
        class="todos__pagination"
        background
        layout="total, prev, pager, next"
        :current-page="page"
        :page-size="pageSize"
        :total="total"
        @current-change="onPageChange"
      />
    </el-card>

    <!-- 催办文案 -->
    <ReminderDialog
      v-model="reminderVisible"
      :batch-id="batchId"
      :room-ids="reminderRoomIds"
    />
  </div>
</template>

<script setup lang="ts">
/**
 * F-21 待办工作台（api-contract 19.1）：
 * 6 个分类 tab + 角标计数；不传 type 先拿 counts，点 tab 拉该类型 items 分页；
 * 记录类点击 → 房间详情并定位记录（duplicate_code 进重复处理，其余进编辑补全）；
 * 未提交可进催办（21.1）；处理完成后重查本 tab。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getTodos } from '@/api/todos'
import { listBatches } from '@/api/batches'
import {
  RECORD_STATUS_LABEL,
  ROOM_STATE_LABEL,
  formatTime,
  photoUrl,
} from '@/utils/format'
import type {
  Batch,
  RecordStatus,
  RecordTodoItem,
  RoomState,
  TodoCounts,
  TodoItem,
  TodoType,
  UnsubmittedTodoItem,
} from '@/api/types'
import ReminderDialog from '@/components/admin/ReminderDialog.vue'

const TABS: Array<{ type: TodoType; label: string }> = [
  { type: 'uncertain', label: '待确认' },
  { type: 'duplicate_code', label: '重复编码' },
  { type: 'no_code', label: '无码' },
  { type: 'damaged', label: '损坏' },
  { type: 'recheck', label: '待补录' },
  { type: 'unsubmitted', label: '未提交' },
]

const ZERO_COUNTS: TodoCounts = {
  uncertain: 0,
  duplicate_code: 0,
  no_code: 0,
  damaged: 0,
  recheck: 0,
  unsubmitted: 0,
}

const router = useRouter()

const loading = ref(false)
const batchLoading = ref(false)
const batchOptions = ref<Batch[]>([])
const batchId = ref<number>(0)

const activeTab = ref<TodoType>('uncertain')
const counts = ref<TodoCounts>({ ...ZERO_COUNTS })
const items = ref<TodoItem[]>([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)

const recordItems = computed(() =>
  items.value.filter((i): i is RecordTodoItem => i.todo_type !== 'unsubmitted'),
)
const unsubmittedItems = computed(() =>
  items.value.filter((i): i is UnsubmittedTodoItem => i.todo_type === 'unsubmitted'),
)

/* ---------------- 批次 ---------------- */

async function loadBatchOptions() {
  batchLoading.value = true
  try {
    const res = await listBatches({ page: 1, page_size: 100 })
    batchOptions.value = res.items
    if (!batchId.value && res.items.length) {
      batchId.value = res.items[0].batch_id
    }
  } finally {
    batchLoading.value = false
  }
}

function onBatchChange() {
  page.value = 1
  loadCounts()
  loadItems()
}

/* ---------------- 数据 ---------------- */

/** 不传 type：只拿 counts */
async function loadCounts() {
  if (!batchId.value) return
  const res = await getTodos({ batch_id: batchId.value })
  counts.value = res.counts
}

/** 传 type：拿该类型 items 分页 */
async function loadItems() {
  if (!batchId.value) return
  loading.value = true
  try {
    const res = await getTodos({
      batch_id: batchId.value,
      type: activeTab.value,
      page: page.value,
      page_size: pageSize.value,
    })
    counts.value = res.counts
    items.value = res.items
    total.value = res.total ?? 0
  } finally {
    loading.value = false
  }
}

function onTabChange() {
  page.value = 1
  items.value = []
  loadItems()
}

function onPageChange(p: number) {
  page.value = p
  loadItems()
}

/* ---------------- 标签样式 ---------------- */

function recordTagType(s: RecordStatus) {
  if (s === 'uncertain') return 'warning'
  if (s === 'duplicate_code') return 'danger'
  if (s === 'no_code') return 'info'
  return 'success'
}
function roomStateTagType(s: RoomState) {
  return s === 'claimed' ? 'warning' : 'info'
}

/* ---------------- 跳转 ---------------- */

/** 记录类：进房间详情并定位记录；duplicate_code 进重复处理，其余进编辑补全（命名路由） */
function goRecord(row: RecordTodoItem) {
  const action = row.todo_type === 'duplicate_code' ? 'dup' : 'edit'
  router.push({
    name: 'RoomDetail',
    params: { id: String(row.room_id) },
    query: {
      batch_id: String(row.jump.batch_id),
      record_id: String(row.record_id),
      action,
    },
  })
}

/** 未提交：进房间详情 */
function goRoom(row: UnsubmittedTodoItem) {
  router.push({
    name: 'RoomDetail',
    params: { id: String(row.room_id) },
    query: { batch_id: String(row.jump.batch_id) },
  })
}

/* ---------------- 催办 ---------------- */

const reminderVisible = ref(false)
const reminderRoomIds = ref<number[]>([])
const selectedRooms = ref<UnsubmittedTodoItem[]>([])

function onSelectionChange(rows: unknown[]) {
  selectedRooms.value = rows as UnsubmittedTodoItem[]
}

function openReminder() {
  reminderRoomIds.value = selectedRooms.value.map((r) => r.room_id)
  reminderVisible.value = true
}

function remindOne(row: UnsubmittedTodoItem) {
  reminderRoomIds.value = [row.room_id]
  reminderVisible.value = true
}

onMounted(async () => {
  await loadBatchOptions()
  await loadCounts()
  await loadItems()
})
</script>

<style scoped lang="scss">
.todos {
  &__tab {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  &__count {
    display: inline-block;
    min-width: 20px;
    padding: 0 6px;
    height: 18px;
    line-height: 18px;
    font-size: 12px;
    text-align: center;
    border-radius: 9px;
    background: var(--el-color-danger);
    color: #fff;
  }
  &__dup {
    display: block;
    font-size: 12px;
    color: var(--el-color-danger);
    margin-top: 2px;
  }
  &__dmg {
    margin-left: 4px;
  }
  &__color {
    display: inline-flex;
    align-items: center;
  }
  &__toolbar {
    margin-bottom: 12px;
  }
  &__pagination {
    margin-top: 16px;
    justify-content: flex-end;
  }
}
.todo-photo {
  width: 44px;
  height: 44px;
  border-radius: 4px;
  &--none {
    color: var(--el-text-color-placeholder);
  }
}
.color-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  margin-right: 6px;
}
</style>
