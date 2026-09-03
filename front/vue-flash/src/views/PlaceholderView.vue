<!-- 临时跳转组件 -->
<script setup lang="ts">
defineProps<{
  title: string
}>()
</script>

<template>
  <div class="placeholder">
    <h2>{{ title }}</h2>
    <p>页面开发中…</p>
  </div>
</template>

<style scoped>
.placeholder {
  padding: 40px;
}

.placeholder h2 {
  margin: 0 0 8px;
}

.placeholder p {
  color: #888;
}
</style>
