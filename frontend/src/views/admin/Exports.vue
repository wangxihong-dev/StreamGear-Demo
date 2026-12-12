<template>
  <div>
    <div class="admin-toolbar">
      <h2 style="margin: 0; flex: 1">数据导出</h2>
    </div>

    <el-card shadow="never" class="admin-card">
      <el-form label-width="110px" :model="form" v-loading="loading">
        <el-form-item label="批次">
          <el-input-number v-model="form.batch_id" :min="1" :controls="false" placeholder="默认今日集中盘点" style="width: 160px" />
          <el-button link type="primary" style="margin-left: 8px" @click="loadRooms">加载房间</el-button>
        </el-form-item>
        <el-form-item label="房间类型">
          <el-select v-model="form.room_type" placeholder="全部" clearable style="width: 160px">
            <el-option v-for="o in ROOM_TYPE_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="楼层">
          <el-input-number v-model="form.floor" :min="1" :controls="false" placeholder="全部" clearable style="width: 150px" />
        </el-form-item>
        <el-form-item label="勾选房间">
          <el-select
            v-model="form.room_ids"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="不勾选=按筛选条件导出全部"
            style="width: 420px"
          >
            <el-option
              v-for="r in roomOptions"
              :key="r.room_id"
              :label="`${r.room_name}（${r.device_count}台）`"
              :value="r.room_id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <el-alert
        type="info"
        :closable="false"
        title="单房导出为 xlsx；多房或不勾选房间时按房间盘点表导出为 zip。无码资产已合并进盘点表，其余两类清单为 xlsx。"
        style="margin: 8px 0 18px"
      />

      <el-space wrap size="large">
        <el-button type="primary" size="large" :loading="exporting === 'stocktake'" @click="doExport('stocktake')">
          按房间盘点表
        </el-button>
        <el-button size="large" :loading="exporting === 'duplicate'" @click="doExport('duplicate')">
          全批次重复编码清单
        </el-button>
        <el-button type="danger" size="large" :loading="exporting === 'damage'" @click="doExport('damage')">
          损坏清单
        </el-button>
      </el-space>
    </el-card>
  </div>
</template>

<script setup lang="ts">
/** F-14/F-15 导出：勾选房间/筛选条件，三个导出入口，blob 下载 */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { getDashboard } from '@/api/dashboard'
import { getCurrentBatch } from '@/api/batches'
import type { DashboardRow } from '@/api/types'
import {
  exportStocktake,
  exportDuplicate,
  exportDamage,
  type ExportQuery,
} from '@/api/exports'
import { ApiError } from '@/api/http'
import { ROOM_TYPE_OPTIONS } from '@/utils/format'
import type { RoomType } from '@/api/types'

const loading = ref(false)
const exporting = ref<'' | 'stocktake' | 'duplicate' | 'damage'>('')
const roomOptions = ref<DashboardRow[]>([])

const form = reactive<{
  batch_id?: number
  room_type?: RoomType
  floor?: number
  room_ids: number[]
}>({
  batch_id: undefined,
  room_type: undefined,
  floor: undefined,
  room_ids: [],
})

async function loadRooms() {
  if (!form.batch_id) {
    ElMessage.warning('请先填写批次 ID')
    return
  }
  loading.value = true
  try {
    const data = await getDashboard({ batch_id: form.batch_id })
    roomOptions.value = data.rows
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

async function doExport(kind: 'stocktake' | 'duplicate' | 'damage') {
  if (!form.batch_id) {
    ElMessage.warning('请先填写批次 ID')
    return
  }
  const query: ExportQuery = {
    batch_id: form.batch_id,
    room_type: form.room_type,
    floor: form.floor,
    room_ids: form.room_ids.length ? form.room_ids : undefined,
  }
  exporting.value = kind
  try {
    if (kind === 'stocktake') await exportStocktake(query)
    else if (kind === 'duplicate') await exportDuplicate(query)
    else await exportDamage(query)
    ElMessage.success('导出已开始下载')
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message || '导出失败')
    else ElMessage.error('导出失败，请稍后重试')
  } finally {
    exporting.value = ''
  }
}

onMounted(async () => {
  // 默认带出今日集中盘点批次
  const cur = await getCurrentBatch('full_zone').catch(() => null)
  if (cur) {
    form.batch_id = cur.batch_id
    await loadRooms()
  }
})
</script>
