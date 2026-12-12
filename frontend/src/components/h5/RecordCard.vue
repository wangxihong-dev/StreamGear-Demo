<template>
  <div class="rec" :class="{ 'rec--abnormal': abnormal }">
    <div class="rec__main" @click="emit('view')">
      <img
        v-if="thumb"
        :src="thumb" loading="lazy" decoding="async"
        class="rec__thumb"
        alt="设备照片"
      />
      <div v-else class="rec__thumb rec__thumb--empty">无图</div>

      <div class="rec__info">
        <div class="rec__line1">
          <span class="rec__no">{{ record.asset_no || record.asset_name || '无码设备' }}</span>
        </div>
        <div v-if="record.asset_no" class="rec__line2">{{ record.asset_name || record.asset_type }}</div>
        <div class="rec__line3">
          <span>{{ record.asset_type }}</span>
          <span v-if="record.brand" class="rec__brand">{{ record.brand }}</span>
          <span class="rec__time">{{ formatTime(record.shot_at, 'time') }}</span>
        </div>
        <div class="rec__tags">
          <van-tag v-if="record.status === 'uncertain'" type="warning">待确认</van-tag>
          <van-tag v-else-if="record.status === 'no_code'" type="danger">无码</van-tag>
          <van-tag v-else-if="record.status === 'duplicate_code'" type="danger">重复编码</van-tag>
          <van-tag v-if="record.is_damaged === 1" type="danger" plain>损坏</van-tag>
          <van-tag v-if="record.need_recheck === 1" type="warning" plain>待补录</van-tag>
          <span v-if="record.duplicate_ref_room" class="rec__dup">
            与{{ record.duplicate_ref_room }}重复
          </span>
        </div>
        <div v-if="record.is_damaged === 1 && record.damage_desc" class="rec__damage-desc">
          损坏：{{ record.damage_desc }}
        </div>
      </div>
    </div>

    <div v-if="canEdit" class="rec__actions">
      <span class="rec__act" @click="emit('edit')">改信息</span>
      <span v-if="record.is_damaged === 0" class="rec__act" @click="emit('damage')">标记损坏</span>
      <span v-else class="rec__act rec__act--cancel" @click="emit('cancelDamage')">取消损坏</span>
      <button type="button" :disabled="deleting"
        v-if="!record.submitted_at || record.status === 'no_code'"
        class="rec__act rec__act--del"
        @click="emit('delete')"
      >{{ deleting ? '正在删除…' : record.status === 'no_code' ? '删除无码设备' : '删除误拍' }}</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { DeviceRecord } from '../../api/types'
import { formatTime, isAbnormalRecord, photoUrl } from '../../utils/format'

const props = defineProps<{
  record: DeviceRecord
  deleting?: boolean
  canEdit: boolean
}>()

const emit = defineEmits<{
  (e: 'view'): void
  (e: 'edit'): void
  (e: 'damage'): void
  (e: 'cancelDamage'): void
  (e: 'delete'): void
}>()

const abnormal = computed(() => isAbnormalRecord(props.record))
const thumb = computed(() =>
  photoUrl(props.record.tag_thumb_url || props.record.tag_photo_url),
)
</script>

<style scoped lang="scss">
.rec {
  background: #fff;
  border-radius: 16px;
  padding: 12px;
  margin-bottom: 10px;
  border: 1px solid #f2f3f5;

  &--abnormal {
    border-color: #dedee5;
  }

  &__main {
    display: flex;
    gap: 10px;
  }

  &__thumb {
    width: 84px;
    height: 84px;
    border-radius: 8px;
    object-fit: cover;
    flex-shrink: 0;
    background: #f7f8fa;

    &--empty {
      display: flex;
      align-items: center;
      justify-content: center;
      color: #c8c9cc;
      font-size: 12px;
    }
  }

  &__info {
    flex: 1;
    min-width: 0;
  }

  &__line1 {
    .rec__no {
      font-size: 16px;
      font-weight: 700;
      word-break: break-all;
    }
  }

  &__line2 {
    font-size: 14px;
    color: #323233;
    margin-top: 2px;
    word-break: break-all;
  }

  &__line3 {
    display: flex;
    gap: 8px;
    font-size: 12px;
    color: #969799;
    margin-top: 3px;
    flex-wrap: wrap;
  }

  &__brand {
    color: #646566;
  }

  &__time {
    margin-left: auto;
  }

  &__tags {
    display: flex;
    align-items: center;
    gap: 5px;
    margin-top: 6px;
    flex-wrap: wrap;
  }

  &__dup {
    font-size: 12px;
    color: #ee0a24;
  }

  &__damage-desc {
    font-size: 12px;
    color: #ee0a24;
    margin-top: 4px;
  }

  &__actions {
    display: flex;
    gap: 16px;
    margin-top: 8px;
    padding-top: 8px;
    border-top: 1px dashed #f2f3f5;
  }

  &__act {
    font-size: 13px;
    color: #1989fa;
    display: inline-flex;
    align-items: center;
    min-height: 44px;
    &--del {
      background: transparent;
      border: 0;
      color: var(--sg-danger);
      margin-left: auto;
    }
    &--cancel {
      color: #969799;
    }
  }
}
</style>
