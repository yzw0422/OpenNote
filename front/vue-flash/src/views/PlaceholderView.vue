<!-- 临时跳转组件 -->
<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{
  titleKey: string
}>()

const { t } = useI18n()
</script>

<template>
  <div class="placeholder">
    <h2>{{ t(titleKey) }}</h2>
    <p>{{ t('page.developing') }}</p>
  </div>
</template>

<style scoped>
.placeholder {
  padding: 40px;
}

.placeholder h2 {
  color: var(--text-primary);
  margin: 0 0 8px;
}

.placeholder p {
  color: var(--text-muted);
}
</style>
