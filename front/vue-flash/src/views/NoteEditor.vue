<!-- 笔记编辑页占位：后续实现标题、正文、分类和标签编辑 -->
<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <div class="note-editor-placeholder">
    <p>{{ t('page.developing') }}</p>
  </div>
</template>

<style scoped lang="scss">
.note-editor-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 14px;
  color: var(--text-muted);
}
</style>
