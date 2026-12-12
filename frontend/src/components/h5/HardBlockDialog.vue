<template>
  <van-popup
    :show="show"
    round
    teleport="body"
    :close-on-click-overlay="false"
    class="hard-block-popup"
    :style="{ width: '84%', maxWidth: '360px' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="hard" v-if="existing">
      <div class="hard__icon">⚠️</div>
      <div class="hard__title">该设备已拍过</div>
      <div class="hard__sub">同一房间已存在相同编号，本次不会重复入账</div>

      <img
        v-if="thumb"
        :src="thumb"
        class="hard__thumb"
        alt="已拍记录"
        @click="preview"
      />
      <div v-else class="hard__thumb hard__thumb--empty">无照片</div>

      <div class="hard__rows">
        <div class="hard__row"><span>资产编号</span><b>{{ existing.asset_no }}</b></div>
        <div class="hard__row"><span>拍照人</span><b>{{ existing.photographer_name }}</b></div>
        <div class="hard__row"><span>拍照时间</span><b>{{ formatTime(existing.shot_at) }}</b></div>
        <div class="hard__row">
          <span>状态</span>
          <b>{{ RECORD_STATUS_LABEL[existing.status] }}</b>
        </div>
      </div>

      <van-button block round type="primary" class="hard__btn" @click="emit('close')">我知道了</van-button>
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { showImagePreview } from 'vant'
import type { ExistingRecord } from '../../api/types'
import { formatTime, photoUrl, RECORD_STATUS_LABEL } from '../../utils/format'

const props = defineProps<{ show: boolean; existing: ExistingRecord | null }>()
const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'close'): void
}>()

const thumb = computed(() =>
  props.existing?.tag_thumb_url ? photoUrl(props.existing.tag_thumb_url) : '',
)

function preview() {
  if (thumb.value) showImagePreview([thumb.value])
}
</script>

<style scoped lang="scss">
.hard {
  padding: 22px 20px 20px;
  text-align: center;

  &__icon {
    font-size: 40px;
  }

  &__title {
    font-size: 18px;
    font-weight: 700;
    margin-top: 6px;
  }

  &__sub {
    font-size: 13px;
    color: #969799;
    margin: 6px 0 14px;
  }

  &__thumb {
    width: 100%;
    max-height: 200px;
    object-fit: contain;
    background: #f7f8fa;
    border-radius: 10px;
    margin-bottom: 14px;

    &--empty {
      height: 120px;
      line-height: 120px;
      color: #c8c9cc;
    }
  }

  &__rows {
    text-align: left;
    margin-bottom: 16px;
  }

  &__row {
    display: flex;
    justify-content: space-between;
    font-size: 14px;
    padding: 7px 0;
    border-bottom: 1px solid #f2f3f5;

    span {
      color: #969799;
    }
    b {
      font-weight: 600;
    }
  }

  &__btn {
    height: 46px;
  }
}
</style>
