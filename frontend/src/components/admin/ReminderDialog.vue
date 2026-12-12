<template>
  <el-dialog
    v-model="visible"
    title="未提交催办"
    width="600px"
    :close-on-click-modal="false"
    @closed="onClosed"
  >
    <div v-loading="loading">
      <el-alert
        v-if="result && result.items.length === 0"
        title="所选房间均已提交，无需催办"
        type="success"
        :closable="false"
        show-icon
      />

      <template v-if="result && result.items.length > 0">
        <div class="reminder__items">
          <div
            v-for="it in result.items"
            :key="it.room_id"
            class="reminder__item"
          >
            <span class="reminder__room">{{ it.room_name }}</span>
            <span v-if="it.claimer_name" class="reminder__claimer">
              {{ it.claimer_name }}
            </span>
            <span class="reminder__text">{{ it.text }}</span>
          </div>
        </div>

        <el-divider class="reminder__divider">合并文案（可编辑）</el-divider>
        <el-input
          v-model="mergedText"
          type="textarea"
          :rows="5"
          resize="vertical"
        />
      </template>

      <div v-if="result && result.skipped_rooms.length > 0" class="reminder__skipped">
        <span class="reminder__skipped-title">已跳过（已提交）：</span>
        <el-tag
          v-for="s in result.skipped_rooms"
          :key="s.room_id"
          size="small"
          type="info"
          class="reminder__skipped-tag"
        >
          {{ s.room_name }}
        </el-tag>
      </div>
    </div>

    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
      <el-button
        v-if="result && result.items.length > 0"
        type="primary"
        :loading="copying"
        @click="onCopy"
      >
        一键复制
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * F-24 未提交催办文案（api-contract 21.1）：
 * 逐条文案 + 合并文案（可编辑、一键复制）；已提交房间在 skipped_rooms。
 * PRD F-24 仅复制，不做任何“发送”按钮调用飞书。
 */
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { createReminders } from '@/api/reminders'
import { copyText } from '@/utils/clipboard'
import type { ReminderResult } from '@/api/types'

const props = defineProps<{
  modelValue: boolean
  batchId: number
  roomIds: number[]
}>()
const emit = defineEmits<{
  'update:modelValue': [v: boolean]
}>()

const visible = ref(props.modelValue)
const loading = ref(false)
const copying = ref(false)
const result = ref<ReminderResult | null>(null)
const mergedText = ref('')

async function generate() {
  if (!props.batchId || props.roomIds.length === 0) {
    result.value = null
    return
  }
  loading.value = true
  try {
    const res = await createReminders({
      batch_id: props.batchId,
      room_ids: props.roomIds,
    })
    result.value = res
    mergedText.value = res.merged_text
  } finally {
    loading.value = false
  }
}

async function onCopy() {
  copying.value = true
  const ok = await copyText(mergedText.value)
  copying.value = false
  if (ok) ElMessage.success('催办文案已复制，可直接粘贴发送')
  else ElMessage.error('复制失败，请手动长按选择文案复制')
}

watch(
  () => props.modelValue,
  (v) => {
    visible.value = v
    if (v) {
      result.value = null
      mergedText.value = ''
      generate()
    }
  },
)

watch(visible, (v) => emit('update:modelValue', v))

function onClosed() {
  result.value = null
  mergedText.value = ''
}
</script>

<style scoped lang="scss">
.reminder__items {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.reminder__item {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 13px;
  flex-wrap: wrap;
}
.reminder__room {
  font-weight: 600;
}
.reminder__claimer {
  color: var(--el-text-color-secondary);
}
.reminder__text {
  flex-basis: 100%;
  color: var(--el-text-color-regular);
  line-height: 1.5;
}
.reminder__divider {
  margin: 16px 0;
}
.reminder__skipped {
  margin-top: 14px;
  &-title {
    font-size: 13px;
    color: var(--el-text-color-secondary);
  }
  &-tag {
    margin: 2px 4px 2px 0;
  }
}
.color-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  margin-top: 4px;
}
</style>
