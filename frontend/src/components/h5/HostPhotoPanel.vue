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
      :disabled="disabled || busy || !!pending"
      @compressing="onPreparing"
      @select="onPicked"
    />
    <div v-if="uploading" class="host-photo__status">
      <van-loading size="16px" /> 正在保存主机照片…
    </div>
    <div v-if="pending && !uploading" class="host-photo__retry" role="status">
      <p>{{ errorMessage }}。照片已保留。</p>
      <van-button size="small" type="primary" :disabled="disabled" @click="savePending">重试这张照片</van-button>
      <van-button size="small" @click="discardPending">移除</van-button>
    </div>
    <div v-if="items.length" class="host-photo__grid">
      <div v-for="item in items" :key="item.host_photo_id" class="host-photo__tile">
        <button class="host-photo__preview" type="button" aria-label="查看主机大图" @click="preview(item.photo_url)">
          <img :src="photoUrl(item.thumb_url || item.photo_url)" loading="lazy" decoding="async" alt="主机照片" />
        </button>
        <button v-if="canDelete(item)" type="button" class="host-photo__remove" :disabled="busy" @click="selected = item">删除照片</button>
      </div>
    </div>
    <van-dialog :show="!!selected" title="删除这张主机照片？" show-cancel-button
      confirm-button-text="删除照片" confirm-button-color="var(--sg-danger)"
      @cancel="selected = null" @confirm="removeSelected">
      <div v-if="selected" class="host-photo__confirm">
        <img :src="photoUrl(selected.thumb_url || selected.photo_url)" alt="即将删除的主机照片" />
        <p>{{ selected.shot_at }} · {{ selected.photographer_name }}</p>
      </div>
    </van-dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { showImagePreview, showToast } from 'vant'
import { deleteHostPhoto, uploadHostPhoto } from '@/api/hostPhotos'
import { ApiError } from '@/api/http'
import type { HostPhoto, PhotographerRole } from '@/api/types'
import { localDate, photoUrl } from '@/utils/format'
import { newPhotoRequestId } from '@/utils/compress'
import PhotoInput from '@/components/h5/PhotoInput.vue'

const props = defineProps<{
  saved?: HostPhoto[]
  roomId: number
  batchId?: number
  photographerRole: PhotographerRole
  photographerName: string
  disabled?: boolean
}>()

const emit = defineEmits<{
  (e: 'uploaded', item: HostPhoto): void
  (e: 'deleted', id: number): void
  (e: 'busy', busy: boolean): void
}>()
const uploading = ref(false)
const deleting = ref(false)
const busy = computed(() => uploading.value || deleting.value)
const selected = ref<HostPhoto | null>(null)
const items = computed(() => [...(props.saved ?? [])].reverse())

function canDelete(item: HostPhoto) {
  return !props.disabled && !pending.value && !preparing.value && item.photographer_name === props.photographerName && item.shot_at.slice(0, 10) === localDate()
}

async function removeSelected() {
  const item = selected.value
  selected.value = null
  if (!item || busy.value || !canDelete(item)) return
  deleting.value = true
  emit('busy', true)
  try {
    await deleteHostPhoto(item.host_photo_id, props.photographerName)
    emit('deleted', item.host_photo_id)
    showToast('主机照片已删除')
  } catch (e) {
    if (e instanceof ApiError && e.code === 4040) emit('deleted', item.host_photo_id)
    showToast(e instanceof ApiError ? e.message : '删除失败，请重试')
  } finally {
    deleting.value = false
    emit('busy', false)
  }
}

const pending = shallowRef<{ file: File; requestId: string } | null>(null)
const preparing = ref(false)
const errorMessage = ref('')
function onPreparing(value: boolean) {
  preparing.value = value
  emit('busy', value || busy.value || !!pending.value)
}
function discardPending() {
  pending.value = null
  emit('busy', false)
}
function onPicked(file: File) {
  pending.value = { file, requestId: newPhotoRequestId() }
  void savePending()
}
async function savePending() {
  if (!pending.value) return
  const { file, requestId } = pending.value
  if (busy.value || props.disabled) return
  uploading.value = true
  emit('busy', true)
  try {
    const item = await uploadHostPhoto({
      file,
      request_id: requestId,
      room_id: props.roomId,
      batch_id: props.batchId,
      photographer_role: props.photographerRole,
      photographer_name: props.photographerName,
    })
    pending.value = null
    emit('uploaded', item)
    showToast('主机照片已保存')
  } catch (e) {
    errorMessage.value = e instanceof ApiError ? e.message : '主机照片上传失败'
  } finally {
    uploading.value = false
    emit('busy', preparing.value || !!pending.value)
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

  &__preview, &__remove { display: block; width: 100%; padding: 0; border: 0; background: none; }
  &__preview img { display: block; }
  &__remove { color: var(--sg-danger); font-size: 13px; }
  &__confirm { text-align: center; padding: 16px; color: var(--sg-text-2); }
  &__confirm img { width: 112px; height: 112px; object-fit: cover; border-radius: 14px; }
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
