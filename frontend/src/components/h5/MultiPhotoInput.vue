<template>
  <div class="multi-photo">
    <div
      v-for="(p, idx) in previews"
      :key="p.url"
      class="multi-photo__item"
      @click="preview(idx)"
    >
      <img :src="p.url" alt="照片" />
      <button type="button" aria-label="移除这张照片"
        v-if="!disabled"
        class="multi-photo__del"
        @click.stop="remove(idx)"
      >×</button>
    </div>
    <div
      v-if="!disabled && !preparing && files.length < max"
      class="multi-photo__add"
      @click="cameraInput?.click()"
    >
      <span class="multi-photo__plus">📷</span>
      <span class="multi-photo__tip">拍照</span>
    </div>
    <div
      v-if="!disabled && !preparing && files.length < max"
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
import { computed, onBeforeUnmount, ref, watch } from 'vue'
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
const files = computed(() => props.modelValue)
const previews = ref<Array<{ url: string }>>([])
let revision = 0
const preparing = ref(false)
function releasePreviews() {
  for (const item of previews.value) URL.revokeObjectURL(item.url)
}
watch(files, (value) => {
  revision++
  releasePreviews()
  previews.value = value.map(file => ({ url: toLocalUrl(file) }))
}, { immediate: true, flush: 'sync' })
onBeforeUnmount(() => { revision++; releasePreviews() })

async function onChange(ev: Event) {
  const target = ev.target as HTMLInputElement
  const raw = target.files?.[0]
  target.value = ''
  if (!raw || preparing.value || props.disabled || files.value.length >= props.max) return
  const current = revision
  preparing.value = true
  try {
    const compressed = await compressImage(raw)
    if (current === revision && !props.disabled) emit('update:modelValue', [...files.value, compressed])
  } finally {
    preparing.value = false
  }
}

function remove(idx: number) {
  emit('update:modelValue', files.value.filter((_, i) => i !== idx))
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
    width: 36px;
    min-height: 36px;
    border: 0;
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
