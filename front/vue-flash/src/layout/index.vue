<script setup lang="ts">
import { RouterView } from 'vue-router'
import layoutaside from './layoutaside.vue'
</script>

<template>
  <div class="layout">
    <layoutaside />
    <main class="content">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

.content {
  flex: 1;
  min-width: 0;
  overflow-y: auto;
  background: var(--bg-page);
}
</style>
