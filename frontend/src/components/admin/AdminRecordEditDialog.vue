<template>
  <el-dialog
    v-model="visible"
    title="编辑补全"
    width="600px"
    :close-on-click-modal="false"
    @closed="onClosed"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="96px"
      @submit.prevent
    >
      <el-form-item label="资产编号">
        <el-input
          v-model="form.asset_no"
          placeholder="留空 = 无码"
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

      <!-- 标签/设备照：可更换/补传，不支持单独移除（契约仅 tag_file） -->
      <el-form-item label="标签/设备照">
        <div class="photo-row">
          <div v-if="tagDisplay" class="photo-thumb">
            <el-image :src="tagDisplay" fit="cover" class="photo-thumb__img" />
          </div>
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onTagChange"
          >
            <el-button size="small">
              {{ tagDisplay ? '更换照片' : '补传照片' }}
            </el-button>
          </el-upload>
          <el-button
            v-if="tagChanged"
            link
            type="info"
            @click="undoTagChange"
          >
            撤销更换
          </el-button>
        </div>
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
            :on-change="onDamageAdd"
          >
            <el-button size="small">添加损坏照片</el-button>
          </el-upload>
          <div class="photo-row">
            <!-- 保留的现有损坏照片 -->
            <div
              v-for="(u, i) in keptExisting"
              :key="`e-${u}`"
              class="photo-thumb"
            >
              <el-image :src="photoUrl(u)" fit="cover" class="photo-thumb__img" />
              <el-button
                link
                type="danger"
                class="photo-thumb__rm"
                @click="removeExisting(i)"
              >
                移除
              </el-button>
            </div>
            <!-- 新增损坏照片 -->
            <div
              v-for="(u, i) in newDamagePreviews"
              :key="`n-${i}`"
              class="photo-thumb"
            >
              <el-image :src="u" fit="cover" class="photo-thumb__img" />
              <el-button
                link
                type="danger"
                class="photo-thumb__rm"
                @click="removeNew(i)"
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
      <el-button type="primary" :loading="saving" @click="onSubmit">
        保存补全
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * F-20 后台编辑补全（api-contract 18.2）：
 * 改编号/类型/名称/品牌/SKU、标记/取消损坏、损坏描述、损坏照片增删
 * （keep_damage_urls 全量保留集：默认全保留，可移除）、标签/设备照更换/补传（tag_file）。
 */
import { computed, ref, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { adminUpdateRecord } from '@/api/adminRecords'
import {
  searchAssetTypes,
  autocompleteAssetNames,
} from '@/api/assetTypes'
import { ApiError } from '@/api/http'
import {
  ErrorCode,
  type AssetTypeItem,
  type DeviceRecord,
} from '@/api/types'
import { compressImage } from '@/utils/compress'
import { photoUrl } from '@/utils/format'

const props = defineProps<{
  modelValue: boolean
  record: DeviceRecord | null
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

// 标签照：未更换时展示现有；tagChanged 为新文件
const tagChanged = ref<File | null>(null)
const tagChangedPreview = ref('')
const tagDisplay = computed(() =>
  tagChanged.value
    ? tagChangedPreview.value
    : props.record?.tag_photo_url
      ? photoUrl(props.record.tag_photo_url)
      : '',
)

// 损坏照片：保留的现有 URL（默认全保留）+ 新增文件
const keptExisting = ref<string[]>([])
const newDamageFiles = ref<File[]>([])
const newDamagePreviews = ref<string[]>([])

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
  tagChanged.value = raw
  tagChangedPreview.value = URL.createObjectURL(raw)
}
function undoTagChange() {
  tagChanged.value = null
  if (tagChangedPreview.value) URL.revokeObjectURL(tagChangedPreview.value)
  tagChangedPreview.value = ''
}

function onDamageAdd(f: { raw?: File }) {
  const raw = f.raw
  if (!raw || !validateImage(raw)) return
  newDamageFiles.value.push(raw)
  newDamagePreviews.value.push(URL.createObjectURL(raw))
}
function removeExisting(i: number) {
  keptExisting.value.splice(i, 1)
}
function removeNew(i: number) {
  if (newDamagePreviews.value[i]) URL.revokeObjectURL(newDamagePreviews.value[i])
  newDamageFiles.value.splice(i, 1)
  newDamagePreviews.value.splice(i, 1)
}

watch(
  () => props.modelValue,
  (v) => {
    visible.value = v
    if (v && props.record) {
      const r = props.record
      form.value = {
        asset_no: r.asset_no ?? '',
        asset_type: r.asset_type ?? '',
        asset_name: r.asset_name ?? '',
        brand: r.brand ?? '',
        sku: r.sku ?? '',
        is_damaged: r.is_damaged,
        damage_desc: r.damage_desc ?? '',
      }
      tagChanged.value = null
      tagChangedPreview.value = ''
      keptExisting.value = [...r.damage_photo_urls]
      newDamageFiles.value = []
      newDamagePreviews.value = []
      loadTypes()
    }
  },
)

watch(visible, (v) => emit('update:modelValue', v))

async function onSubmit() {
  if (!formRef.value || !props.record) return
  const record = props.record
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    if (form.value.is_damaged === 1) {
      if (!form.value.damage_desc.trim()) {
        ElMessage.warning('请填写损坏描述')
        return
      }
      if (keptExisting.value.length === 0 && newDamageFiles.value.length === 0) {
        ElMessage.warning('损坏需至少 1 张损坏照片')
        return
      }
    }
    saving.value = true
    try {
      const tagFile = tagChanged.value
        ? await compressImage(tagChanged.value)
        : undefined
      const addedDamage = await Promise.all(
        newDamageFiles.value.map(compressImage),
      )
      // 原记录有损坏照片时，发送保留集以表达移除；否则不发送
      const originalDamage = record.damage_photo_urls
      const keepUrls =
        form.value.is_damaged === 1 && originalDamage.length > 0
          ? keptExisting.value
          : undefined
      await adminUpdateRecord(record.record_id, {
        operator_name: '队长',
        asset_no: form.value.asset_no.trim(),
        asset_type: form.value.asset_type.trim(),
        asset_name: form.value.asset_name.trim(),
        brand: form.value.brand.trim(),
        sku: form.value.sku.trim(),
        is_damaged: form.value.is_damaged,
        damage_desc:
          form.value.is_damaged === 1
            ? form.value.damage_desc.trim()
            : '',
        tag_file: tagFile,
        damage_files: addedDamage.length ? addedDamage : undefined,
        keep_damage_urls: keepUrls,
      })
      ElMessage.success('补全已保存')
      visible.value = false
      emit('saved')
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.code === ErrorCode.HARD_DUPLICATE) {
          ElMessage.error('该编号已存在：' + e.message)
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
  if (tagChangedPreview.value) URL.revokeObjectURL(tagChangedPreview.value)
  newDamagePreviews.value.forEach((u) => URL.revokeObjectURL(u))
  tagChangedPreview.value = ''
  newDamagePreviews.value = []
}
</script>

<style scoped lang="scss">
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
