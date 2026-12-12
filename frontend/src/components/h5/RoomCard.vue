<template>
  <div class="room-card" :class="{ 'room-card--alert': hasAlert }" @click="$emit('click')">
    <div class="room-card__top">
      <span class="room-card__name">{{ roomName }}</span>
      <span v-if="roomType !== 'live_room'" class="room-card__type">{{ roomTypeLabel }}</span>
      <span class="room-card__state" :class="stateClass">{{ stateText }}</span>
    </div>
    <div class="room-card__badges">
      <span v-if="counts.uncertain > 0" class="badge badge--alert">待确认 {{ counts.uncertain }}</span>
      <span v-if="counts.no_code > 0" class="badge badge--alert">无码 {{ counts.no_code }}</span>
      <span v-if="counts.damaged > 0" class="badge badge--alert">损坏 {{ counts.damaged }}</span>
      <span v-if="counts.duplicate > 0" class="badge badge--alert">重复 {{ counts.duplicate }}</span>
      <span v-if="counts.recheck > 0" class="badge badge--alert">待补录 {{ counts.recheck }}</span>
      <span class="badge">共 {{ counts.total }} 台</span>
      <span v-if="claimer" class="badge">负责人：{{ claimer }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
/** "我的房间"列表卡片：房间名、类型标签、状态标签、异常角标 */
import { computed } from 'vue'
import { ROOM_TYPE_LABEL, ROOM_STATE_LABEL } from '@/utils/format'
import type { RoomState, RoomType } from '@/api/types'

const props = defineProps<{
  roomName: string
  roomType: RoomType
  claimer?: string | null
  state?: RoomState
  counts: {
    total: number
    uncertain: number
    no_code: number
    damaged: number
    duplicate: number
    recheck: number
  }
}>()

defineEmits<{ (e: 'click'): void }>()

const roomTypeLabel = computed(() => ROOM_TYPE_LABEL[props.roomType])
const stateText = computed(() =>
  props.state ? ROOM_STATE_LABEL[props.state] : '',
)
const stateClass = computed(() => {
  if (!props.state) return ''
  if (props.state === 'submitted') return 'room-card__state--ok'
  if (props.state === 'submitted_recheck') return 'room-card__state--alert'
  if (props.state === 'claimed') return 'room-card__state--doing'
  return ''
})

const hasAlert = computed(() => {
  const c = props.counts
  return (
    c.uncertain > 0 ||
    c.no_code > 0 ||
    c.damaged > 0 ||
    c.duplicate > 0 ||
    c.recheck > 0
  )
})
</script>

<style scoped lang="scss">
.room-card {
  background: #fff;
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 10px;
  border-left: 4px solid transparent;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);

  &--alert {
    border-left-color: var(--sg-danger);
  }
  &__top {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  &__name {
    font-size: 17px;
    font-weight: 600;
  }
  &__type {
    font-size: 11px;
    color: var(--sg-text-2);
    background: var(--sg-bg);
    border-radius: 4px;
    padding: 1px 6px;
  }
  &__state {
    margin-left: auto;
    font-size: 13px;
    border-radius: 4px;
    padding: 2px 8px;
    background: var(--sg-bg);
    color: var(--sg-text-2);

    &--ok {
      background: rgba(7, 193, 96, 0.12);
      color: var(--sg-success);
    }
    &--alert {
      background: #ffe1e1;
      color: var(--sg-danger);
    }
    &--doing {
      background: rgba(25, 137, 250, 0.12);
      color: var(--sg-primary);
    }
  }
  &__badges {
    margin-top: 10px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
}

.badge {
  font-size: 12px;
  border-radius: 4px;
  padding: 2px 8px;
  background: var(--sg-bg);
  color: var(--sg-text-2);

  &--alert {
    color: var(--sg-danger);
    background: #ffe1e1;
  }
}
</style>
