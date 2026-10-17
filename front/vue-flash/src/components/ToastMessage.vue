<!-- 轻量全局提示：由父组件控制 message 与自动消失时间 -->
<script setup lang="ts">
withDefaults(
  defineProps<{
    /** 提示内容，空串时不显示 */
    message: string
    /** 提示类型 */
    type?: 'success' | 'error'
  }>(),
  { type: 'error' },
)
</script>

<template>
  <Teleport to="body">
    <Transition name="toast">
      <div v-if="message" class="toast" :class="type" role="status">{{ message }}</div>
    </Transition>
  </Teleport>
</template>

<style scoped lang="scss">
.toast {
  position: fixed;
  top: 24px;
  left: 50%;
  z-index: 1200;
  max-width: min(560px, calc(100vw - 48px));
  padding: 10px 18px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: var(--bg-card);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.16);
  font-family: 'Noto Sans SC';
  font-size: 14px;
  line-height: 20px;
  color: var(--text-primary);
  transform: translateX(-50%);

  &.success {
    border-color: var(--accent);
    color: var(--accent);
  }

  &.error {
    border-color: var(--danger);
    color: var(--danger);
  }
}

.toast-enter-active,
.toast-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translate(-50%, -8px);
}
</style>
