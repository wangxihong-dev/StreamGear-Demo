<template>
  <div class="mgr-home">
    <van-nav-bar title="我的房间">
      <template #right>
        <span class="mgr-home__switch" @click="onSwitch">切换身份</span>
      </template>
    </van-nav-bar>

    <div class="sg-page">
      <van-pull-refresh v-model="refreshing" @refresh="load">
        <div v-if="loading" class="sg-empty">
          <van-loading size="24px">加载中…</van-loading>
        </div>

        <template v-else>
          <div v-if="rooms.length === 0" class="sg-card empty">
            <div class="sg-card__title">还没有选择负责房间</div>
            <p class="sg-muted">选择你长期负责的直播间或库房，之后每次直接进入清点。</p>
            <van-button type="success" block round class="sg-big-btn" @click="goSelect">
              选择负责房间
            </van-button>
          </div>

          <template v-else>
            <div class="mgr-home__head">
              <span class="mgr-home__title">我的房间（{{ rooms.length }}）</span>
              <van-button size="small" plain type="success" @click="goSelect">
                调整我的房间
              </van-button>
            </div>
            <RoomCard
              v-for="r in rooms"
              :key="r.room_id"
              :room-name="r.room_name"
              :room-type="r.room_type"
              :color="null"
              :state="cardMap[r.room_id]?.state ?? 'claimed'"
              :counts="cardMap[r.room_id]?.counts ?? zeroCounts"
              @click="enterRoom(r)"
            />
          </template>
        </template>
      </van-pull-refresh>
    </div>
  </div>
</template>

<script setup lang="ts">
/** F-04 店长首页：长期负责房间列表 + 每间计数/状态（走 daily 批次，店长无颜色无批次概念） */
import { onActivated, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useIdentityStore } from '@/stores/identity'
import { useRoomContextStore } from '@/stores/roomContext'
import { getManagerRooms } from '@/api/managers'
import { getRoomRecords } from '@/api/records'
import type { ManagerRoomItem, RoomState, RoomRecordsData } from '@/api/types'
import RoomCard from '@/components/h5/RoomCard.vue'

interface RoomCardData {
  state: RoomState
  submittedAt: string | null
  counts: {
    total: number
    uncertain: number
    no_code: number
    damaged: number
    duplicate: number
    recheck: number
  }
}

const router = useRouter()
const identity = useIdentityStore()
const roomContext = useRoomContextStore()

const loading = ref(false)
const refreshing = ref(false)
const rooms = ref<ManagerRoomItem[]>([])
const cardMap = reactive<Record<number, RoomCardData>>({})
const zeroCounts = {
  total: 0,
  uncertain: 0,
  no_code: 0,
  damaged: 0,
  duplicate: 0,
  recheck: 0,
}

function toCard(data: RoomRecordsData): RoomCardData {
  let state: RoomState = 'claimed'
  if (data.total_count > 0 && data.submitted_at) {
    state = data.recheck_count > 0 ? 'submitted_recheck' : 'submitted'
  }
  return {
    state,
    submittedAt: data.submitted_at,
    counts: {
      total: data.total_count,
      uncertain: data.uncertain_count,
      no_code: data.no_code_count,
      damaged: data.damaged_count,
      duplicate: data.duplicate_count,
      recheck: data.recheck_count,
    },
  }
}

async function load() {
  loading.value = true
  try {
    const res = await getManagerRooms(identity.name)
    rooms.value = res.items
    // 店长房间无批次概念，逐间拉取 daily 记录用于计数/状态
    await Promise.all(
      res.items.map(async (r) => {
        const data = await getRoomRecords(r.room_id)
        cardMap[r.room_id] = toCard(data)
      }),
    )
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

onMounted(load)
// 从“调整我的房间”返回时刷新
onActivated(load)

function goSelect() {
  router.push('/manager/rooms')
}

function enterRoom(r: ManagerRoomItem) {
  const card = cardMap[r.room_id]
  roomContext.setRoom({
    room_id: r.room_id,
    room_name: r.room_name,
    room_type: r.room_type,
    floor: r.floor,
    batch_id: null,
    submitted_at: card?.submittedAt ?? null,
  })
  router.push({ path: '/room', query: { room_id: String(r.room_id) } })
}

function onSwitch() {
  identity.reset()
  router.replace('/welcome')
}
</script>

<style scoped lang="scss">
.mgr-home__switch {
  color: var(--sg-success);
  font-size: 14px;
}
.empty p {
  margin: 0 0 14px;
  font-size: 14px;
  line-height: 1.6;
}
.mgr-home__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.mgr-home__title {
  font-size: 16px;
  font-weight: 600;
}
</style>
