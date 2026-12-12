<template>
  <div class="page">
    <div class="page__header">
      <h2 class="page__title">批次管理</h2>
      <el-button type="primary" @click="createVisible = true">
        <el-icon><plus /></el-icon> 新建批次
      </el-button>
    </div>

    <!-- 筛选 -->
    <el-card class="page__filter" shadow="never">
      <el-form :inline="true" class="filter-form">
        <el-form-item label="批次类型">
          <el-select v-model="filter.batch_type" style="width: 130px" clearable>
            <el-option label="集中盘点" value="full_zone" />
            <el-option label="日常自查" value="daily" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filter.status" style="width: 120px" clearable>
            <el-option label="进行中" value="open" />
            <el-option label="已结束" value="closed" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键字">
          <el-input
            v-model="filter.keyword"
            placeholder="批次名称"
            clearable
            style="width: 180px"
          />
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 批次卡片 -->
    <div v-loading="loading" class="batch-grid">
      <el-card
        v-for="b in filtered"
        :key="b.batch_id"
        class="batch-card"
        shadow="hover"
      >
        <div class="batch-card__header">
          <span class="batch-card__name" :title="b.batch_name">{{ b.batch_name }}</span>
          <el-tag
            :type="b.batch_type === 'full_zone' ? 'primary' : 'warning'"
            size="small"
          >
            {{ b.batch_type === 'full_zone' ? '集中盘点' : '日常自查' }}
          </el-tag>
          <el-tag
            :type="b.status === 'open' ? 'success' : 'info'"
            size="small"
          >
            {{ b.status === 'open' ? '进行中' : '已结束' }}
          </el-tag>
        </div>

        <div class="batch-card__info">
          <div class="info-row">
            <span class="info-row__label">批次日期</span>
            <span>{{ b.batch_date }}</span>
          </div>
          <div class="info-row">
            <span class="info-row__label">创建人</span>
            <span>{{ b.created_by_name ?? '—' }}</span>
          </div>
          <div class="info-row">
            <span class="info-row__label">结束人</span>
            <span>{{ b.closed_by_name ?? '—' }}</span>
          </div>
          <div class="info-row">
            <span class="info-row__label">创建时间</span>
            <span>{{ formatTime(b.created_at) }}</span>
          </div>
          <div class="info-row">
            <span class="info-row__label">结束时间</span>
            <span>{{ formatTime(b.closed_at) }}</span>
          </div>
        </div>

        <div class="batch-card__footer">
          <el-button
            v-if="b.status === 'closed'"
            size="small"
            type="success"
            @click="onReopen(b)"
          >
            重新打开
          </el-button>
          <el-button
            v-if="b.status === 'open'"
            size="small"
            type="warning"
            @click="onClose(b)"
          >
            结束批次
          </el-button>
          <el-button size="small" @click="openDashboard(b)">打开看板</el-button>
          <el-button size="small" type="danger" plain @click="onDelete(b)">
            删除
          </el-button>
        </div>
      </el-card>

      <el-empty
        v-if="!loading && filtered.length === 0"
        description="暂无批次"
      />
    </div>

    <!-- 分页 -->
    <el-pagination
      class="page__pagination"
      background
      layout="total, prev, pager, next"
      :current-page="page"
      :page-size="pageSize"
      :total="total"
      @current-change="onPageChange"
    />

    <!-- 新建批次弹窗 -->
    <CreateBatchDialog v-model="createVisible" @created="load" />
  </div>
</template>

<script setup lang="ts">
/**
 * F-02 批次管理（api-contract 4.1/4.3/4.5~4.7）：
 * 新建批次（任意日期/默认名/4096 全局处理）、结束、重新打开（4.6）、
 * 删除（空批次硬删 / 非空 4095 级联确认 force=1）。
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { listBatches, closeBatch } from '@/api/batches'
import {
  reopenBatch,
  deleteBatch,
} from '@/api/adminBatches'
import { formatTime } from '@/utils/format'
import type { Batch, BatchType } from '@/api/types'
import CreateBatchDialog from '@/components/admin/CreateBatchDialog.vue'

const router = useRouter()

const loading = ref(false)
const list = ref<Batch[]>([])
const page = ref(1)
const pageSize = ref(12)
const total = ref(0)

const createVisible = ref(false)

const filter = ref({
  batch_type: '',
  status: '',
  keyword: '',
})

async function load() {
  loading.value = true
  try {
    const res = await listBatches({
      batch_type:
        (filter.value.batch_type || undefined) as BatchType | undefined,
      page: page.value,
      page_size: pageSize.value,
    })
    // 后端默认只返回有效批次（is_deleted=0），并按日期倒序；这里再兜底排序一次
    list.value = res.items.sort(
      (a, b) =>
        b.batch_date.localeCompare(a.batch_date) ||
        b.batch_id - a.batch_id,
    )
    total.value = res.total
  } finally {
    loading.value = false
  }
}

const filtered = computed(() => {
  // 后端列表仅支持 batch_type 过滤；status/keyword 在本地过滤
  const kw = filter.value.keyword.trim()
  return list.value.filter((b) => {
    if (filter.value.status && b.status !== filter.value.status) return false
    if (kw && !b.batch_name.includes(kw)) return false
    return true
  })
})

function onPageChange(p: number) {
  page.value = p
  load()
}

function openDashboard(b: Batch) {
  router.push({
    path: '/dashboard',
    query: { batch_id: String(b.batch_id) },
  })
}

async function onClose(b: Batch) {
  try {
    await ElMessageBox.confirm(
      `确认结束批次「${b.batch_name}」？结束后为只读，可重新打开。`,
      '结束批次',
      { type: 'warning', confirmButtonText: '结束', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await closeBatch(b.batch_id, '队长')
  ElMessage.success('批次已结束')
  load()
}

async function onReopen(b: Batch) {
  try {
    await ElMessageBox.confirm(
      `确认重新打开批次「${b.batch_name}」？打开后可继续清点与提交。`,
      '重新打开批次',
      { type: 'info', confirmButtonText: '重新打开', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await reopenBatch(b.batch_id)
  ElMessage.success('批次已重新打开')
  load()
}

async function onDelete(b: Batch) {
  try {
    await ElMessageBox.confirm(
      `确认删除批次「${b.batch_name}」？空批次将直接删除，非空批次需进一步确认级联删除。`,
      '删除批次',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  // 空批次：硬删；非空：后端返回 4095，由全局处理器弹级联确认并 force=1 重试
  const res = await deleteBatch(b.batch_id, 0)
  if (res) {
    ElMessage.success(
      res.mode === 'hard'
        ? '批次已删除'
        : `批次及其 ${res.device_count} 条记录、${res.claim_count} 个认领已删除`,
    )
    load()
  }
}

onMounted(load)
</script>

<style scoped lang="scss">
.batch-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 16px;
}
.batch-card {
  &__header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
  }
  &__name {
    font-weight: 600;
    font-size: 15px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 160px;
  }
  &__info {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  &__footer {
    margin-top: 14px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
}
.info-row {
  display: flex;
  font-size: 13px;
  &__label {
    width: 72px;
    color: var(--el-text-color-secondary);
  }
}
</style>
