<template>
  <div class="multi-photo">
    <div
      v-for="(p, idx) in previews"
      :key="p.url"
      class="multi-photo__item"
      @click="preview(idx)"
    >
      <img :src="p.url" alt="照片" />
      <span
        v-if="!disabled"
        class="multi-photo__del"
        @click.stop="remove(idx)"
      >×</span>
    </div>
    <div
      v-if="!disabled && files.length < max"
      class="multi-photo__add"
      @click="cameraInput?.click()"
    >
      <span class="multi-photo__plus">📷</span>
      <span class="multi-photo__tip">拍照</span>
    </div>
    <div
      v-if="!disabled && files.length < max"
      class="multi-photo__add multi-photo__add--album"
      @click="albumInput?.click()"
    >
      <span class="multi-photo__plus">🖼️</span>
      <span class="multi-photo__tip">相册</span>
    </div>

    <input
      ref="cameraInput"
      class="multi-photo__file"
      type="file"
      accept="image/*"
      capture="environment"
      @change="onChange($event)"
    />
    <input
      ref="albumInput"
      class="multi-photo__file"
      type="file"
      accept="image/*"
      @change="onChange($event)"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { showImagePreview } from 'vant'
import { compressImage, toLocalUrl } from '../../utils/compress'

const props = withDefaults(
  defineProps<{
    modelValue?: Array<File | Blob>
    max?: number
    disabled?: boolean
  }>(),
  { modelValue: () => [], max: 6, disabled: false },
)

const emit = defineEmits<{
  (e: 'update:modelValue', files: Array<File | Blob>): void
}>()

const cameraInput = ref<HTMLInputElement | null>(null)
const albumInput = ref<HTMLInputElement | null>(null)
const files = ref<Array<File | Blob>>([...props.modelValue])
const previews = ref<Array<{ url: string }>>([])

// 初始化预览（外部初始传入文件时）
;[...props.modelValue].forEach((f) => previews.value.push({ url: toLocalUrl(f) }))

const canAdd = computed(() => files.value.length < props.max)

async function onChange(ev: Event) {
  const target = ev.target as HTMLInputElement
  const raw = target.files?.[0]
  target.value = ''
  if (!raw || !canAdd.value) return
  const compressed = await compressImage(raw)
  files.value.push(compressed)
  previews.value.push({ url: toLocalUrl(compressed) })
  emit('update:modelValue', files.value)
}

function remove(idx: number) {
  const p = previews.value[idx]
  if (p) URL.revokeObjectURL(p.url)
  files.value.splice(idx, 1)
  previews.value.splice(idx, 1)
  emit('update:modelValue', files.value)
}

function preview(idx: number) {
  showImagePreview({
    images: previews.value.map((p) => p.url),
    startPosition: idx,
  })
}
</script>

<style scoped lang="scss">
.multi-photo {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;

  &__file {
    display: none;
  }

  &__item,
  &__add {
    position: relative;
    width: 72px;
    height: 72px;
    border-radius: 8px;
    overflow: hidden;
  }

  &__item {
    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
    }
  }

  &__del {
    position: absolute;
    top: 0;
    right: 0;
    width: 20px;
    height: 20px;
    line-height: 18px;
    text-align: center;
    background: rgba(0, 0, 0, 0.55);
    color: #fff;
    border-bottom-left-radius: 8px;
    font-size: 14px;
  }

  &__add {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    border: 1px dashed #c8c9cc;
    color: #969799;
    background: #f7f8fa;

    &--album {
      border-style: solid;
    }
  }

  &__plus {
    font-size: 22px;
  }

  &__tip {
    font-size: 12px;
    margin-top: 2px;
  }
}
</style>
