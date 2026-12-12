<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :close-on-click-overlay="false"
    :style="{ maxHeight: '80%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="orange">
      <div class="orange__title">
        <van-tag type="danger" size="large">未识别</van-tag>
        <span>没认出编号，请重拍</span>
      </div>

      <img v-if="photoUrl" :src="photoUrl" class="orange__photo" alt="标签照片" />

      <ul class="orange__tips">
        <li>📐 靠近标签，让编号占满画面</li>
        <li>🎯 正对拍摄，避免倾斜</li>
        <li>✨ 避免反光、暗光，必要时开闪光灯</li>
        <li>🔄 擦净标签，尝试多个角度</li>
      </ul>

      <div class="orange__count">
        重拍次数：第 {{ retryCount }} / {{ ORANGE_MANUAL_THRESHOLD }} 次
      </div>

      <van-button block round type="primary" class="orange__retake" @click="emit('retake')">
        📷 重新拍摄
      </van-button>

      <!-- 重拍达阈值仍未识别后，开放手动输入与无码登记入口（橙分支不建记录） -->
      <template v-if="retryCount >= ORANGE_MANUAL_THRESHOLD">
        <div class="orange__divider">多次未识别，可选择以下方式</div>
        <van-button block round class="orange__manual" @click="emit('manual')">
          手动输入编号
        </van-button>
        <van-button block round class="orange__nocode" @click="emit('noCode')">
          确实没有 / 无法辨认编号（无码登记）
        </van-button>
      </template>
      <div v-else class="orange__hint">请对准标签重新拍摄，重拍 {{ ORANGE_MANUAL_THRESHOLD }} 次仍未识别可手动输入</div>
    </div>
  </van-popup>
</template>

<script setup lang="ts">
/**
 * 橙分支手动输入门槛：重拍 N 次仍未识别后开放"手动输入编号/无码登记"。
 * v0.3.1 由 3 降为 1（契约 8.2 门槛决议，覆盖 PRD 425）。
 * RoomInventory.openManual 使用同一数值，保持一致。
 */
const ORANGE_MANUAL_THRESHOLD = 1

defineProps<{
  show: boolean
  retryCount: number
  photoUrl: string
}>()

const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'retake'): void
  (e: 'manual'): void
  (e: 'noCode'): void
}>()
</script>

<style scoped lang="scss">
.orange {
  padding: 16px 16px calc(18px + env(safe-area-inset-bottom));

  &__title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 12px;
  }

  &__photo {
    width: 100%;
    max-height: 32vh;
    object-fit: contain;
    background: #f7f8fa;
    border-radius: 10px;
    margin-bottom: 12px;
  }

  &__tips {
    margin: 0 0 10px;
    padding-left: 4px;
    color: #646566;
    font-size: 14px;
    line-height: 1.9;
    list-style: none;
  }

  &__count {
    text-align: center;
    font-size: 13px;
    color: #ee0a24;
    margin-bottom: 12px;
  }

  &__retake {
    height: 50px;
    font-size: 16px;
    font-weight: 600;
  }

  &__divider {
    text-align: center;
    color: #969799;
    font-size: 12px;
    margin: 16px 0 10px;
  }

  &__manual {
    height: 48px;
    margin-bottom: 10px;
    background: #fff;
    color: #1989fa;
    border: 1px solid #1989fa;
  }

  &__nocode {
    height: 48px;
    color: #969799;
  }

  &__hint {
    margin-top: 12px;
    text-align: center;
    font-size: 12px;
    color: #969799;
    line-height: 1.6;
  }
}
</style>
