<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :close-on-click-overlay="false"
    :style="{ height: '94%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="nocode">
      <div class="nocode__head">
        <span class="nocode__title">无码设备登记</span>
        <van-icon v-if="!submitting" name="cross" size="20" @click="emit('update:show', false)" />
      </div>

      <div class="nocode__body">
        <!-- 设备照片（必填 1 张） -->
        <div class="nocode__label">设备照片 <b class="req">*</b></div>
        <MultiPhotoInput v-if="show" :disabled="submitting" @preparing="devicePreparing = $event" v-model="deviceFiles" :max="1" />

        <!-- 资产类型（必填） -->
        <div class="nocode__label">资产类型 <b class="req">*</b></div>
        <van-cell
          class="nocode__cell"
          :title="assetType || '请选择资产类型'"
          :class="{ 'nocode__placeholder': !assetType }"
          is-link
          @click="typePicker = true"
        />

        <!-- 资产名称（必填，自动补全） -->
        <div class="nocode__label">资产名称 <b class="req">*</b></div>
        <div class="nocode__name">
          <van-field
            v-model="assetName"
            placeholder="如：圆刚 GC553 采集卡"
            class="nocode__cell"
            @update:model-value="onNameInput"
            @focus="showSug = true"
          />
          <div v-if="showSug && suggestions.length" class="nocode__sug">
            <div
              v-for="s in suggestions"
              :key="s"
              class="nocode__sug-item"
              @click="pickName(s)"
            >{{ s }}</div>
          </div>
        </div>

        <!-- 品牌 / SKU（选填） -->
        <van-field v-model="brand" label="品牌" placeholder="选填" class="nocode__gap" />
        <van-field v-model="sku" label="SKU" placeholder="选填" class="nocode__gap" />

        <!-- 损坏勾选（损坏与状态正交） -->
        <van-cell class="nocode__damage-switch" title="该设备已损坏" center>
          <template #right-icon>
            <van-switch v-model="isDamaged" />
          </template>
        </van-cell>

        <div v-if="isDamaged" class="nocode__damage-box">
          <div class="nocode__label">损坏描述 <b class="req">*</b></div>
          <van-field
            v-model="damageDesc"
            type="textarea"
            rows="2"
            placeholder="口语化描述，如：灯罩破裂、灯珠不亮"
            class="nocode__cell"
          />
          <div class="nocode__label">损坏部位照片 <b class="req">*</b>（至少 1 张）</div>
          <MultiPhotoInput v-if="show" :disabled="submitting" @preparing="damagePreparing = $event" v-model="damageFiles" :max="6" />
        </div>
      </div>

      <div class="nocode__bar">
        <van-button block round :disabled="!canSave" type="primary" :loading="submitting" @click="onSave">
          保存无码记录
        </van-button>
        <div class="nocode__bar-hint">
          <template v-if="missingHint">{{ missingHint }}</template>
          <template v-else>信息已齐全，可以保存</template>
        </div>
      </div>

      <AssetTypePicker v-model:show="typePicker" :model-value="assetType" @confirm="onTypeConfirm" />
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { autocompleteAssetNames } from '../../api/assetTypes'
import { debounce } from '../../utils/format'
import MultiPhotoInput from './MultiPhotoInput.vue'
import AssetTypePicker from './AssetTypePicker.vue'

export interface NoCodePayload {
  deviceFile: File | Blob
  asset_type: string
  asset_name: string
  brand?: string
  sku?: string
  is_damaged: boolean
  damage_desc?: string
  damage_files: Array<File | Blob>
}

const props = defineProps<{
  show: boolean
  prefillFile?: File | Blob | null
  submitting?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'save', payload: NoCodePayload): void
}>()

const devicePreparing = ref(false)
const damagePreparing = ref(false)
const deviceFiles = ref<Array<File | Blob>>([])
const damageFiles = ref<Array<File | Blob>>([])
const assetType = ref('')
const assetName = ref('')
const brand = ref('')
const sku = ref('')
const isDamaged = ref(false)
const damageDesc = ref('')
const typePicker = ref(false)
const suggestions = ref<string[]>([])
const showSug = ref(false)

// 每次打开时初始化（橙分支带入最后一张照片作为设备照，可重拍替换）
watch(
  () => props.show,
  (v) => {
    if (v) {
      deviceFiles.value = props.prefillFile ? [props.prefillFile] : []
      damageFiles.value = []
      assetType.value = ''
      assetName.value = ''
      brand.value = ''
      sku.value = ''
      isDamaged.value = false
      damageDesc.value = ''
      suggestions.value = []
    }
  },
)

function onTypeConfirm(name: string) {
  assetType.value = name
  assetName.value = ''
  suggestions.value = []
}

const fetchSuggestions = debounce(async (kw: string) => {
  if (!assetType.value) return
  try {
    const res = await autocompleteAssetNames({
      asset_type: assetType.value,
      keyword: kw,
      limit: 8,
    })
    suggestions.value = res.items
  } catch {
    suggestions.value = []
  }
}, 250)

function onNameInput(v: string) {
  showSug.value = true
  fetchSuggestions(v.trim())
}
function pickName(s: string) {
  assetName.value = s
  showSug.value = false
}

const damageOk = computed(() => {
  if (!isDamaged.value) return true
  return damageDesc.value.trim().length > 0 && damageFiles.value.length >= 1
})

const baseOk = computed(
  () =>
    deviceFiles.value.length >= 1 &&
    assetType.value.trim().length > 0 &&
    assetName.value.trim().length > 0,
)

const canSave = computed(() => !devicePreparing.value && !damagePreparing.value && baseOk.value && damageOk.value)

const missingHint = computed(() => {
  if (deviceFiles.value.length < 1) return '请拍摄 1 张设备照片'
  if (!assetType.value.trim()) return '请选择资产类型'
  if (!assetName.value.trim()) return '请填写资产名称'
  if (isDamaged.value && !damageDesc.value.trim()) return '请填写损坏描述'
  if (isDamaged.value && damageFiles.value.length < 1) return '请至少上传 1 张损坏照片'
  return ''
})

function onSave() {
  if (!canSave.value) return
  const payload: NoCodePayload = {
    deviceFile: deviceFiles.value[0],
    asset_type: assetType.value.trim(),
    asset_name: assetName.value.trim(),
    brand: brand.value.trim() || undefined,
    sku: sku.value.trim() || undefined,
    is_damaged: isDamaged.value,
    damage_desc: isDamaged.value ? damageDesc.value.trim() : undefined,
    damage_files: isDamaged.value ? damageFiles.value : [],
  }
  emit('save', payload)
}
</script>

<style scoped lang="scss">
.nocode {
  display: flex;
  flex-direction: column;
  height: 100%;

  &__head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 16px;
    border-bottom: 1px solid #f2f3f5;
  }

  &__title {
    font-size: 17px;
    font-weight: 700;
  }

  &__body {
    flex: 1;
    overflow-y: auto;
    padding: 12px 16px;
  }

  &__label {
    font-size: 14px;
    color: #323233;
    margin: 14px 0 8px;
    .req {
      color: #ee0a24;
    }
  }

  &__cell {
    border: 1px solid #ebedf0;
    border-radius: 8px;
  }

  &__placeholder {
    color: #c8c9cc;
  }

  &__gap {
    margin-top: 10px;
    border: 1px solid #ebedf0;
    border-radius: 8px;
  }

  &__name {
    position: relative;
  }

  &__sug {
    position: absolute;
    z-index: 5;
    left: 0;
    right: 0;
    top: 100%;
    background: #fff;
    border: 1px solid #ebedf0;
    border-radius: 0 0 8px 8px;
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.08);
  }

  &__sug-item {
    padding: 10px 14px;
    font-size: 14px;
    border-top: 1px solid #f7f8fa;
    &:active {
      background: #f2f3f5;
    }
  }

  &__damage-switch {
    margin-top: 14px;
    border: 1px solid #ebedf0;
    border-radius: 8px;
  }

  &__damage-box {
    margin-top: 10px;
    padding: 4px 10px 12px;
    background: #fff7f7;
    border-radius: 8px;
  }

  &__bar {
    padding: 10px 16px calc(14px + env(safe-area-inset-bottom));
    border-top: 1px solid #f2f3f5;
    .van-button {
      height: 50px;
      font-size: 16px;
    }
  }

  &__bar-hint {
    text-align: center;
    font-size: 12px;
    color: #969799;
    margin-top: 8px;
  }
}
</style>
