<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :close-on-click-overlay="false"
    :style="{ maxHeight: '80%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="manual">
      <div class="manual__title">手动输入资产编号</div>
      <img v-if="photoUrl" :src="photoUrl" class="manual__photo" alt="标签照片" />

      <van-field
        v-model="assetNo"
        label="资产编号"
        placeholder="请输入标签上的编号"
        type="text"
        inputmode="numeric"
        class="manual__field"
        clearable
        autofocus
      />
      <div class="manual__hint">编号通常为数字（如 2091071463）；系统会自动去除首尾空格，录入后仍会校验是否重复。</div>

      <div class="manual__btns">
        <van-button block round @click="emit('update:show', false)">取消</van-button>
        <van-button block round type="primary" :loading="submitting" @click="onSubmit">提交编号</van-button>
      </div>
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{
  show: boolean
  photoUrl: string
  retryCount: number
  submitting?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'submit', assetNo: string): void
}>()

const assetNo = ref('')

watch(
  () => props.show,
  (v) => {
    if (v) assetNo.value = ''
  },
)

function onSubmit() {
  const v = assetNo.value.trim()
  if (!v) return
  emit('submit', v)
}
</script>

<style scoped lang="scss">
.manual {
  padding: 18px 16px calc(20px + env(safe-area-inset-bottom));

  &__title {
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 12px;
  }

  &__photo {
    width: 100%;
    max-height: 30vh;
    object-fit: contain;
    background: #f7f8fa;
    border-radius: 10px;
    margin-bottom: 12px;
  }

  &__field {
    border: 1px solid #ebedf0;
    border-radius: 8px;
    :deep(input) {
      font-size: 20px;
      letter-spacing: 1px;
      font-weight: 600;
    }
  }

  &__hint {
    font-size: 12px;
    color: #969799;
    margin: 8px 2px 16px;
  }

  &__btns {
    display: flex;
    gap: 10px;
    .van-button {
      height: 48px;
      flex: 1;
    }
  }
}
</style>
