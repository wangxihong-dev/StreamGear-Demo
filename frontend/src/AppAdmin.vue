<template>
  <el-config-provider :locale="zhCn">
    <router-view />
  </el-config-provider>
</template>

<script setup lang="ts">
/** PC 后台根组件：Element Plus 中文语言包 + router-view */
import zhCn from 'element-plus/es/locale/lang/zh-cn'
</script>
