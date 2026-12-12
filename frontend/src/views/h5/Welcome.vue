<template>
  <div class="welcome">
    <div class="welcome__header">
      <div class="welcome__logo">StreamGear</div>
      <div class="welcome__subtitle">直播间设备清点</div>
    </div>

    <div class="welcome__body">
      <div class="welcome__section-title">请选择你的身份</div>
      <div class="welcome__roles">
        <button type="button"
          class="role-card"
          :aria-pressed="role === 'tech'" :class="{ 'role-card--active': role === 'tech' }"
          @click="role = 'tech'"
        >
          <div class="role-card__icon"><van-icon name="photograph" /></div>
          <div class="role-card__name">技术人员</div>
          <div class="role-card__desc">集中盘点 · 勾选房间认领</div>
        </button>
        <button type="button"
          class="role-card"
          :aria-pressed="role === 'store_manager'" :class="{ 'role-card--active': role === 'store_manager' }"
          @click="role = 'store_manager'"
        >
          <div class="role-card__icon"><van-icon name="shop-o" /></div>
          <div class="role-card__name">店长</div>
          <div class="role-card__desc">日常自查 · 清点长期负责房间</div>
        </button>
      </div>

      <van-field
        v-model="name"
        class="welcome__name"
        label="姓名"
        placeholder="请填写你的姓名"
        maxlength="20"
        clearable
        :border="false"
      />

      <van-button
        block
        round
        class="welcome__enter"
        :type="canEnter ? 'primary' : 'default'"
        :disabled="!canEnter"
        @click="onEnter"
      >
        进入
      </van-button>
    </div>
  </div>
</template>

<script setup lang="ts">
/** F-01 欢迎页：身份二选一 + 姓名（本地记住，下次带出，可改） */
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { showToast } from 'vant'
import { useIdentityStore } from '@/stores/identity'
import type { PhotographerRole } from '@/api/types'

const router = useRouter()
const identity = useIdentityStore()

// 自动带出上次身份与姓名
const role = ref<PhotographerRole | null>(identity.role)
const name = ref(identity.name ?? '')

const canEnter = computed(() => role.value !== null && name.value.trim().length > 0)

function onEnter() {
  if (!role.value) {
    showToast('请选择身份')
    return
  }
  if (!name.value.trim()) {
    showToast('请填写姓名')
    return
  }
  identity.setIdentity(role.value, name.value)
  router.replace(role.value === 'tech' ? '/tech' : '/manager')
}
</script>

<style scoped lang="scss">
.welcome {
  min-height: 100vh;
  background: #fff;
  display: flex;
  flex-direction: column;

  &__header {
    padding: 56px 24px 24px;
    text-align: left;
    max-width: 540px;
    width: 100%;
    margin: 0 auto;
    color: var(--sg-text);
  }
  &__logo {
    font-size: 38px;
    font-weight: 700;
    letter-spacing: -1.4px;
  }
  &__subtitle {
    margin-top: 6px;
    font-size: 15px;
    color: var(--sg-text-2);
  }
  &__body {
    flex: 1;
    padding: 16px 20px 40px;
    width: 100%;
    max-width: 540px;
    margin: 0 auto;
  }
  &__section-title {
    font-size: 15px;
    color: var(--sg-text-2);
    margin-bottom: 12px;
  }
  &__name {
    margin-top: 18px;
    border: 1px solid var(--sg-border);
    border-radius: 10px;
    padding: 4px 12px;
  }
  &__enter {
    margin-top: 24px;
    height: 50px;
    font-size: 17px;
  }
}

.role-card {
  font: inherit;
  color: var(--sg-text);
  background: var(--sg-card);
  border: 1px solid var(--sg-border);
  border-radius: 18px;
  padding: 20px 12px;
  text-align: center;
  flex: 1;
  transition: border-color 0.15s, background 0.15s;

  &__icon {
    color: var(--sg-primary);
    font-size: 28px;
    line-height: 1;
  }
  &__name {
    margin-top: 10px;
    font-size: 17px;
    font-weight: 600;
  }
  &__desc {
    margin-top: 4px;
    font-size: 12px;
    color: var(--sg-text-3);
  }
  &--active {
    border-color: var(--sg-primary);
    background: rgba(25, 137, 250, 0.06);
  }
}

.welcome__roles {
  display: flex;
  gap: 14px;
}
</style>
