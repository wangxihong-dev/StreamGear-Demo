<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :close-on-click-overlay="false"
    :style="{ maxHeight: '88%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="edit" v-if="record">
      <div class="edit__title">编辑设备信息</div>

      <!-- 编号：无码记录无编号，不展示（无码设备不参与编号查重） -->
      <van-field
        v-if="record.asset_no !== null"
        v-model="assetNo"
        label="资产编号"
        placeholder="修改编号后将重新校验重复"
        inputmode="numeric"
        class="edit__field"
      />

      <div class="edit__label">资产类型</div>
      <van-cell
        class="edit__field"
        :title="assetType || '请选择资产类型'"
        :class="{ 'edit__placeholder': !assetType }"
        is-link
        @click="typePicker = true"
      />

      <van-field
        v-model="assetName"
        label="资产名称"
        placeholder="请输入资产名称"
        class="edit__field"
      />
      <van-field v-model="brand" label="品牌" placeholder="选填" class="edit__field" />
      <van-field v-model="sku" label="SKU" placeholder="选填" class="edit__field" />

      <div class="edit__bar">
        <van-button block round @click="emit('update:show', false)">取消</van-button>
        <van-button block round type="primary" :loading="submitting" :disabled="!canSave" @click="onSave">
          保存
        </van-button>
      </div>

      <AssetTypePicker v-model:show="typePicker" :model-value="assetType" @confirm="(n: string) => (assetType = n)" />
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import type { DeviceRecord } from '../../api/types'
import AssetTypePicker from './AssetTypePicker.vue'

export interface EditPayload {
  asset_no?: string
  asset_type?: string
  asset_name?: string
  brand?: string
  sku?: string
}

const props = defineProps<{
  show: boolean
  record: DeviceRecord | null
  submitting?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'save', payload: EditPayload): void
}>()

const assetNo = ref('')
const assetType = ref('')
const assetName = ref('')
const brand = ref('')
const sku = ref('')
const typePicker = ref(false)

watch(
  () => props.show,
  (v) => {
    if (v && props.record) {
      assetNo.value = props.record.asset_no ?? ''
      assetType.value = props.record.asset_type ?? ''
      assetName.value = props.record.asset_name ?? ''
      brand.value = props.record.brand ?? ''
      sku.value = props.record.sku ?? ''
    }
  },
)

const canSave = () => assetType.value.trim().length > 0 && assetName.value.trim().length > 0

function onSave() {
  if (!props.record) return
  if (!canSave()) return
  const r = props.record
  const payload: EditPayload = {}
  if (r.asset_no !== null && assetNo.value.trim() !== (r.asset_no ?? '')) {
    payload.asset_no = assetNo.value.trim()
  }
  if (assetType.value.trim() !== r.asset_type) payload.asset_type = assetType.value.trim()
  if (assetName.value.trim() !== r.asset_name) payload.asset_name = assetName.value.trim()
  if (brand.value.trim() !== (r.brand ?? '')) payload.brand = brand.value.trim()
  if (sku.value.trim() !== (r.sku ?? '')) payload.sku = sku.value.trim()
  emit('save', payload)
}
</script>

<style scoped lang="scss">
.edit {
  padding: 18px 16px calc(20px + env(safe-area-inset-bottom));

  &__title {
    font-size: 17px;
    font-weight: 700;
    margin-bottom: 12px;
  }

  &__label {
    font-size: 14px;
    margin: 6px 2px 8px;
  }

  &__field {
    margin-bottom: 10px;
    border: 1px solid #ebedf0;
    border-radius: 8px;
  }

  &__placeholder {
    color: #c8c9cc;
  }

  &__bar {
    display: flex;
    gap: 10px;
    margin-top: 16px;
    .van-button {
      flex: 1;
      height: 48px;
    }
  }
}
</style>
