<script setup lang="ts">
import { RouterView } from 'vue-router'
</script>

<template><main class="auth-layout"><RouterView /></main></template>

<style scoped>
.auth-layout { min-height: 100vh; display: grid; place-items: center; padding: 24px; background: #faf5e6; }
</style>
