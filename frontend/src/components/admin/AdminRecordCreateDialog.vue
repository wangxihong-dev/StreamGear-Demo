<template>
  <el-dialog
    v-model="visible"
    title="新增设备"
    width="600px"
    :close-on-click-modal="false"
    @closed="onClosed"
  >
    <el-alert
      v-if="!batchId"
      title="当前无可用批次"
      type="error"
      :closable="false"
      show-icon
      description="请先在「批次管理」中创建批次后再新增设备。"
      class="create__no-batch"
    />

    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="96px"
      @submit.prevent
    >
      <el-form-item label="资产编号" prop="asset_no">
        <el-input
          v-model="form.asset_no"
          placeholder="有编号填写；留空 = 无码登记"
        />
      </el-form-item>
      <el-form-item label="资产类型" prop="asset_type">
        <el-select
          v-model="form.asset_type"
          filterable
          allow-create
          default-first-option
          placeholder="选择或输入类型"
          style="width: 100%"
        >
          <el-option
            v-for="t in typeOptions"
            :key="t.dict_id"
            :label="t.type_name"
            :value="t.type_name"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="资产名称" prop="asset_name">
        <el-autocomplete
          v-model="form.asset_name"
          :fetch-suggestions="fetchNames"
          placeholder="请输入资产名称"
          value-key="value"
          style="width: 100%"
        />
      </el-form-item>
      <el-form-item label="品牌">
        <el-input v-model="form.brand" placeholder="选填" />
      </el-form-item>
      <el-form-item label="SKU">
        <el-input v-model="form.sku" placeholder="选填" />
      </el-form-item>

      <el-form-item label="标签/设备照">
        <el-upload
          :auto-upload="false"
          :show-file-list="false"
          accept="image/*"
          :on-change="onTagChange"
        >
          <div v-if="tagPreview" class="photo-thumb">
            <el-image :src="tagPreview" fit="cover" class="photo-thumb__img" />
          </div>
          <el-button v-else size="small">选择照片（选填）</el-button>
        </el-upload>
        <el-button
          v-if="tagPreview"
          link
          type="danger"
          @click="removeTag"
        >
          移除照片
        </el-button>
      </el-form-item>

      <el-form-item label="是否损坏">
        <el-switch
          v-model="damaged"
          :active-value="1"
          :inactive-value="0"
          active-text="损坏"
        />
      </el-form-item>

      <template v-if="form.is_damaged === 1">
        <el-form-item label="损坏描述" required>
          <el-input
            v-model="form.damage_desc"
            type="textarea"
            :rows="2"
            placeholder="请描述损坏情况（必填）"
          />
        </el-form-item>
        <el-form-item label="损坏照片" required>
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            multiple
            :on-change="onDamageChange"
          >
            <el-button size="small">添加损坏照片（≥1）</el-button>
          </el-upload>
          <div class="photo-row">
            <div v-for="(u, i) in damagePreviews" :key="i" class="photo-thumb">
              <el-image :src="u" fit="cover" class="photo-thumb__img" />
              <el-button
                link
                type="danger"
                class="photo-thumb__rm"
                @click="removeDamage(i)"
              >
                移除
              </el-button>
            </div>
          </div>
        </el-form-item>
      </template>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button
        type="primary"
        :loading="saving"
        :disabled="!batchId"
        @click="onSubmit"
      >
        保存
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * F-19 后台手动新增设备（api-contract 18.1）：
 * 支持 multipart（标签/设备照、损坏照片）与纯文本两种形态；
 * 编号留空 = 无码（类型/名称必填）；损坏需描述 + ≥1 损坏照片；
 * 无批次/批次已结束按错误码提示（4000/4230）。
 */
import { computed, ref, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { adminCreateRecord } from '@/api/adminRecords'
import {
  searchAssetTypes,
  autocompleteAssetNames,
} from '@/api/assetTypes'
import { ApiError } from '@/api/http'
import { ErrorCode, type AssetTypeItem } from '@/api/types'
import { compressImage } from '@/utils/compress'

const props = defineProps<{
  modelValue: boolean
  roomId: number
  batchId: number | null
}>()
const emit = defineEmits<{
  'update:modelValue': [v: boolean]
  saved: []
}>()

const visible = ref(props.modelValue)
const saving = ref(false)
const formRef = ref<FormInstance>()
const typeOptions = ref<AssetTypeItem[]>([])

const form = ref({
  asset_no: '',
  asset_type: '',
  asset_name: '',
  brand: '',
  sku: '',
  is_damaged: 0 as 0 | 1,
  damage_desc: '',
})
const damaged = computed({
  get: () => form.value.is_damaged,
  set: (v: number | string | boolean) => {
    form.value.is_damaged = v === 1 ? 1 : 0
  },
})

const tagFile = ref<File | null>(null)
const tagPreview = ref('')
const damageFiles = ref<File[]>([])
const damagePreviews = ref<string[]>([])

const rules: FormRules = {
  asset_type: [{ required: true, message: '请填写资产类型', trigger: 'change' }],
  asset_name: [{ required: true, message: '请填写资产名称', trigger: 'blur' }],
}

async function loadTypes() {
  const res = await searchAssetTypes({ enabled_only: 1 })
  typeOptions.value = res.items
}

async function fetchNames(
  query: string,
  cb: (arr: Array<{ value: string }>) => void,
) {
  if (!form.value.asset_type) {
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

function validateImage(file: File): boolean {
  if (file.type && !file.type.startsWith('image/')) {
    ElMessage.error('仅支持图片文件')
    return false
  }
  if (file.size > 12 * 1024 * 1024) {
    ElMessage.error('单张图片不能超过 12MB')
    return false
  }
  return true
}

function onTagChange(f: { raw?: File }) {
  const raw = f.raw
  if (!raw || !validateImage(raw)) return
  tagFile.value = raw
  tagPreview.value = URL.createObjectURL(raw)
}
function removeTag() {
  tagFile.value = null
  if (tagPreview.value) URL.revokeObjectURL(tagPreview.value)
  tagPreview.value = ''
}

function onDamageChange(f: { raw?: File }) {
  const raw = f.raw
  if (!raw || !validateImage(raw)) return
  damageFiles.value.push(raw)
  damagePreviews.value.push(URL.createObjectURL(raw))
}
function removeDamage(i: number) {
  if (damagePreviews.value[i]) URL.revokeObjectURL(damagePreviews.value[i])
  damageFiles.value.splice(i, 1)
  damagePreviews.value.splice(i, 1)
}

watch(
  () => props.modelValue,
  (v) => {
    visible.value = v
    if (v) {
      form.value = {
        asset_no: '',
        asset_type: '',
        asset_name: '',
        brand: '',
        sku: '',
        is_damaged: 0,
        damage_desc: '',
      }
      tagFile.value = null
      tagPreview.value = ''
      damageFiles.value = []
      damagePreviews.value = []
      loadTypes()
    }
  },
)

watch(visible, (v) => emit('update:modelValue', v))

async function onSubmit() {
  if (!formRef.value || !props.batchId) return
  const batchId = props.batchId
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    if (form.value.is_damaged === 1) {
      if (!form.value.damage_desc.trim()) {
        ElMessage.warning('请填写损坏描述')
        return
      }
      if (damageFiles.value.length === 0) {
        ElMessage.warning('损坏需至少 1 张损坏照片')
        return
      }
    }
    saving.value = true
    try {
      const compressedTag = tagFile.value
        ? await compressImage(tagFile.value)
        : undefined
      const compressedDamage = await Promise.all(
        damageFiles.value.map(compressImage),
      )
      await adminCreateRecord(props.roomId, {
        batch_id: batchId,
        asset_no: form.value.asset_no.trim() || undefined,
        asset_type: form.value.asset_type.trim(),
        asset_name: form.value.asset_name.trim(),
        brand: form.value.brand.trim() || undefined,
        sku: form.value.sku.trim() || undefined,
        is_damaged: form.value.is_damaged,
        damage_desc:
          form.value.is_damaged === 1
            ? form.value.damage_desc.trim()
            : undefined,
        file: compressedTag,
        damage_files: compressedDamage.length
          ? compressedDamage
          : undefined,
      })
      ElMessage.success('设备已新增')
      visible.value = false
      emit('saved')
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.code === ErrorCode.BATCH_CLOSED) {
          ElMessage.error('批次已结束，无法新增设备')
        } else {
          ElMessage.error(e.message)
        }
      }
    } finally {
      saving.value = false
    }
  })
}

function onClosed() {
  formRef.value?.resetFields()
  if (tagPreview.value) URL.revokeObjectURL(tagPreview.value)
  damagePreviews.value.forEach((u) => URL.revokeObjectURL(u))
  tagPreview.value = ''
  damagePreviews.value = []
}
</script>

<style scoped lang="scss">
.create__no-batch {
  margin-bottom: 12px;
}
.photo-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 8px;
}
.photo-thumb {
  position: relative;
  width: 84px;
  &__img {
    width: 84px;
    height: 84px;
    border-radius: 6px;
    border: 1px solid var(--el-border-color-lighter);
  }
  &__rm {
    margin-top: 2px;
    font-size: 12px;
  }
}
</style>
