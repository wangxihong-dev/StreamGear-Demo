<template>
  <div class="claim">
    <van-nav-bar title="认领房间" left-arrow @click-left="router.back()" />

    <div class="sg-page claim__content">
      <!-- 筛选 -->
      <div class="sg-card claim__filter">
        <van-search v-model="keyword" placeholder="搜索房间名称" shape="round" />
        <div class="type-tabs">
          <span
            v-for="opt in typeOptions"
            :key="opt.value"
            class="type-tab"
            :class="{ 'type-tab--active': typeFilter === opt.value }"
            @click="typeFilter = opt.value"
          >
            {{ opt.label }}
          </span>
        </div>
      </div>

      <!-- 房间分组 -->
      <van-pull-refresh v-model="refreshing" @refresh="loadRooms">
        <div v-if="loading" class="sg-empty">
          <van-loading size="24px">加载中…</van-loading>
        </div>
        <template v-else>
          <div v-for="g in groups" :key="g.floorLabel" class="floor-group">
            <div class="floor-group__title">{{ g.floorLabel }}</div>
            <div
              v-for="r in g.items"
              :key="r.room_id"
              :data-room-id="r.room_id"
              class="room-row"
              :class="{
                'room-row--disabled': r.claimed_by_name && !isMine(r),
                'room-row--selected': selected.has(r.room_id),
              }"
              @click="onToggle(r)"
            >
              <span class="room-row__name">{{ r.room_name }}</span>
              <span v-if="r.room_type !== 'live_room'" class="room-row__type">{{ roomTypeLabel(r.room_type) }}</span>
              <span v-if="isMine(r)" class="room-row__mine">我已认领</span>
              <span v-else-if="r.claimed_by_name" class="room-row__owner">
                {{ r.claimed_by_name }}
              </span>
              <van-icon
                v-else
                :name="selected.has(r.room_id) ? 'checked' : 'square'"
                :color="selected.has(r.room_id) ? '#1989fa' : '#c8c9cc'"
                size="22"
                class="room-row__check"
              />
            </div>
          </div>
          <div v-if="groups.length === 0" class="sg-empty">没有符合条件的房间</div>
        </template>
      </van-pull-refresh>
    </div>

    <div class="sg-footer-bar">
      <van-button
        block
        type="primary"
        class="sg-big-btn"
        :loading="submitting"
        :disabled="selected.size === 0"
        @click="onSubmit"
      >
        确认认领{{ selected.size > 0 ? `（${selected.size}）` : '' }}
      </van-button>
    </div>
  </div>
</template>

<script setup lang="ts">
/** F-03 房间认领：按楼层分组、他人认领置灰、追加认领、4091 冲突刷新 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showDialog, showToast } from 'vant'
import { useIdentityStore } from '@/stores/identity'
import { useCurrentBatchStore } from '@/stores/currentBatch'
import { getEnabledRooms } from '@/api/rooms'
import { submitClaim } from '@/api/claims'
import { ApiError } from '@/api/http'
import { ROOM_TYPE_LABEL, floorLabel } from '@/utils/format'
import type { EnabledRoomItem, RoomType } from '@/api/types'

const router = useRouter()
const identity = useIdentityStore()
const batchStore = useCurrentBatchStore()

const keyword = ref('')
const typeFilter = ref<RoomType | 'all'>('all')
const loading = ref(false)
const refreshing = ref(false)
const submitting = ref(false)
const rooms = ref<EnabledRoomItem[]>([])
const selected = ref<Set<number>>(new Set())

const typeOptions: Array<{ value: RoomType | 'all'; label: string }> = [
  { value: 'all', label: '全部' },
  { value: 'live_room', label: '直播间' },
  { value: 'storage', label: '库房' },
  { value: 'other', label: '其他' },
]

function roomTypeLabel(t: RoomType) {
  return ROOM_TYPE_LABEL[t]
}

function isMine(r: EnabledRoomItem) {
  return r.claimed_by_name === identity.name
}

function onToggle(r: EnabledRoomItem) {
  // 他人已认领：不可选
  if (r.claimed_by_name && !isMine(r)) return
  // 本人已认领：不可重复勾选
  if (isMine(r)) return
  const s = new Set(selected.value)
  if (s.has(r.room_id)) s.delete(r.room_id)
  else s.add(r.room_id)
  selected.value = s
}

const filtered = computed(() => {
  const kw = keyword.value.trim()
  return rooms.value.filter((r) => {
    if (typeFilter.value !== 'all' && r.room_type !== typeFilter.value) return false
    if (kw && !r.room_name.includes(kw)) return false
    return true
  })
})

const groups = computed(() => {
  const map = new Map<string, { floorLabel: string; sortKey: number; items: EnabledRoomItem[] }>()
  filtered.value.forEach((r) => {
    const key = r.floor === null ? '__other__' : String(r.floor)
    if (!map.has(key)) {
      map.set(key, {
        floorLabel: r.floor === null ? '其他楼层' : floorLabel(r.floor),
        sortKey: r.floor ?? 9999,
        items: [],
      })
    }
    map.get(key)!.items.push(r)
  })
  return Array.from(map.values()).sort((a, b) => a.sortKey - b.sortKey)
})

async function loadRooms() {
  if (!batchStore.batchId) {
    showToast('当前无批次')
    router.replace('/tech')
    return
  }
  loading.value = true
  try {
    const res = await getEnabledRooms({ batch_id: batchStore.batchId })
    rooms.value = res.items
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(() => {
  loadRooms()
})

async function onSubmit() {
  if (selected.value.size === 0) {
    showToast('请勾选房间')
    return
  }
  submitting.value = true
  const roomIds = Array.from(selected.value)
  try {
    const result = await submitClaim({
      batch_id: batchStore.batchId!,
      claimer_name: identity.name,
      room_ids: roomIds,
    })
    if (result.conflicts.length > 0) {
      const names = result.conflicts.map((c) => `${c.room_name}（${c.claimer_name}）`).join('、')
      await showDialog({
        title: '部分房间已被认领',
        message: `成功认领 ${result.claimed.length} 间；以下房间已被他人认领：${names}`,
        confirmButtonText: '知道了',
      })
    } else {
      showToast(`成功认领 ${result.claimed.length} 间`)
    }
    selected.value = new Set()
    // 确定性返回技术首页（replace 避免历史栈残留），首页 onActivated 会刷新我的房间
    router.replace('/tech')
  } catch (e) {
    if (e instanceof ApiError && e.code === 4091) {
      const data = e.data as {
        conflicts?: Array<{ room_name: string; claimer_name: string }>
      }
      const names = (data?.conflicts ?? [])
        .map((c) => `${c.room_name}（${c.claimer_name}）`)
        .join('、')
      await showDialog({
        title: '房间已被认领',
        message: names ? `这些房间已被他人认领：${names}` : '勾选房间已被他人认领，请刷新后重试。',
        confirmButtonText: '刷新列表',
      })
      selected.value = new Set()
      await loadRooms()
    } else if (e instanceof ApiError) {
      showToast(e.message)
    }
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped lang="scss">
.claim__content {
  padding-bottom: 96px;
}
.claim__filter {
  padding: 8px 12px;
}
.type-tabs {
  display: flex;
  gap: 8px;
  padding: 4px 4px 8px;
}
.type-tab {
  padding: 6px 16px;
  border-radius: 16px;
  background: var(--sg-bg);
  font-size: 14px;
  color: var(--sg-text-2);

  &--active {
    background: var(--sg-primary);
    color: #fff;
  }
}
.floor-group__title {
  margin: 14px 4px 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--sg-text-2);
}
.room-row {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #fff;
  border-radius: 8px;
  padding: 14px 12px;
  margin-bottom: 8px;
  border: 2px solid transparent;

  &--selected {
    border-color: var(--sg-primary);
  }
  &--disabled {
    background: #f2f3f5;
    opacity: 0.7;
  }
  &__name {
    font-size: 16px;
    font-weight: 500;
  }
  &__type {
    font-size: 11px;
    color: var(--sg-text-2);
    background: var(--sg-bg);
    border-radius: 4px;
    padding: 1px 6px;
  }
  &__mine {
    margin-left: auto;
    font-size: 13px;
    color: var(--sg-success);
  }
  &__owner {
    margin-left: auto;
    font-size: 13px;
    color: var(--sg-text-3);
  }
  &__check {
    margin-left: auto;
  }
}
</style>
