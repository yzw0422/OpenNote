<!-- 通用确认弹窗：用于删除文档、清空知识库等危险操作 -->
<script setup lang="ts">
defineProps<{
  /** 是否显示 */
  open: boolean
  /** 标题 */
  title: string
  /** 描述文案 */
  message: string
  /** 确认按钮文案 */
  confirmText: string
  /** 取消按钮文案 */
  cancelText: string
  /** 是否为危险操作（确认按钮标红） */
  danger?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'confirm'): void
}>()

/** 关闭弹窗 */
function close() {
  emit('update:open', false)
}

/** 点击确认：先关闭再抛出事件 */
function confirm() {
  emit('confirm')
  close()
}
</script>

<template>
  <Teleport to="body">
    <Transition name="dialog">
      <div v-if="open" class="overlay" @click.self="close">
        <div class="dialog" role="dialog" aria-modal="true">
          <h2 class="dialog-title">{{ title }}</h2>
          <p class="dialog-message">{{ message }}</p>
          <div class="dialog-actions">
            <button type="button" class="btn cancel" @click="close">{{ cancelText }}</button>
            <button type="button" class="btn confirm" :class="{ danger }" @click="confirm">
              {{ confirmText }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped lang="scss">
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: rgba(0, 0, 0, 0.4);
}

.dialog {
  width: 360px;
  max-width: calc(100vw - 48px);
  padding: 24px;
  border-radius: 12px;
  background-color: var(--bg-card);
  border: 1px solid var(--border-color);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.16);

  .dialog-title {
    margin: 0;
    font-family: 'Noto Sans SC';
    font-size: 17px;
    font-weight: 600;
    line-height: 24px;
    color: var(--text-primary);
  }

  .dialog-message {
    margin: 10px 0 0;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    line-height: 22px;
    color: var(--text-secondary);
  }

  .dialog-actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
    margin-top: 24px;

    .btn {
      min-width: 72px;
      height: 36px;
      padding: 0 16px;
      border-radius: 8px;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      cursor: pointer;
      transition:
        background-color 0.2s,
        color 0.2s,
        border-color 0.2s;

      &.cancel {
        border: 1px solid var(--border-color);
        background-color: transparent;
        color: var(--text-secondary);

        &:hover {
          background-color: var(--bg-hover);
          color: var(--text-primary);
        }
      }

      &.confirm {
        border: none;
        background-color: var(--accent);
        color: var(--text-on-accent);

        &:hover {
          background-color: var(--accent-strong);
        }

        &.danger {
          background-color: var(--danger);

          &:hover {
            filter: brightness(0.94);
          }
        }
      }
    }
  }
}

.dialog-enter-active,
.dialog-leave-active {
  transition: opacity 0.2s ease;
}

.dialog-enter-from,
.dialog-leave-to {
  opacity: 0;
}
</style>
