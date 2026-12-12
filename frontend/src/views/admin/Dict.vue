<template>
  <div>
    <div class="admin-toolbar">
      <h2 style="margin: 0; flex: 1">资产类型字典</h2>
    </div>

    <el-card shadow="never" class="admin-card">
      <div class="admin-toolbar">
        <el-input
          v-model="keyword"
          placeholder="搜索类型名称"
          clearable
          style="width: 200px"
          @keyup.enter="load"
        />
        <el-button type="primary" @click="load">查询</el-button>
        <el-button type="primary" plain @click="createDialog.show = true">新增类型</el-button>
        <el-button
          type="warning"
          plain
          :disabled="mergeSources.length < 2"
          @click="openMerge"
        >
          合并所选（{{ mergeSources.length }}）
        </el-button>
        <span class="dict-tip">合并需选择至少 2 项，其中一项作为目标类型</span>
      </div>

      <el-table
        :data="items"
        v-loading="loading"
        size="small"
        stripe
        :row-class-name="rowClass"
        @selection-change="onSelectionChange"
      >
        <el-table-column type="selection" width="42" :selectable="(row: AssetTypeItem) => row.enabled === 1" />
        <el-table-column label="ID" prop="dict_id" width="70" />
        <el-table-column label="类型名称" prop="type_name" min-width="160" />
        <el-table-column label="来源" width="100">
          <template #default="{ row }">{{ row.source === 'preset' ? '预置' : '现场新增' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.enabled === 1 ? 'success' : 'info'" size="small">
              {{ row.enabled === 1 ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="合并到" width="120">
          <template #default="{ row }">
            {{ targetName(row.merged_to_dict_id) || '—' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button
              link
              type="warning"
              size="small"
              :disabled="row.enabled === 0"
              @click="onDisable(row as AssetTypeItem)"
            >
              停用
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 新增类型 -->
    <el-dialog v-model="createDialog.show" title="新增资产类型" width="420px">
      <el-input v-model="createDialog.name" placeholder="请输入类型名称，如 视频矩阵" />
      <template #footer>
        <el-button @click="createDialog.show = false">取消</el-button>
        <el-button type="primary" :loading="createDialog.saving" @click="onCreate">保存</el-button>
      </template>
    </el-dialog>

    <!-- 合并 -->
    <el-dialog v-model="mergeDialog.show" title="合并资产类型" width="480px">
      <el-alert
        type="info"
        :closable="false"
        title="被合并的源类型将停用并指向目标类型；历史记录上的类型字符串不回写。"
        style="margin-bottom: 12px"
      />
      <el-form label-width="92px">
        <el-form-item label="待合并项">
          <el-tag v-for="id in mergeSources" :key="id" closable style="margin: 2px" @close="removeSource(id)">
            {{ dictName(id) }}
          </el-tag>
        </el-form-item>
        <el-form-item label="目标类型" required>
          <el-select v-model="mergeDialog.targetId" placeholder="选择保留的目标类型" style="width: 240px">
            <el-option
              v-for="t in targetCandidates"
              :key="t.dict_id"
              :label="t.type_name"
              :value="t.dict_id"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="mergeDialog.show = false">取消</el-button>
        <el-button type="primary" :loading="mergeDialog.saving" @click="onMerge">确认合并</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** F-16 字典管理（11.1~11.4）：列表（含停用/合并）、新增、停用、合并 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  searchAssetTypes,
  createAssetType,
  disableAssetType,
  mergeAssetTypes,
} from '@/api/assetTypes'
import { ApiError } from '@/api/http'
import type { AssetTypeItem } from '@/api/types'

const loading = ref(false)
const keyword = ref('')
const items = ref<AssetTypeItem[]>([])
const mergeSources = ref<number[]>([])

const createDialog = reactive<{ show: boolean; name: string; saving: boolean }>({
  show: false,
  name: '',
  saving: false,
})
const mergeDialog = reactive<{ show: boolean; targetId?: number; saving: boolean }>({
  show: false,
  targetId: undefined,
  saving: false,
})

async function load() {
  loading.value = true
  try {
    const res = await searchAssetTypes({ keyword: keyword.value || undefined, enabled_only: 0 })
    items.value = res.items
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}

function dictName(id: number | null | undefined): string {
  if (!id) return ''
  return items.value.find((t) => t.dict_id === id)?.type_name || `#${id}`
}

function targetName(id: number | null | undefined): string {
  return dictName(id)
}

function rowClass({ row }: { row: AssetTypeItem }): string {
  return row.enabled === 0 ? 'row-disabled' : ''
}

function onSelectionChange(rows: AssetTypeItem[]) {
  mergeSources.value = rows.map((r) => r.dict_id)
}

function removeSource(id: number) {
  mergeSources.value = mergeSources.value.filter((x) => x !== id)
}

const targetCandidates = computed(() =>
  items.value.filter((t) => t.enabled === 1 && mergeSources.value.includes(t.dict_id)),
)

function openMerge() {
  if (mergeSources.value.length < 2) {
    ElMessage.warning('请至少选择 2 个类型')
    return
  }
  mergeDialog.targetId = undefined
  mergeDialog.show = true
}

async function onCreate() {
  const name = createDialog.name.trim()
  if (!name) {
    ElMessage.warning('请输入类型名称')
    return
  }
  createDialog.saving = true
  try {
    await createAssetType({ type_name: name, created_by_name: '队长' })
    ElMessage.success('已新增')
    createDialog.show = false
    createDialog.name = ''
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    createDialog.saving = false
  }
}

async function onDisable(row: AssetTypeItem) {
  try {
    await ElMessageBox.confirm(
      `确认停用类型「${row.type_name}」？停用后 H5 下拉不再显示（历史记录不受影响）。`,
      '停用类型确认',
      { type: 'warning', confirmButtonText: '确认停用', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    await disableAssetType(row.dict_id)
    ElMessage.success('已停用')
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  }
}

async function onMerge() {
  if (!mergeDialog.targetId) {
    ElMessage.warning('请选择目标类型')
    return
  }
  if (!mergeSources.value.includes(mergeDialog.targetId)) {
    ElMessage.warning('目标类型必须在所选待合并项中')
    return
  }
  const sourceIds = mergeSources.value.filter((id) => id !== mergeDialog.targetId)
  if (sourceIds.length === 0) {
    ElMessage.warning('至少保留一个源类型合并到目标')
    return
  }
  const targetName = dictName(mergeDialog.targetId)
  try {
    await ElMessageBox.confirm(
      `确认将 ${sourceIds.map(dictName).join('、')} 合并到「${targetName}」？源类型将停用。`,
      '合并确认',
      { type: 'warning', confirmButtonText: '确认合并', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  mergeDialog.saving = true
  try {
    await mergeAssetTypes({
      source_ids: sourceIds,
      target_id: mergeDialog.targetId,
      operator_name: '队长',
    })
    ElMessage.success('已合并')
    mergeDialog.show = false
    mergeSources.value = []
    await load()
  } catch (e) {
    if (e instanceof ApiError) ElMessage.error(e.message)
  } finally {
    mergeDialog.saving = false
  }
}

onMounted(load)
</script>

<style scoped>
.dict-tip {
  font-size: 12px;
  color: #909399;
}
:deep(.row-disabled) {
  color: #c0c4cc;
}
</style>
