<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :close-on-click-overlay="false"
    :style="{ maxHeight: '92%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="yellow">
      <div class="yellow__title">
        <van-tag type="warning" size="large">待确认</van-tag>
        <span>编号疑似，请对照照片确认</span>
      </div>

      <!-- 放大标签照片，可点击查看大图 -->
      <img
        v-if="photo"
        :src="photoUrl(photo)"
        class="yellow__photo"
        alt="标签照片"
        @click="previewPhoto"
      />

      <!-- 疑似位字符条：逐字符展示，疑似位高亮 -->
      <div class="yellow__chars">
        <span
          v-for="(ch, i) in chars"
          :key="i"
          class="yellow__char"
          :class="{ 'yellow__char--suspect': suspect.includes(i) }"
        >{{ ch }}</span>
      </div>
      <div v-if="suspect.length" class="yellow__hint">橙色高亮位为识别不确定的字符</div>

      <van-field
        v-model="assetNo"
        label="资产编号"
        placeholder="请核对并输入编号"
        input-align="left"
        type="text"
        inputmode="numeric"
        class="yellow__field"
        clearable
      />

      <div class="yellow__btns">
        <van-button block round class="yellow__retake" @click="emit('retake')">重拍</van-button>
        <van-button block round type="primary" class="yellow__ok" :loading="submitting" @click="onSubmit">
          确认编号
        </van-button>
      </div>
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { showImagePreview, showToast } from 'vant'
import { photoUrl } from '../../utils/format'

const props = defineProps<{
  show: boolean
  initial: string
  suspect: number[]
  photo: string | null
  submitting?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'submit', assetNo: string): void
  (e: 'retake'): void
}>()

const assetNo = ref(props.initial)

watch(
  () => props.show,
  (v) => {
    if (v) assetNo.value = props.initial
  },
)

const chars = ref<string[]>([])
watch(
  () => props.initial,
  (v) => {
    chars.value = (v || '').split('')
  },
  { immediate: true },
)

function previewPhoto() {
  if (props.photo) showImagePreview([photoUrl(props.photo)])
}

function onSubmit() {
  const v = assetNo.value.trim()
  if (!v) { showToast('请先填写资产编号'); return }
  emit('submit', v)
}
</script>

<style scoped lang="scss">
.yellow {
  padding: 16px 16px calc(18px + env(safe-area-inset-bottom));

  &__title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 12px;
  }

  &__photo {
    width: 100%;
    max-height: 42vh;
    object-fit: contain;
    background: #f7f8fa;
    border-radius: 10px;
    margin-bottom: 12px;
  }

  &__chars {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 6px;
  }

  &__char {
    min-width: 28px;
    height: 36px;
    line-height: 36px;
    text-align: center;
    font-size: 18px;
    font-weight: 700;
    font-family: 'Courier New', monospace;
    border-radius: 6px;
    background: #f0f9eb;
    color: #07c160;

    &--suspect {
      background: rgba(255, 151, 0, 0.2);
      color: #ee6a00;
      outline: 2px dashed #ff9700;
    }
  }

  &__hint {
    font-size: 12px;
    color: #ff9700;
    margin-bottom: 10px;
  }

  &__field {
    border: 1px solid #ebedf0;
    border-radius: 8px;
    margin-bottom: 16px;
    :deep(input) {
      font-size: 18px;
      letter-spacing: 1px;
    }
  }

  &__btns {
    display: flex;
    gap: 10px;
  }

  &__retake {
    flex: 1;
    height: 48px;
  }

  &__ok {
    flex: 1.4;
    height: 48px;
  }
}
</style>
