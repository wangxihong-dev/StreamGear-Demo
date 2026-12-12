<template>
  <el-dialog
    v-model="visible"
    :title="record?.status === 'uncertain' ? '补录 / 确认待确认编号' : '后台补录记录'"
    width="560px"
    @closed="onClosed"
  >
    <el-form label-width="92px" v-if="form">
      <el-form-item label="房间">
        <span>{{ record?.room_name }} · {{ record?.photographer_name }} · {{ record?.shot_at }}</span>
      </el-form-item>
      <el-form-item label="资产编号">
        <el-input
          v-model="form.asset_no"
          placeholder="无码设备可留空"
          :disabled="record?.status === 'no_code'"
        />
      </el-form-item>
      <el-form-item label="资产类型" required>
        <el-select
          v-model="form.asset_type"
          filterable
          allow-create
          default-first-option
          placeholder="选择或输入类型"
          style="width: 100%"
          @change="onTypeChange"
        >
          <el-option
            v-for="t in typeOptions"
            :key="t.dict_id"
            :label="t.type_name"
            :value="t.type_name"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="资产名称" required>
        <el-autocomplete
          v-model="form.asset_name"
          :fetch-suggestions="fetchNames"
          placeholder="请输入资产名称"
          style="width: 100%"
          value-key="value"
        />
      </el-form-item>
      <el-form-item label="品牌">
        <el-input v-model="form.brand" placeholder="选填" />
      </el-form-item>
      <el-form-item label="SKU">
        <el-input v-model="form.sku" placeholder="选填" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSave">保存补录</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * 后台记录补录弹窗（8.6 admin 分支；uncertain 记录补编号后同样走 8.6，
 * 后端会按编号查重并清待补录标记）。
 */
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { updateRecord } from '@/api/records'
import { searchAssetTypes, autocompleteAssetNames } from '@/api/assetTypes'
import { ApiError } from '@/api/http'
import { ErrorCode, type DeviceRecord } from '@/api/types'

const props = defineProps<{ modelValue: boolean; record: DeviceRecord | null }>()
const emit = defineEmits<{
  'update:modelValue': [v: boolean]
  saved: []
}>()

const visible = ref(props.modelValue)
const saving = ref(false)
const form = ref<{
  asset_no: string
  asset_type: string
  asset_name: string
  brand: string
  sku: string
} | null>(null)
const typeOptions = ref<Array<{ dict_id: number; type_name: string }>>([])

watch(
  () => props.modelValue,
  async (v) => {
    visible.value = v
    if (v && props.record) {
      form.value = {
        asset_no: props.record.asset_no || '',
        asset_type: props.record.asset_type || '',
        asset_name: props.record.asset_name || '',
        brand: props.record.brand || '',
        sku: props.record.sku || '',
      }
      const res = await searchAssetTypes({ enabled_only: 1 })
      typeOptions.value = res.items
    }
  },
)

watch(visible, (v) => emit('update:modelValue', v))

function onTypeChange() {
  // 类型变更后名称补全随类型联动（fetchNames 自动用当前类型）
}

async function fetchNames(query: string, cb: (arr: Array<{ value: string }>) => void) {
  if (!form.value?.asset_type) {
    cb([])
    return
  }
  try {
    const res = await autocompleteAssetNames({
      asset_type: form.value.asset_type,
      keyword: query,
      limit: 10,
    })
    cb(res.items.map((v) => ({ value: v })))
  } catch {
    cb([])
  }
}

async function onSave() {
  if (!props.record || !form.value) return
  if (!form.value.asset_type.trim()) {
    ElMessage.warning('请填写资产类型')
    return
  }
  if (!form.value.asset_name.trim()) {
    ElMessage.warning('请填写资产名称')
    return
  }
  saving.value = true
  try {
    await updateRecord(props.record.record_id, {
      operator_name: '队长',
      asset_no: form.value.asset_no.trim() || undefined,
      asset_type: form.value.asset_type.trim(),
      asset_name: form.value.asset_name.trim(),
      brand: form.value.brand.trim(),
      sku: form.value.sku.trim(),
    })
    ElMessage.success('补录已保存')
    visible.value = false
    emit('saved')
  } catch (e) {
    if (e instanceof ApiError && e.code === ErrorCode.HARD_DUPLICATE) {
      ElMessage.error('该编号已存在：' + e.message)
    } else if (e instanceof ApiError) {
      ElMessage.error(e.message)
    }
  } finally {
    saving.value = false
  }
}

function onClosed() {
  form.value = null
}
</script>
