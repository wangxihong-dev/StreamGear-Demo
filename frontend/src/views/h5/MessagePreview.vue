<template>
  <div class="msg-page">
    <van-nav-bar
      title="群消息预览"
      left-text="返回"
      left-arrow
      @click-left="onBack"
    />

    <div v-if="downloadUrl" class="sg-card">
      <a :href="downloadUrl" download>保存本房间盘点表（Excel）</a>
      <p class="sg-muted">浏览器打开预览后，可点分享并选择「存储到文件」。</p>
    </div>
    <div v-if="loading" class="sg-empty">
      <van-loading size="24px">加载群消息…</van-loading>
    </div>

    <template v-else>
      <!-- 顶部统计（与各房间文案统计口径一致） -->
      <div class="msg-summary">
        <div class="msg-summary__title">
          共 {{ visibleItems.length }} 个房间 · {{ totals.total }} 台设备
        </div>
        <div class="msg-summary__nums">
          <span>损坏 <b>{{ totals.damaged }}</b></span>
          <span>无码 <b>{{ totals.no_code }}</b></span>
          <span>重复 <b>{{ totals.duplicate }}</b></span>
        </div>
        <div v-if="webhookMissing" class="msg-summary__warn">
          未配置飞书群 Webhook，仅可复制文本后手动发送。
        </div>
      </div>

      <!-- 每房间一条可编辑、可删除消息 -->
      <div
        v-for="item in visibleItems"
        :key="item.room_id"
        class="msg-card"
      >
        <div class="msg-card__head">
          <span class="msg-card__name">{{ item.room_name }}</span>
          <span class="msg-card__type">{{ roomDisplayType(item.room_type) }}</span>
          <span
            v-if="item._sent"
            class="msg-card__result msg-card__result--ok"
          >
            已发送
          </span>
          <span
            v-else-if="item._failed"
            class="msg-card__result msg-card__result--fail"
          >
            发送失败
          </span>
          <span
            v-if="!item._sent"
            class="msg-card__del"
            @click="removeItem(item)"
          >
            删除
          </span>
        </div>

        <van-field
          v-model="item.text"
          type="textarea"
          rows="3"
          autosize
          class="msg-card__text"
          :disabled="item._sending"
        />

        <div v-if="item._failed" class="msg-card__err">{{ item._error }}</div>

        <div class="msg-card__ops">
          <van-button
            size="small"
            plain
            round
            @click="copyOne(item)"
          >
            复制文本
          </van-button>
          <van-button
            v-if="!webhookMissing"
            size="small"
            type="primary"
            round
            :loading="item._sending"
            :disabled="item._sent"
            @click="sendOne(item)"
          >
            {{ item._sent ? '已发送' : item._failed ? '重试发送' : '发送' }}
          </van-button>
        </div>
      </div>

      <div v-if="visibleItems.length === 0" class="sg-empty">
        所有房间消息已删除，可返回继续清点。
      </div>

      <!-- 底部：全部发送 / 复制全部 -->
      <div v-if="visibleItems.length > 0" class="msg-bar">
        <van-button block round @click="copyAll">复制全部</van-button>
        <van-button
          v-if="!webhookMissing"
          block
          round
          type="primary"
          :loading="sendingAll"
          :disabled="pendingCount === 0"
          @click="sendAll"
        >
          全部发送{{ pendingCount > 0 ? `（${pendingCount}）` : '' }}
        </van-button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { showToast } from 'vant'
import { useIdentityStore } from '@/stores/identity'
import { previewSubmit } from '@/api/submit'
import { sendFeishu } from '@/api/feishu'
import { ApiError } from '@/api/http'
import type { MessageItem, RoomType } from '@/api/types'
import { copyText } from '@/utils/clipboard'
import { roomDisplayType } from '@/utils/format'

/** 可编辑消息项：在 DTO 上附加本地编辑/发送状态 */
interface EditableMessage extends MessageItem {
  /** 已被用户从列表删除（软移除，仅本地） */
  _deleted: boolean
  _sending: boolean
  _sent: boolean
  _failed: boolean
  _error: string
}

const route = useRoute()
const router = useRouter()
const identity = useIdentityStore()
const downloadUrl = computed(() => {
  const room = Number(route.query.room_id)
  const batch = Number(route.query.submitted_batch)
  return Number.isSafeInteger(room) && room > 0 && Number.isSafeInteger(batch) && batch > 0
    ? `/api/v1/rooms/${room}/exports/${batch}` : ''
})

const loading = ref(true)
const items = ref<EditableMessage[]>([])
const sendingAll = ref(false)
/** 未配置 Webhook（后端逐条兜底报错后）：隐藏发送，仅保留复制 */
const webhookMissing = ref(false)

/** 列表中仍保留的消息（已删除的不参与发送/复制） */
const visibleItems = computed(() => items.value.filter((i) => !i._deleted))

/** 尚未成功发送的条数 */
const pendingCount = computed(() => visibleItems.value.filter((i) => !i._sent).length)

/** 顶部汇总统计：与各房间文案统计一致 */
const totals = computed(() =>
  visibleItems.value.reduce(
    (acc, i) => {
      acc.total += i.stats.total
      acc.damaged += i.stats.damaged
      acc.no_code += i.stats.no_code
      acc.duplicate += i.stats.duplicate
      return acc
    },
    { total: 0, damaged: 0, no_code: 0, duplicate: 0 },
  ),
)

function parseRoomIds(): number[] {
  const raw = String(route.query.room_ids ?? route.query.room_id ?? '')
  return raw
    .split(',')
    .map((s) => Number(s.trim()))
    .filter((n) => !Number.isNaN(n) && n > 0)
}

function batchId(): number | undefined {
  if (route.query.submitted_batch) return Number(route.query.submitted_batch)
  if (identity.role === 'store_manager') return undefined
  const q = route.query.batch_id
  if (q !== undefined && q !== null && q !== '') return Number(q)
  return undefined
}

async function loadPreview() {
  const roomIds = parseRoomIds()
  if (roomIds.length === 0 || !identity.role) {
    loading.value = false
    return
  }
  loading.value = true
  try {
    const res = await previewSubmit({
      ...(batchId() !== undefined ? { batch_id: batchId() } : {}),
      room_ids: roomIds,
      photographer_role: identity.role,
      photographer_name: identity.name,
    })
    // 赋值给 ref 的对象会被 Vue 深响应式包装；
    // 模板与发送/全部发送均通过 items.value 代理访问，直接修改即可触发视图更新。
    items.value = res.items.map((it: MessageItem): EditableMessage => ({
      ...it,
      _deleted: false,
      _sending: false,
      _sent: false,
      _failed: false,
      _error: '',
    }))
  } catch (e) {
    if (e instanceof ApiError) showToast(e.message)
  } finally {
    loading.value = false
  }
}

/** 根据后端逐条结果更新单条状态 */
function applyResult(item: EditableMessage, success: boolean, error: string | null) {
  item._sending = false
  if (success) {
    item._sent = true
    item._failed = false
    item._error = ''
  } else {
    item._failed = true
    item._error = error || '发送失败，请重试'
    if (error && error.includes('未配置') && error.includes('Webhook')) {
      webhookMissing.value = true
    }
  }
}

/** 单条发送（9.4 传单条） */
async function sendOne(item: EditableMessage) {
  item._sending = true
  try {
    const res = await sendFeishu({
      photographer_role: identity.role as 'tech' | 'store_manager',
      items: [{ room_id: item.room_id, text: item.text }],
    })
    const r = res.results.find((x) => x.room_id === item.room_id)
    if (r) applyResult(item, r.success, r.error)
    else applyResult(item, false, '未返回发送结果')
  } catch (e) {
    item._sending = false
    item._failed = true
    item._error = e instanceof ApiError ? e.message : '网络异常，请重试'
  }
}

/** 全部发送：一次调用发送所有未成功房间，再按 room_id 逐条映射结果 */
async function sendAll() {
  const targets = visibleItems.value.filter((i) => !i._sent && !i._sending)
  if (targets.length === 0) return
  sendingAll.value = true
  targets.forEach((i) => (i._sending = true))
  try {
    const res = await sendFeishu({
      photographer_role: identity.role as 'tech' | 'store_manager',
      items: targets.map((i) => ({ room_id: i.room_id, text: i.text })),
    })
    targets.forEach((i) => {
      const r = res.results.find((x) => x.room_id === i.room_id)
      if (r) applyResult(i, r.success, r.error)
      else applyResult(i, false, '未返回发送结果')
    })
    const ok = targets.filter((i) => i._sent).length
    const fail = targets.filter((i) => i._failed).length
    if (fail === 0) showToast(`已发送 ${ok} 个房间`)
    else showToast(`成功 ${ok} 个，失败 ${fail} 个，可逐条重试`)
  } catch (e) {
    targets.forEach((i) => {
      i._sending = false
      i._failed = true
      i._error = e instanceof ApiError ? e.message : '网络异常，请重试'
    })
  } finally {
    sendingAll.value = false
  }
}

/** 删除一条（仅本地，不影响已提交结果） */
function removeItem(item: EditableMessage) {
  item._deleted = true
}

async function copyOne(item: EditableMessage) {
  const ok = await copyText(item.text)
  showToast(ok ? '已复制' : '复制失败，请长按文本手动复制')
}

async function copyAll() {
  const text = visibleItems.value.map((i) => i.text).join('\n\n')
  const ok = await copyText(text)
  showToast(ok ? '已复制全部文本' : '复制失败，请长按文本手动复制')
}

function onBack() {
  router.back()
}

onMounted(loadPreview)
</script>

<style scoped lang="scss">
.msg-page {
  min-height: 100vh;
  padding-bottom: 100px;
}

.msg-summary {
  margin: 10px 12px;
  padding: 12px 14px;
  background: #fff;
  border-radius: 10px;

  &__title {
    font-size: 15px;
    font-weight: 700;
    margin-bottom: 6px;
  }

  &__nums {
    display: flex;
    gap: 14px;
    font-size: 13px;
    color: #646566;

    b {
      color: var(--sg-danger);
      margin-left: 2px;
    }
  }

  &__warn {
    margin-top: 8px;
    font-size: 12px;
    color: var(--sg-danger);
  }
}

.msg-card {
  margin: 10px 12px;
  background: #fff;
  border-radius: 10px;
  padding: 10px 12px;

  &__head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }

  &__name {
    font-size: 15px;
    font-weight: 700;
  }

  &__type {
    font-size: 12px;
    color: #969799;
    background: #f2f3f5;
    border-radius: 4px;
    padding: 1px 6px;
  }

  &__result {
    margin-left: auto;
    font-size: 12px;
    font-weight: 600;

    &--ok {
      color: #07c160;
    }
    &--fail {
      color: var(--sg-danger);
    }
  }

  &__del {
    margin-left: auto;
    font-size: 13px;
    color: #969799;
    padding: 4px 8px;
  }

  &__text {
    padding: 8px;
    background: #f7f8fa;
    border-radius: 8px;
    font-size: 14px;
  }

  &__err {
    margin-top: 6px;
    font-size: 12px;
    color: var(--sg-danger);
  }

  &__ops {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 8px;
  }
}

.msg-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  gap: 10px;
  padding: 10px 12px calc(10px + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -1px 6px rgba(0, 0, 0, 0.06);

  .van-button {
    flex: 1;
  }
}
</style>
