<template>
  <div class="tech-home">
    <van-nav-bar title="集中盘点">
      <template #right>
        <span class="tech-home__switch" @click="onSwitch">切换身份</span>
      </template>
    </van-nav-bar>

    <div class="sg-page">
      <!-- 当前批次 -->
      <van-pull-refresh v-model="refreshing" @refresh="onRefresh">
        <div v-if="batchStore.loading" class="sg-empty">
          <van-loading size="24px">加载中…</van-loading>
        </div>

        <template v-else>
          <!-- 无批次 -->
          <div v-if="!batchStore.hasBatch" class="sg-card no-batch">
            <div class="sg-card__title">今日集中盘点尚未创建</div>
            <p class="sg-muted">集中盘点由队长创建，一天一个批次；创建后各队员可认领房间。</p>
            <van-button
              type="primary"
              block
              round
              class="sg-big-btn"
              :loading="creating"
              @click="onCreate"
            >
              创建今日集中盘点
            </van-button>
          </div>

          <!-- 批次卡片 -->
          <div v-else class="sg-card batch-card">
            <div class="batch-card__row">
              <div class="batch-card__title">{{ batch?.batch_name }}</div>
              <van-tag :type="batch?.status === 'open' ? 'primary' : 'default'" size="large">
                {{ batch?.status === 'open' ? '进行中' : '已结束' }}
              </van-tag>
            </div>
            <div class="batch-card__meta sg-muted">创建人：{{ batch?.created_by_name || '—' }}</div>
            <van-notice-bar
              v-if="batch?.status === 'closed'"
              wrapable
              type="warning"
              text="该批次已结束，为只读状态，不可再认领或提交。"
            />
            <div class="batch-card__actions">
              <van-button
                type="primary"
                round
                class="sg-big-btn"
                :disabled="batch?.status === 'closed'"
                @click="goClaim"
              >
                认领房间
              </van-button>
            </div>
          </div>

          <!-- 我的房间 -->
          <div class="my-rooms">
            <div class="my-rooms__head">
              <span class="my-rooms__title">我的房间</span>
              <van-button
                v-if="batchStore.hasBatch && batch?.status === 'open'"
                size="small"
                plain
                type="primary"
                @click="goClaim"
              >
                追加认领
              </van-button>
            </div>

            <div v-if="roomsLoading" class="sg-empty">
              <van-loading size="24px">加载中…</van-loading>
            </div>
            <div v-else-if="myRooms.length === 0" class="sg-empty">
              还没有认领房间，点击上方“认领房间”开始。
            </div>
            <RoomCard
              v-for="r in myRooms"
              v-else
              :key="r.claim_id"
              :room-name="r.room_name"
              :room-type="r.room_type"
              :claimer="identity.name"
              :state="r.room_state"
              :counts="toCounts(r)"
              @click="enterRoom(r)"
            />
          </div>
        </template>
      </van-pull-refresh>
    </div>
  </div>
</template>

<script setup lang="ts">
/** F-02 技术人员首页：当天集中盘点批次（查询/一键创建/结束只读）+ 我的房间 */
import { computed, onActivated, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showToast } from 'vant'
import { useIdentityStore } from '@/stores/identity'
import { useCurrentBatchStore } from '@/stores/currentBatch'
import { useRoomContextStore } from '@/stores/roomContext'
import { getMyRooms } from '@/api/claims'
import type { MyRoomItem } from '@/api/types'
import RoomCard from '@/components/h5/RoomCard.vue'

const router = useRouter()
const identity = useIdentityStore()
const batchStore = useCurrentBatchStore()
const roomContext = useRoomContextStore()

const creating = ref(false)
const refreshing = ref(false)
const roomsLoading = ref(false)
const myRooms = ref<MyRoomItem[]>([])

const batch = computed(() => batchStore.batch)

async function loadRooms() {
  if (!batchStore.batchId) return
  roomsLoading.value = true
  try {
    const res = await getMyRooms(batchStore.batchId, identity.name)
    myRooms.value = res.items
  } finally {
    roomsLoading.value = false
  }
}

async function loadAll() {
  await batchStore.fetchCurrent(true)
  if (batchStore.hasBatch) {
    await loadRooms()
  }
}

onMounted(loadAll)
// 从认领/清点页返回（keep-alive 激活）时刷新批次与我的房间
onActivated(loadAll)

async function onRefresh() {
  await loadAll()
  refreshing.value = false
}

async function onCreate() {
  creating.value = true
  try {
    await batchStore.createToday(identity.name)
    showToast('已创建今日集中盘点')
    await loadRooms()
  } finally {
    creating.value = false
  }
}

function goClaim() {
  router.push('/claims')
}

function toCounts(r: MyRoomItem) {
  return {
    total: r.total_count,
    uncertain: r.uncertain_count,
    no_code: r.no_code_count,
    damaged: r.damaged_count,
    duplicate: r.duplicate_count,
    recheck: r.recheck_count,
  }
}

function enterRoom(r: MyRoomItem) {
  roomContext.setRoom({
    room_id: r.room_id,
    room_name: r.room_name,
    room_type: r.room_type,
    floor: r.floor,
    batch_id: batchStore.batchId,
    submitted_at: r.submitted_at,
  })
  router.push({
    path: '/room',
    query: {
      room_id: String(r.room_id),
      batch_id: String(batchStore.batchId),
    },
  })
}

function onSwitch() {
  identity.reset()
  router.replace('/welcome')
}
</script>

<style scoped lang="scss">
.tech-home__switch {
  color: var(--sg-primary);
  font-size: 14px;
}
.no-batch p {
  margin: 0 0 14px;
  font-size: 14px;
  line-height: 1.6;
}
.batch-card__row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.batch-card__title {
  font-size: 17px;
  font-weight: 600;
}
.batch-card__meta {
  margin: 8px 0 12px;
  font-size: 13px;
}
.batch-card__actions {
  margin-top: 14px;
}
.my-rooms {
  margin-top: 18px;
}
.my-rooms__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.my-rooms__title {
  font-size: 16px;
  font-weight: 600;
}
</style>
