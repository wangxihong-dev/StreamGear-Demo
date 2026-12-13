<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :close-on-click-overlay="false"
    :style="{ maxHeight: '85%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="dmg">
      <!-- 标记损坏 -->
      <template v-if="mode === 'mark'">
        <div class="dmg__title">标记设备损坏</div>
        <div class="dmg__label">损坏描述 <b class="req">*</b></div>
        <van-field
          v-model="desc"
          type="textarea"
          rows="2"
          placeholder="口语化描述，如：灯罩破裂、灯珠不亮"
          class="dmg__field"
        />
        <div class="dmg__label">损坏部位照片 <b class="req">*</b>（至少 1 张）</div>
        <MultiPhotoInput v-if="show" :disabled="submitting" @preparing="preparing = $event" v-model="files" :max="6" />
        <div class="dmg__bar">
          <van-button block round @click="emit('update:show', false)">取消</van-button>
          <van-button
            block
            round
            type="danger"
            :disabled="!canSave"
            :loading="submitting"
            @click="onSave"
          >
            标记损坏
          </van-button>
        </div>
      </template>

      <!-- 取消损坏 -->
      <template v-else>
        <div class="dmg__title">取消损坏标记</div>
        <div class="dmg__confirm-text">确定取消该设备的损坏标记吗？取消后该设备将不再计入损坏清单。</div>
        <div class="dmg__bar">
          <van-button block round @click="emit('update:show', false)">再想想</van-button>
          <van-button block round type="primary" :loading="submitting" @click="emit('cancel')">
            确定取消
          </van-button>
        </div>
      </template>
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import MultiPhotoInput from './MultiPhotoInput.vue'

const props = defineProps<{
  show: boolean
  mode: 'mark' | 'cancel'
  submitting?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'save', desc: string, files: Array<File | Blob>): void
  (e: 'cancel'): void
}>()

const desc = ref('')
const files = ref<Array<File | Blob>>([])

watch(
  () => props.show,
  (v) => {
    if (v) {
      desc.value = ''
      files.value = []
    }
  },
)

const preparing = ref(false)
const canSave = computed(() => !preparing.value && desc.value.trim().length > 0 && files.value.length >= 1)

function onSave() {
  if (!canSave.value) return
  emit('save', desc.value.trim(), files.value)
}
</script>

<style scoped lang="scss">
.dmg {
  padding: 18px 16px calc(20px + env(safe-area-inset-bottom));

  &__title {
    font-size: 17px;
    font-weight: 700;
    margin-bottom: 12px;
  }

  &__label {
    font-size: 14px;
    margin: 6px 0 8px;
    .req {
      color: #ee0a24;
    }
  }

  &__field {
    border: 1px solid #ebedf0;
    border-radius: 8px;
  }

  &__confirm-text {
    font-size: 14px;
    color: #646566;
    line-height: 1.7;
    margin: 6px 0 16px;
  }

  &__bar {
    display: flex;
    gap: 10px;
    margin-top: 18px;
    .van-button {
      flex: 1;
      height: 48px;
    }
  }
}
</style>
