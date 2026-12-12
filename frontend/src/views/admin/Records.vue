<template>
  <div>
    <div class="admin-toolbar">
      <h2 style="margin: 0; flex: 1">记录总览</h2>
    </div>

    <el-card shadow="never" class="admin-card">
      <el-tabs v-model="activePane">
        <!-- ============ 台账搜索（全局，唯一全局搜索入口） ============ -->
        <el-tab-pane label="台账搜索" name="ledger">
          <el-form :inline="true" class="admin-toolbar" @submit.prevent>
            <el-form-item label="关键字">
              <el-input
                v-model="ledger.keyword"
                placeholder="编号 / 名称"
                clearable
                style="width: 220px"
                @keyup.enter="searchLedgerData"
              />
            </el-form-item>
            <el-form-item label="无码范围">
              <el-select
                v-model="ledger.batchId"
                placeholder="默认当天"
                clearable
                style="width: 180px"
                :loading="batchLoading"
              >
                <el-option
                  v-for="b in batchOptions"
                  :key="b.batch_id"
                  :label="b.batch_name"
                  :value="b.batch_id"
                />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="searchLedgerData">搜索</el-button>
            </el-form-item>
          </el-form>

          <el-table
            :data="ledgerRows"
            v-loading="ledgerLoading"
            size="small"
            stripe
          >
            <el-table-column label="资产编号" min-width="140">
              <template #default="{ row }">
                <!-- 有码可追踪：点击编号查历史轨迹 -->
                <el-button
                  v-if="row.asset_no && row.trackable"
                  link
                  type="primary"
                  size="small"
                  @click="openHistory(row as LedgerRow)"
                >
                  {{ row.asset_no }}
                </el-button>
                <!-- 无码：仅展示，不提供轨迹入口 -->
                <el-tag v-else-if="!row.asset_no" size="small" type="warning">
                  无码
                </el-tag>
                <span v-else>{{ row.asset_no }}</span>
                <el-tag
                  v-if="!row.trackable"
                  size="small"
                  type="info"
                  class="ledger__track"
                >
                  仅当前批次
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="类型" prop="asset_type" width="100" />
            <el-table-column label="名称" prop="asset_name" min-width="140" show-overflow-tooltip />
            <el-table-column label="品牌" width="100">
              <template #default="{ row }">{{ row.brand ?? '—' }}</template>
            </el-table-column>
            <el-table-column label="SKU" width="110">
              <template #default="{ row }">{{ row.sku ?? '—' }}</template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="ledgerStatusTagType(row.status)" size="small">
                  {{ RECORD_STATUS_LABEL[row.status as RecordStatus] }}
                </el-tag>
                <el-tag v-if="row.is_damaged === 1" type="danger" size="small" class="ledger__dmg">
                  损坏
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="房间" prop="room_name" width="100" />
            <el-table-column label="批次" min-width="150">
              <template #default="{ row }">
                {{ row.batch_name }}
                <span class="ledger__date">（{{ row.batch_date }}）</span>
              </template>
            </el-table-column>
            <el-table-column label="拍照人" prop="photographer_name" width="90" />
            <el-table-column label="拍照时间" prop="shot_at" width="160" />
          </el-table>

          <el-pagination
            class="admin-pagination"
            background
            layout="total, prev, pager, next"
            :total="ledgerTotal"
            :page-size="ledgerPageSize"
            :current-page="ledgerPage"
            @current-change="onLedgerPage"
          />
        </el-tab-pane>

        <!-- ============ 批次内记录查询（一期 10.3） ============ -->
        <el-tab-pane label="批次内查询" name="inbatch">
          <el-form :inline="true" class="admin-toolbar" @submit.prevent>
            <el-form-item label="批次">
              <el-input-number
                v-model="filters.batch_id"
                :min="1"
                :controls="false"
                placeholder="默认今日"
                style="width: 110px"
              />
            </el-form-item>
            <el-form-item label="房间ID">
              <el-input
                v-model="filters.room_id"
                placeholder="房间ID"
                clearable
                style="width: 100px"
              />
            </el-form-item>
            <el-form-item label="状态">
              <el-select
                v-model="filters.status"
                placeholder="全部"
                clearable
                style="width: 120px"
              >
                <el-option
                  v-for="(label, key) in RECORD_STATUS_LABEL"
                  :key="key"
                  :label="label"
                  :value="key"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="损坏">
              <el-select
                v-model="filters.is_damaged"
                placeholder="全部"
                clearable
                style="width: 100px"
              >
                <el-option label="损坏" :value="1" />
                <el-option label="正常" :value="0" />
              </el-select>
            </el-form-item>
            <el-form-item label="拍照人">
              <el-input
                v-model="filters.photographer_name"
                placeholder="拍照人"
                clearable
                style="width: 110px"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="load">查询</el-button>
              <el-button @click="reset">重置</el-button>
            </el-form-item>
            <el-form-item>
              <el-checkbox v-model="includeDeleted">查看已软删除</el-checkbox>
            </el-form-item>
          </el-form>

          <el-table
            :data="items"
            v-loading="loading"
            size="small"
            stripe
            :row-class-name="rowClass"
          >
            <el-table-column label="标签照片" width="90">
              <template #default="{ row }">
                <el-image
                  v-if="row.tag_thumb_url || row.tag_photo_url"
                  :src="photoUrl(row.tag_thumb_url || row.tag_photo_url)"
                  :preview-src-list="[photoUrl(row.tag_photo_url || row.tag_thumb_url)]"
                  fit="cover"
                  style="width: 52px; height: 52px; border-radius: 4px"
                />
                <span v-else class="text-muted">无</span>
              </template>
            </el-table-column>
            <el-table-column label="房间" prop="room_name" width="90" />
            <el-table-column label="资产编号" min-width="120">
              <template #default="{ row }">
                <span v-if="row.asset_no">{{ row.asset_no }}</span>
                <el-tag
                  v-else
                  size="small"
                  :type="row.status === 'no_code' ? 'warning' : 'info'"
                >
                  {{ statusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="类型" prop="asset_type" width="100" />
            <el-table-column label="名称" prop="asset_name" min-width="140" />
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="statusTagType(row.status)" size="small">
                  {{ statusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="损坏" width="70" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.is_damaged === 1" type="danger" size="small">
                  损坏
                </el-tag>
                <span v-else>—</span>
              </template>
            </el-table-column>
            <el-table-column label="拍照人" prop="photographer_name" width="90" />
            <el-table-column label="拍照时间" prop="shot_at" width="160" />
            <el-table-column label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <el-button
                  link
                  type="primary"
                  size="small"
                  :disabled="row.is_deleted === 1"
                  @click="openEdit(row as DeviceRecord)"
                >
                  补录
                </el-button>
                <el-button
                  link
                  type="danger"
                  size="small"
                  :disabled="row.is_deleted === 1"
                  @click="onDelete(row as DeviceRecord)"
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
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 历史轨迹抽屉 -->
    <el-drawer
      v-model="historyVisible"
      :title="`历史轨迹 · ${historyAssetNo}`"
      size="460px"
    >
      <div v-loading="historyLoading">
        <el-empty v-if="history && history.items.length === 0" description="暂无轨迹" />
        <el-timeline v-if="history">
          <el-timeline-item
            v-for="it in history.items"
            :key="it.record_id"
            :timestamp="it.shot_at"
            placement="top"
          >
            <div class="history__batch">{{ it.batch_name }}</div>
            <div class="history__room">
              {{ it.room_name }} ·
              <el-tag size="small" :type="ledgerStatusTagType(it.status)">
                {{ RECORD_STATUS_LABEL[it.status] }}
              </el-tag>
              <el-tag v-if="it.is_damaged === 1" type="danger" size="small" class="ledger__dmg">
                损坏
              </el-tag>
            </div>
            <div class="history__meta">
              拍照人：{{ it.photographer_name }}
            </div>
            <div v-if="it.submitted_at" class="history__meta">
              提交时间：{{ it.submitted_at }}
            </div>
          </el-timeline-item>
        </el-timeline>
      </div>
    </el-drawer>

    <RecordEditDialog v-model="edit.show" :record="edit.record" @saved="load" />
  </div>
</template>

<script setup lang="ts">
/**
 * F-22 全局台账（api-contract 20.1/20.2）+ 一期 10.3 批次内记录：
 * 台账搜索为唯一全局入口（关键字编号/名称，无码用 batch_id 范围，缺省当天）；
 * 有码可追踪点编号查历史轨迹（时间倒序），无码/不可追踪不提供轨迹；
 * 批次内查询保留一期多条件筛选与补录/删除。
 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getAdminRecords } from '@/api/dashboard'
import { softDeleteRecord } from '@/api/records'
import { searchLedger, getLedgerHistory } from '@/api/ledger'
import { listBatches } from '@/api/batches'
import { ApiError } from '@/api/http'
import { RECORD_STATUS_LABEL, photoUrl } from '@/utils/format'
import type {
  Batch,
  DeviceRecord,
  LedgerHistory,
  LedgerRow,
  RecordStatus,
} from '@/api/types'
import RecordEditDialog from '@/components/admin/RecordEditDialog.vue'

const activePane = ref<'ledger' | 'inbatch'>('ledger')

/* ---------------- 批次选项（供台账无码范围） ---------------- */
const batchLoading = ref(false)
const batchOptions = ref<Batch[]>([])

async function loadBatchOptions() {
  batchLoading.value = true
  try {
    const res = await listBatches({ page: 1, page_size: 100 })
    batchOptions.value = res.items
  } finally {
    batchLoading.value = false
  }
}

/* ---------------- 台账搜索（20.1） ---------------- */
const ledgerLoading = ref(false)
const ledgerRows = ref<LedgerRow[]>([])
const ledgerTotal = ref(0)
const ledgerPage = ref(1)
const ledgerPageSize = ref(20)
const ledger = reactive<{ keyword: string; batchId?: number }>({
  keyword: '',
  batchId: undefined,
})

async function searchLedgerData() {
  ledgerPage.value = 1
  await doSearchLedger()
}

async function doSearchLedger() {
  const kw = ledger.keyword.trim()
  if (!kw) {
    ElMessage.warning('请输入编号或名称关键字')
    return
  }
  ledgerLoading.value = true
  try {
    const res = await searchLedger({
      keyword: kw,
      batch_id: ledger.batchId,
      page: ledgerPage.value,
      page_size: ledgerPageSize.value,
    })
    ledgerRows.value = res.items
    ledgerTotal.value = res.total
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    ledgerLoading.value = false
  }
}

function onLedgerPage(p: number) {
  ledgerPage.value = p
  doSearchLedger()
}

/* ---------------- 历史轨迹（20.2） ---------------- */
const historyVisible = ref(false)
const historyLoading = ref(false)
const historyAssetNo = ref('')
const history = ref<LedgerHistory | null>(null)

async function openHistory(row: LedgerRow) {
  if (!row.asset_no) return // 空 asset_no 不给入口
  historyAssetNo.value = row.asset_no
  historyVisible.value = true
  historyLoading.value = true
  history.value = null
  try {
    history.value = await getLedgerHistory(row.asset_no)
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    historyLoading.value = false
  }
}

/* ---------------- 批次内查询（10.3，一期能力） ---------------- */
const loading = ref(false)
const items = ref<DeviceRecord[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const includeDeleted = ref(false)

const filters = reactive<{
  batch_id?: number
  room_id?: string
  status?: RecordStatus
  is_damaged?: 0 | 1
  photographer_name?: string
}>({})

const edit = reactive<{ show: boolean; record: DeviceRecord | null }>({
  show: false,
  record: null,
})

async function load() {
  loading.value = true
  try {
    const res = await getAdminRecords({
      batch_id: filters.batch_id,
      room_id: filters.room_id ? Number(filters.room_id) : undefined,
      status: filters.status,
      is_damaged: filters.is_damaged,
      photographer_name: filters.photographer_name || undefined,
      include_deleted: includeDeleted.value ? 1 : 0,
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
  filters.batch_id = undefined
  filters.room_id = ''
  filters.status = undefined
  filters.is_damaged = undefined
  filters.photographer_name = ''
  includeDeleted.value = false
  page.value = 1
  load()
}

function onPage(p: number) {
  page.value = p
  load()
}

function rowClass({ row }: { row: DeviceRecord }): string {
  return row.is_deleted === 1 ? 'row-deleted' : ''
}

function statusLabel(s: RecordStatus): string {
  return RECORD_STATUS_LABEL[s]
}

function ledgerStatusTagType(s: RecordStatus) {
  if (s === 'normal') return 'success'
  if (s === 'uncertain') return 'warning'
  if (s === 'duplicate_code') return 'danger'
  return 'info'
}

function statusTagType(s: RecordStatus): 'success' | 'warning' | 'info' | 'danger' {
  if (s === 'normal') return 'success'
  if (s === 'uncertain') return 'warning'
  if (s === 'duplicate_code') return 'danger'
  return 'info'
}

function openEdit(row: DeviceRecord) {
  edit.record = row
  edit.show = true
}

async function onDelete(row: DeviceRecord) {
  try {
    await ElMessageBox.confirm(
      `确认删除 ${row.room_name} 的记录「${row.asset_no || row.asset_name || '无码设备'}」？删除后进入软删除，可在“查看已软删除”中查看。`,
      '删除记录确认',
      {
        type: 'warning',
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  try {
    await softDeleteRecord(row.record_id, '队长')
    ElMessage.success('已删除')
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  }
}

onMounted(loadBatchOptions)
</script>

<style scoped>
.text-muted {
  color: #909399;
  font-size: 12px;
}
:deep(.row-deleted) {
  color: #c0c4cc;
  background-color: #fafafa !important;
}
.ledger__track,
.ledger__dmg {
  margin-left: 6px;
}
.ledger__date {
  font-size: 12px;
  color: #909399;
}
.history__batch {
  font-weight: 600;
  margin-bottom: 4px;
}
.history__room {
  margin-bottom: 4px;
}
.history__meta {
  font-size: 12px;
  color: #909399;
}
</style>
