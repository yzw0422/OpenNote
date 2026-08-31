<script setup lang="ts">
defineProps<{ title: string; description?: string }>()
</script>

<template>
  <section class="module-placeholder">
    <h1>{{ title }}</h1>
    <p>{{ description ?? '该模块骨架已就绪，等待业务功能接入。' }}</p>
  </section>
</template>

<style scoped>
.module-placeholder { padding: 40px; }
.module-placeholder h1 { margin: 0 0 8px; font-size: 24px; }
.module-placeholder p { color: #777; }
</style>
