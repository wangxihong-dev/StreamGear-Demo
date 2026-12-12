<template>
  <div class="login-wrapper">
    <div class="login-card">
      <h1>StreamGear 后台</h1>
      <p class="login-sub">直播间设备清点系统 · 队长工作台</p>
      <el-input
        v-model="password"
        type="password"
        placeholder="请输入口令"
        show-password
        size="large"
        @keyup.enter="onSubmit"
      />
      <el-button
        type="primary"
        size="large"
        style="width: 100%; margin-top: 18px"
        :loading="loading"
        @click="onSubmit"
      >
        登录
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
/** F-12 后台口令登录（13.1/13.2）；登录态为 HttpOnly cookie */
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAdminAuthStore } from '@/stores/adminAuth'
import { ApiError } from '@/api/http'
import { ErrorCode } from '@/api/types'

const router = useRouter()
const auth = useAdminAuthStore()
const password = ref('')
const loading = ref(false)

async function onSubmit() {
  if (!password.value.trim()) {
    ElMessage.warning('请输入口令')
    return
  }
  loading.value = true
  try {
    await auth.login(password.value)
    router.replace('/dashboard')
  } catch (e) {
    // 4011 口令错误：内联提示；其余错误走统一错误码
    if (e instanceof ApiError && e.code === ErrorCode.BAD_PASSWORD) {
      ElMessage.error('口令错误，请重试')
    } else if (e instanceof ApiError) {
      ElMessage.error(e.message)
    } else {
      ElMessage.error('登录失败，请稍后重试')
    }
  } finally {
    loading.value = false
  }
}
</script>

<style scoped lang="scss">
.login-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  background: linear-gradient(160deg, #10243e 0%, #0b1624 100%);
}

.login-card {
  width: 360px;
  padding: 36px 32px 30px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.25);

  h1 {
    margin: 0 0 4px;
    font-size: 24px;
    text-align: center;
    color: #1f2d3d;
  }
}

.login-sub {
  margin: 0 0 24px;
  text-align: center;
  font-size: 13px;
  color: #909399;
}
</style>
