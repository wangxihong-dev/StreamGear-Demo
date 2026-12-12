<template>
  <div class="mrooms">
    <van-nav-bar title="选择负责房间" left-arrow @click-left="router.back()" />

    <div class="sg-page mrooms__content">
      <div class="sg-card mrooms__filter">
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
              :class="{ 'room-row--selected': selected.has(r.room_id) }"
              @click="onToggle(r)"
            >
              <span class="room-row__name">{{ r.room_name }}</span>
              <span v-if="r.room_type !== 'live_room'" class="room-row__type">{{ roomTypeLabel(r.room_type) }}</span>
              <van-icon
                :name="selected.has(r.room_id) ? 'checked' : 'square'"
                :color="selected.has(r.room_id) ? '#07c160' : '#c8c9cc'"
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
        type="success"
        class="sg-big-btn"
        :loading="saving"
        :disabled="selected.size === 0"
        @click="onSave"
      >
        保存（{{ selected.size }} 间）
      </van-button>
    </div>
  </div>
</template>

<script setup lang="ts">
/** F-04 店长选房：全部启用房间、按楼层分组、多选、预选本人房间、全量覆盖、overwritten 提示 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showDialog, showToast } from 'vant'
import { useIdentityStore } from '@/stores/identity'
import { getEnabledRooms } from '@/api/rooms'
import { saveManagerRooms } from '@/api/managers'
import { ROOM_TYPE_LABEL, floorLabel } from '@/utils/format'
import type { EnabledRoomItem, RoomType } from '@/api/types'

const router = useRouter()
const identity = useIdentityStore()

const keyword = ref('')
const typeFilter = ref<RoomType | 'all'>('all')
const loading = ref(false)
const refreshing = ref(false)
const saving = ref(false)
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

function onToggle(r: EnabledRoomItem) {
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
  loading.value = true
  try {
    const res = await getEnabledRooms({ owner_name: identity.name })
    rooms.value = res.items
    // 预选本人长期负责房间
    selected.value = new Set(res.items.filter((r) => r.owner_is_me).map((r) => r.room_id))
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(loadRooms)

async function doSave() {
  return saveManagerRooms({
    store_manager_name: identity.name,
    room_ids: Array.from(selected.value),
  })
}

async function onSave() {
  saving.value = true
  try {
    const result = await doSave()
    if (result.overwritten.length > 0) {
      // 覆盖提示（该接口为全量覆盖，返回被覆盖的房间与原负责人）
      const detail = result.overwritten
        .map((o) => `${o.room_name}（原负责人：${o.from_name}）`)
        .join('、')
      await showDialog({
        title: '已保存（含覆盖提示）',
        message: `已保存 ${result.saved_room_ids.length} 间。以下房间原由他人负责，现已调整为你负责：${detail}`,
        confirmButtonText: '知道了',
      })
    } else {
      showToast('已保存')
    }
    router.replace('/manager')
  } catch (e) {
    if (e instanceof Error) showToast(e.message)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped lang="scss">
.mrooms__content {
  padding-bottom: 96px;
}
.mrooms__filter {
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
    background: var(--sg-success);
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
    border-color: var(--sg-success);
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
  &__check {
    margin-left: auto;
  }
}
</style>
