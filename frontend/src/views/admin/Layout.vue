<template>
  <el-container class="admin-layout">
    <el-aside width="220px" class="admin-aside">
      <div class="admin-logo">StreamGear 后台</div>
      <el-menu
        :default-active="activeMenu"
        router
        background-color="#001529"
        text-color="#c0c4cc"
        active-text-color="#fff"
      >
        <el-menu-item index="/dashboard">进度看板</el-menu-item>
        <el-menu-item index="/batches">批次管理</el-menu-item>
        <el-menu-item index="/todos">待办工作台</el-menu-item>
        <el-menu-item index="/records">记录总览</el-menu-item>
        <el-menu-item index="/rooms">房间管理</el-menu-item>
        <el-menu-item index="/dict">资产类型字典</el-menu-item>
        <el-menu-item index="/exports">导出</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="admin-header">
        <span>直播间设备清点系统</span>
        <el-button text @click="onLogout">退出登录</el-button>
      </el-header>
      <el-main class="admin-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAdminAuthStore } from '@/stores/adminAuth'

const route = useRoute()
const router = useRouter()
const auth = useAdminAuthStore()
const activeMenu = computed(() => {
  // 房间详情等子页高亮其父级菜单
  if (route.path.startsWith('/rooms/')) return '/rooms'
  return route.path
})

async function onLogout() {
  await auth.logout()
  router.replace('/login')
}
</script>
