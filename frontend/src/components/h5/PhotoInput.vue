<template>
  <div class="photo-input">
    <!-- 隐藏的两个文件选择框：相机与相册必须是两个独立入口（微信兼容，见 architecture 13.2 第16条） -->
    <input
      ref="cameraInput"
      class="photo-input__file"
      type="file"
      accept="image/*"
      capture="environment"
      @input="picker.picked"
      @change="picker.picked"
    />
    <input
      ref="albumInput"
      class="photo-input__file"
      type="file"
      accept="image/*"
      @input="picker.picked"
      @change="picker.picked"
    />
    <van-button
      class="photo-input__camera"
      type="primary"
      block
      round
      :loading="compressing"
      loading-text="处理中…"
      :disabled="disabled"
      @click="triggerCamera"
    >
      <span class="photo-input__label">{{ cameraLabel }}</span>
    </van-button>
    <van-button
      class="photo-input__album"
      block
      round
      :disabled="disabled || compressing"
      @click="triggerAlbum"
    >
      <span class="photo-input__label">{{ albumLabel }}</span>
    </van-button>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { showToast } from 'vant'
import { usePhotoPicker } from '../../utils/photoPicker'
import { preparePhoto } from '../../utils/compress'

/** 选中的图片（已压缩）。compressing 表示正在本地压缩，父层可据此显示“处理中”。 */
const emit = defineEmits<{
  (e: 'select', file: File): void
  (e: 'compressing', value: boolean): void
}>()

const props = withDefaults(
  defineProps<{ highDefinition?: boolean; disabled?: boolean; cameraLabel?: string; albumLabel?: string }>(),
  { disabled: false, cameraLabel: '📷 拍标签', albumLabel: '🖼️ 从相册选择' },
)

const cameraInput = ref<HTMLInputElement | null>(null)
const albumInput = ref<HTMLInputElement | null>(null)
const compressing = ref(false)

let mounted = true
onBeforeUnmount(() => { mounted = false })
const picker = usePhotoPicker(onPicked)

function triggerCamera() {
  if (!props.disabled && !compressing.value) picker.open(cameraInput.value)
}
function triggerAlbum() {
  if (!props.disabled && !compressing.value) picker.open(albumInput.value)
}

defineExpose({ triggerCamera, triggerAlbum })

async function onPicked(raw: File) {
  if (compressing.value || props.disabled) return
  if (!raw.size) { showToast('读到的是空照片，请从相册重新选择'); return }
  compressing.value = true
  emit('compressing', true)
  try {
    const file = props.highDefinition && /^(image\/jpeg|image\/png)$/.test(raw.type) && raw.size <= 12 * 1024 * 1024
      ? raw : await preparePhoto(raw, props.highDefinition)
    if (mounted) emit('select', file)
  } finally {
    compressing.value = false
    emit('compressing', false)
  }
}
</script>

<style scoped lang="scss">
.photo-input {
  display: flex;
  gap: 8px;
  align-items: center;

  &__file {
    display: none;
  }

  &__camera {
    flex: 1.6;
    height: 52px;
    font-size: 17px;
    font-weight: 600;
  }

  &__album {
    flex: 1;
    height: 52px;
    font-size: 15px;
  }

  &__label {
    display: inline-block;
  }
}
</style>
