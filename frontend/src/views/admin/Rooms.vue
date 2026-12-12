<template>
  <div>
    <div class="admin-toolbar">
      <h2 style="margin: 0; flex: 1">房间管理</h2>
    </div>

    <el-card shadow="never" class="admin-card">
      <el-form :inline="true" class="admin-toolbar" @submit.prevent>
        <el-form-item label="类型">
          <el-select v-model="filters.room_type" placeholder="全部" clearable style="width: 110px">
            <el-option v-for="o in ROOM_TYPE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="楼层">
          <el-input-number v-model="filters.floor" :min="1" :controls="false" placeholder="全部" clearable style="width: 100px" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.enabled" placeholder="全部" clearable style="width: 100px">
            <el-option label="启用" :value="1" />
            <el-option label="停用" :value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="房间号/名称" clearable style="width: 150px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="openCreate">新增房间</el-button>
          <el-button
            type="warning"
            :disabled="selected.length === 0"
            @click="onBatchDisable"
          >
            批量停用（{{ selected.length }}）
          </el-button>
        </el-form-item>
      </el-form>

      <el-table
        :data="items"
        v-loading="loading"
        size="small"
        stripe
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="42" />
        <el-table-column label="房间名称" prop="room_name" min-width="110" />
        <el-table-column label="房间号" prop="room_no" width="100">
          <template #default="{ row }">{{ row.room_no || '—' }}</template>
        </el-table-column>
        <el-table-column label="类型" width="90">
          <template #default="{ row }">{{ roomTypeLabel(row.room_type) }}</template>
        </el-table-column>
        <el-table-column label="楼层" width="70">
          <template #default="{ row }">{{ row.floor ?? '—' }}</template>
        </el-table-column>
        <el-table-column label="长期负责店长" prop="owner_store_manager" min-width="120">
          <template #default="{ row }">{{ row.owner_store_manager || '—' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.enabled === 1 ? 'success' : 'info'" size="small">
              {{ row.enabled === 1 ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="备注" prop="remark" min-width="130">
          <template #default="{ row }">{{ row.remark || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEdit(row as AdminRoomItem)">编辑</el-button>
            <el-button
              link
              :type="row.enabled === 1 ? 'warning' : 'success'"
              size="small"
              @click="onToggleEnabled(row as AdminRoomItem)"
            >
              {{ row.enabled === 1 ? '停用' : '启用' }}
            </el-button>
            <el-button
              link
              type="danger"
              size="small"
              title="删除该房间"
              @click="onPhysicalDelete(row as AdminRoomItem)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        class="admin-pagination"
        background
        layout="total, prev, pager, next"
        :total="total"
        :page-size="pageSize"
        :current-page="page"
        @current-change="onPage"
      />
    </el-card>

    <!-- 新增 / 编辑房间 -->
    <el-dialog v-model="form.show" :title="form.id ? '编辑房间' : '新增房间'" width="520px">
      <el-form :model="form" label-width="110px">
        <el-form-item label="房间名称" required>
          <el-input v-model="form.room_name" placeholder="如 7208" />
        </el-form-item>
        <el-form-item label="房间号">
          <el-input v-model="form.room_no" placeholder="选填，如 7208" />
        </el-form-item>
        <el-form-item label="房间类型" required>
          <el-select v-model="form.room_type" style="width: 100%">
            <el-option v-for="o in ROOM_TYPE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="楼层">
          <el-input-number v-model="form.floor" :min="1" :controls="false" placeholder="库房可空" style="width: 180px" />
        </el-form-item>
        <el-form-item label="长期负责店长">
          <el-input v-model="form.owner_store_manager" placeholder="选填，店长姓名" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.room_remark" type="textarea" :rows="2" placeholder="选填" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="form.show = false">取消</el-button>
        <el-button type="primary" :loading="form.saving" @click="onSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- 删除房间范围确认（v0.3.1，4093）：仅当前批次 / 全部历史 -->
    <el-dialog
      v-model="scopeDlg.show"
      title="删除房间范围"
      width="540px"
      :close-on-click-modal="false"
    >
      <template v-if="scopeDlg.usage">
        <div class="scope-summary">
          房间「<b>{{ scopeDlg.usage.room_name }}</b>」存在历史数据：
          有效记录 <b>{{ scopeDlg.usage.record_count }}</b> 条、
          待释放认领 <b>{{ scopeDlg.usage.claim_count }}</b> 个、
          涉及 <b>{{ scopeDlg.usage.batch_count }}</b> 个批次。请选择删除范围：
        </div>
        <el-radio-group v-model="scopeDlg.choice" class="scope-group">
          <el-radio
            value="current_batch"
            :disabled="!scopeDlg.usage.current_batch"
            class="scope-radio"
          >
            <div class="scope-opt">
              <div class="scope-opt__title">仅当前批次</div>
              <div
                v-if="scopeDlg.usage.current_batch"
                class="scope-opt__sub"
              >
                只清除该房间在「{{ scopeDlg.usage.current_batch.batch_name }}」的记录与认领
                （{{ scopeDlg.usage.current_batch.record_count }} 条），房间与其他历史保留。
              </div>
              <div v-else class="scope-opt__sub scope-opt__sub--muted">
                未找到当天批次，无法按当前批次删除。
              </div>
            </div>
          </el-radio>
          <el-radio value="all_history" class="scope-radio">
            <div class="scope-opt">
              <div class="scope-opt__title scope-opt__title--danger">全部历史（危险）</div>
              <div class="scope-opt__sub scope-opt__sub--danger">
                将软删该房间及其在全部 {{ scopeDlg.usage.batch_count }} 个批次的记录
                （{{ scopeDlg.usage.record_count }} 条）、释放认领，房间从台账与看板消失，
                可联系管理员从数据恢复。
              </div>
            </div>
          </el-radio>
        </el-radio-group>
      </template>
      <template #footer>
        <el-button @click="scopeDlg.show = false">取消</el-button>
        <el-button
          :type="scopeDlg.choice === 'all_history' ? 'danger' : 'primary'"
          :loading="scopeDlg.loading"
          @click="onConfirmScope"
        >
          确认删除
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** F-17 房间管理（5.2~5.7）：列表筛选搜索、新增/编辑、单个/批量停用、物理删除（4093） */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  adminListRooms,
  createRoom,
  updateRoom,
  setRoomEnabled,
  batchDisableRooms,
  deleteRoom,
  type RoomDeleteScope,
  type RoomDeleteUsage,
} from '@/api/rooms'
import { ApiError } from '@/api/http'
import { ErrorCode, type AdminRoomItem, type RoomType } from '@/api/types'
import { ROOM_TYPE_LABEL, ROOM_TYPE_OPTIONS } from '@/utils/format'

const loading = ref(false)
const items = ref<AdminRoomItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const selected = ref<AdminRoomItem[]>([])

const filters = reactive<{
  room_type?: RoomType
  floor?: number
  enabled?: 0 | 1
  keyword?: string
}>({})

const form = reactive<{
  show: boolean
  id: number | null
  room_name: string
  room_no: string
  room_type: RoomType
  floor: number | null
  owner_store_manager: string
  room_remark: string
  saving: boolean
}>({
  show: false,
  id: null,
  room_name: '',
  room_no: '',
  room_type: 'live_room',
  floor: null,
  owner_store_manager: '',
  room_remark: '',
  saving: false,
})

/** v0.3.1 删除范围对话框（4093 影响面）：选"仅当前批次"或"全部历史"后带 force=1 重试 */
const scopeDlg = reactive<{
  show: boolean
  loading: boolean
  room: AdminRoomItem | null
  usage: RoomDeleteUsage | null
  choice: RoomDeleteScope
}>({
  show: false,
  loading: false,
  room: null,
  usage: null,
  choice: 'current_batch',
})

async function load() {
  loading.value = true
  try {
    const res = await adminListRooms({
      room_type: filters.room_type,
      floor: filters.floor,
      enabled: filters.enabled,
      keyword: filters.keyword || undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    items.value = res.items
    total.value = res.total
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

function reset() {
  filters.room_type = undefined
  filters.floor = undefined
  filters.enabled = undefined
  filters.keyword = ''
  page.value = 1
  load()
}

function onPage(p: number) {
  page.value = p
  load()
}

function onSelectionChange(rows: AdminRoomItem[]) {
  selected.value = rows
}

function roomTypeLabel(t: RoomType): string {
  return ROOM_TYPE_LABEL[t]
}

function resetForm() {
  form.id = null
  form.room_name = ''
  form.room_no = ''
  form.room_type = 'live_room'
  form.floor = null
  form.owner_store_manager = ''
  form.room_remark = ''
}

function openCreate() {
  resetForm()
  form.show = true
}

function openEdit(row: AdminRoomItem) {
  form.id = row.room_id
  form.room_name = row.room_name
  form.room_no = row.room_no || ''
  form.room_type = row.room_type
  form.floor = row.floor
  form.owner_store_manager = row.owner_store_manager || ''
  form.room_remark = row.remark || ''
  form.show = true
}

async function onSave() {
  if (!form.room_name.trim()) {
    ElMessage.warning('请填写房间名称')
    return
  }
  if (!form.room_type) {
    ElMessage.warning('请选择房间类型')
    return
  }
  const payload = {
    room_name: form.room_name.trim(),
    room_no: form.room_no.trim() || null,
    room_type: form.room_type,
    floor: form.floor ?? null,
    owner_store_manager: form.owner_store_manager.trim() || null,
    remark: form.room_remark.trim() || null,
  }
  form.saving = true
  try {
    if (form.id) {
      await updateRoom(form.id, payload)
    } else {
      await createRoom(payload)
    }
    ElMessage.success('已保存')
    form.show = false
    await load()
  } catch (e) {
    if (e instanceof ApiError && e.code === ErrorCode.ROOM_NAME_DUP) {
      ElMessage.error('房间名称已存在，请加区分（如 7208-库房）')
    } else if (e instanceof ApiError) {
      ElMessage.error(e.message)
    }
  } finally {
    form.saving = false
  }
}

async function onToggleEnabled(row: AdminRoomItem) {
  const next = row.enabled === 1 ? 0 : 1
  try {
    await setRoomEnabled(row.room_id, next)
    ElMessage.success(next === 1 ? '已启用' : '已停用')
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  }
}

async function onBatchDisable() {
  if (selected.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      `确认停用选中的 ${selected.value.length} 个房间？停用后不再出现在 H5 选择列表（历史看板不受影响）。`,
      '批量停用确认',
      { type: 'warning', confirmButtonText: '确认停用', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    await batchDisableRooms(selected.value.map((r) => r.room_id))
    ElMessage.success('已批量停用')
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  }
}

async function onPhysicalDelete(row: AdminRoomItem) {
  // 空房：普通二次确认后硬删（行为等同一期）
  if (!row.has_records) {
    try {
      await ElMessageBox.confirm(
        `确认物理删除房间「${row.room_name}」？该操作不可恢复。`,
        '删除房间确认',
        { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    try {
      await deleteRoom(row.room_id)
      ElMessage.success('已删除')
      await load()
    } catch (e) {
      // 理论上空房不会再返 4093；若并发产生历史数据则兜底走范围弹窗
      if (e instanceof ApiError && e.code === ErrorCode.ROOM_HAS_RECORDS) {
        openScopeDialog(row, e.data)
      } else if (e instanceof ApiError) {
        ElMessage.error(e.message)
      }
    }
    return
  }

  // 非空房：先不带 force 调一次，触发 4093 拿影响面
  try {
    await deleteRoom(row.room_id)
    // 极少见：后端直接成功（空路径）
    ElMessage.success('已删除')
    await load()
  } catch (e) {
    if (e instanceof ApiError && e.code === ErrorCode.ROOM_HAS_RECORDS) {
      openScopeDialog(row, e.data)
    } else if (e instanceof ApiError) {
      ElMessage.error(e.message)
    }
  }
}

/** 打开"删除范围"对话框；4093 data 缺失/结构不符时降级为通用错误，不崩溃 */
function openScopeDialog(row: AdminRoomItem, data: unknown) {
  const usage = data as Partial<RoomDeleteUsage> | null
  if (
    !usage ||
    typeof usage.record_count !== 'number' ||
    typeof usage.claim_count !== 'number' ||
    typeof usage.batch_count !== 'number' ||
    typeof usage.room_name !== 'string'
  ) {
    ElMessage.error('删除失败：未获取到房间影响面信息，请重试')
    return
  }
  scopeDlg.room = row
  scopeDlg.usage = usage as RoomDeleteUsage
  // 有当天批次默认选"仅当前批次"；无当天批次则只能选全部历史
  scopeDlg.choice = usage.current_batch ? 'current_batch' : 'all_history'
  scopeDlg.show = true
}

/** 带 force=1 + scope(+batch_id) 重试，按 mode 提示 */
async function onConfirmScope() {
  const room = scopeDlg.room
  const usage = scopeDlg.usage
  if (!room || !usage) return
  scopeDlg.loading = true
  try {
    if (scopeDlg.choice === 'all_history') {
      const res = await deleteRoom(room.room_id, { force: 1, scope: 'all_history' })
      ElMessage.success(res.mode === 'all_history' ? '已删除房间' : '操作完成')
    } else {
      const cb = usage.current_batch
      if (!cb) return
      const res = await deleteRoom(room.room_id, {
        force: 1,
        scope: 'current_batch',
        batch_id: cb.batch_id,
      })
      if (res.mode === 'noop') {
        ElMessage.info('该房间在此批次无数据')
      } else {
        ElMessage.success(`已清除当前批次 ${res.deleted_record_count ?? 0} 条记录`)
      }
    }
    scopeDlg.show = false
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message || '删除失败，请重试')
  } finally {
    scopeDlg.loading = false
  }
}

onMounted(load)
</script>

<style scoped lang="scss">
.scope-summary {
  margin-bottom: 14px;
  line-height: 1.7;
  color: var(--el-text-color-primary);
  font-size: 14px;
}

.scope-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.scope-radio {
  height: auto;
  white-space: normal;
  align-items: flex-start;
  padding: 10px 12px;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  margin-right: 0;
}

.scope-opt {
  line-height: 1.5;

  &__title {
    font-weight: 600;
    font-size: 14px;

    &--danger {
      color: var(--el-color-danger);
    }
  }

  &__sub {
    margin-top: 4px;
    font-size: 12px;
    color: var(--el-text-color-secondary);

    &--muted {
      color: var(--el-text-color-placeholder);
    }

    &--danger {
      color: var(--el-color-danger);
    }
  }
}
</style>
