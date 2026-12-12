<template>
  <router-view v-slot="{ Component }">
    <keep-alive :include="['TechHome', 'ManagerHome']">
      <component :is="Component" />
    </keep-alive>
  </router-view>
</template>

<script setup lang="ts">
/**
 * H5 根组件：router-view 为主。
 * 对首页做 keep-alive，避免从认领/清点页返回时重复拉取批次。
 */
</script>
