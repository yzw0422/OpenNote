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
  min-height: 100vh;
}

.content {
  flex: 1;
  min-width: 0;
  overflow: auto;
  background: var(--bg-page);
}
</style>
