<template>
  <section class="sg-card host-photo">
    <div class="host-photo__title">主机</div>
    <p class="host-photo__hint">
      拍摄整台主机，保存高清照片。点击缩略图可查看大图。
    </p>
    <PhotoInput
      high-definition
      camera-label="拍主机"
      album-label="选择主机照片"
      :disabled="disabled || uploading"
      @select="onPicked"
    />
    <div v-if="uploading" class="host-photo__status">
      <van-loading size="16px" /> 正在保存主机照片…
    </div>
    <div v-if="items.length" class="host-photo__grid">
      <img
        v-for="item in items"
        :key="item.host_photo_id"
        :src="photoUrl(item.thumb_url)"
        alt="主机照片"
        @click="preview(item.photo_url)"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { showImagePreview, showToast } from 'vant'
import { uploadHostPhoto } from '@/api/hostPhotos'
import { ApiError } from '@/api/http'
import type { HostPhoto, PhotographerRole } from '@/api/types'
import { photoUrl } from '@/utils/format'
import PhotoInput from '@/components/h5/PhotoInput.vue'

const props = defineProps<{
  saved?: HostPhoto[]
  roomId: number
  batchId?: number
  photographerRole: PhotographerRole
  photographerName: string
  disabled?: boolean
}>()

const emit = defineEmits<{ (e: 'uploaded', item: HostPhoto): void; (e: 'busy', busy: boolean): void }>()
const uploading = ref(false)
const added = ref<HostPhoto[]>([])
const items = computed(() => [...new Map([...(props.saved ?? []), ...added.value].map(item => [item.host_photo_id, item])).values()].reverse())

async function onPicked(file: File) {
  if (uploading.value) return
  uploading.value = true
  emit('busy', true)
  try {
    const item = await uploadHostPhoto({
      file,
      room_id: props.roomId,
      batch_id: props.batchId,
      photographer_role: props.photographerRole,
      photographer_name: props.photographerName,
    })
    added.value.push(item)
    emit('uploaded', item)
    showToast('主机照片已保存')
  } catch (e) {
    showToast(e instanceof ApiError ? e.message : '主机照片上传失败，请重试')
  } finally {
    uploading.value = false
    emit('busy', false)
  }
}

function preview(url: string) {
  showImagePreview({ images: [photoUrl(url)], closeable: true })
}
</script>

<style scoped lang="scss">
.host-photo {
  margin-bottom: 12px;

  &__title {
    font-size: 17px;
    font-weight: 700;
  }

  &__hint {
    margin: 6px 0 12px;
    color: var(--sg-text-2);
    font-size: 12px;
    line-height: 1.6;
  }

  &__status {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-top: 10px;
    color: var(--sg-text-2);
    font-size: 13px;
  }

  &__grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-top: 12px;

    img {
      width: 100%;
      aspect-ratio: 1;
      object-fit: cover;
      border-radius: 8px;
      background: var(--sg-bg);
    }
  }
}
</style>
