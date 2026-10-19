<!-- 分类管理弹窗：新增、重命名、删除笔记分类（当前为静态数据） -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import ConfirmDialog from '@/components/ConfirmDialog.vue'

const props = defineProps<{
  /** 是否显示弹窗 */
  open: boolean
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'changed'): void
}>()

const { t } = useI18n()

interface NoteCategory {
  id: string
  /** 自定义分类名称；预设分类使用 i18nKey */
  name: string
  i18nKey?: string
  count: number
  color: string
  /** 预设分类不可删除 */
  preset?: boolean
}

const COLORS = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#9254de', '#13c2c2'] as const

/** 静态分类数据，后续替换为后端接口 */
const categories = ref<NoteCategory[]>([
  { id: 'work', name: '', i18nKey: 'note.categories.work', count: 3, color: COLORS[0], preset: true },
  { id: 'study', name: '', i18nKey: 'note.categories.study', count: 3, color: COLORS[1], preset: true },
  { id: 'project', name: '', i18nKey: 'note.categories.project', count: 2, color: COLORS[2], preset: true },
  { id: 'life', name: '', i18nKey: 'note.categories.life', count: 0, color: COLORS[3], preset: true },
  { id: 'other', name: '', i18nKey: 'note.categories.other', count: 1, color: COLORS[4], preset: true },
])

const newName = ref('')
const error = ref('')
const deleteTarget = ref<NoteCategory | null>(null)
const addInput = ref<HTMLInputElement | null>(null)

const deleteLabel = computed(() =>
  deleteTarget.value ? categoryName(deleteTarget.value) : '',
)

/** 系统分类走 i18n，自定义分类直接显示名称 */
function categoryName(category: NoteCategory) {
  return category.i18nKey ? t(category.i18nKey) : category.name
}

/** 关闭弹窗 */
function close() {
  emit('update:open', false)
}

/** 校验分类名：非空且不重名 */
function validateName(name: string, excludeId?: string) {
  if (!name) {
    error.value = t('note.categoryManager.nameRequired')
    return false
  }
  const exists = categories.value.some(
    (category) =>
      category.id !== excludeId &&
      categoryName(category).toLowerCase() === name.toLowerCase(),
  )
  if (exists) {
    error.value = t('note.categoryManager.nameExists')
    return false
  }
  error.value = ''
  return true
}

/** 新增分类 */
function addCategory() {
  const name = newName.value.trim()
  if (!validateName(name)) return

  categories.value.push({
    id: `category-${Date.now().toString(36)}`,
    name,
    count: 0,
    color: COLORS[categories.value.length % COLORS.length] ?? COLORS[0],
  })
  newName.value = ''
  error.value = ''
  emit('changed')
  void nextTick(() => addInput.value?.focus())
}

/** 打开删除确认 */
function askDelete(category: NoteCategory) {
  deleteTarget.value = category
}

/** 确认删除 */
function confirmDelete() {
  const target = deleteTarget.value
  if (!target) return
  categories.value = categories.value.filter((category) => category.id !== target.id)
  deleteTarget.value = null
  emit('changed')
}

/** 每次打开时重置临时状态并聚焦输入框 */
watch(
  () => props.open,
  (open) => {
    if (!open) return
    newName.value = ''
    error.value = ''
    deleteTarget.value = null
    void nextTick(() => addInput.value?.focus())
  },
)
</script>

<template>
  <Teleport to="body">
    <Transition name="category-dialog">
      <div v-if="open" class="overlay" @click.self="close">
        <div
          class="panel"
          role="dialog"
          aria-modal="true"
          aria-labelledby="category-dialog-title"
        >
          <header class="panel-head">
            <div>
              <h2 id="category-dialog-title" class="panel-title">
                {{ t('note.categoryManager.title') }}
              </h2>
              <p class="panel-hint">{{ t('note.categoryManager.hint') }}</p>
            </div>
            <button
              type="button"
              class="close"
              :aria-label="t('note.categoryManager.close')"
              @click="close"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M6 6l12 12M18 6L6 18"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                />
              </svg>
            </button>
          </header>

          <!-- 新增分类 -->
          <div class="add-row">
            <input
              ref="addInput"
              v-model="newName"
              type="text"
              maxlength="20"
              :placeholder="t('note.categoryManager.addPlaceholder')"
              @keydown.enter.prevent="addCategory"
            />
            <button
              type="button"
              class="add-btn"
              :disabled="!newName.trim()"
              @click="addCategory"
            >
              {{ t('note.categoryManager.add') }}
            </button>
          </div>
          <p v-if="error" class="error">{{ error }}</p>

          <div class="panel-body">
            <div v-if="!categories.length" class="empty">
              {{ t('note.categoryManager.empty') }}
            </div>

            <ul v-else class="category-list">
              <li v-for="category in categories" :key="category.id" class="category-item">
                <span class="dot" :style="{ backgroundColor: category.color }"></span>

                <div class="category-main">
                  <span class="category-name">{{ categoryName(category) }}</span>
                  <span class="category-count">({{ category.count }})</span>
                </div>

                <!-- 预设分类不可删除；自定义分类的删除按钮仅在悬停该行时显示 -->
                <div v-if="!category.preset" class="item-actions">
                  <button
                    type="button"
                    class="icon-btn danger"
                    :aria-label="t('note.categoryManager.delete')"
                    @click="askDelete(category)"
                  >
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                      <path
                        d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m2 0v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6m3 4v6m4-6v6"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                      />
                    </svg>
                  </button>
                </div>
              </li>
            </ul>
          </div>

          <footer class="panel-foot">
            <span>{{ t('note.categoryManager.categoryCount', { n: categories.length }) }}</span>
            <span class="preset-hint">{{ t('note.categoryManager.presetHint') }}</span>
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>

  <ConfirmDialog
    :open="!!deleteTarget"
    :title="t('note.categoryManager.deleteTitle')"
    :message="t('note.categoryManager.deleteConfirm', { name: deleteLabel })"
    :confirm-text="t('note.categoryManager.delete')"
    :cancel-text="t('note.categoryManager.cancel')"
    danger
    @update:open="deleteTarget = null"
    @confirm="confirmDelete"
  />
</template>

<style scoped lang="scss">
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background-color: rgba(0, 0, 0, 0.4);
}

.panel {
  display: flex;
  flex-direction: column;
  width: 480px;
  max-width: 100%;
  max-height: calc(100vh - 48px);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-card);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.16);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 24px;
  border-bottom: 1px solid var(--border-color);

  .panel-title {
    margin: 0;
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 17px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .panel-hint {
    margin: 6px 0 0;
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 12px;
    line-height: 18px;
    color: var(--text-muted);
  }

  .close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 30px;
    height: 30px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }
}

.add-row {
  display: flex;
  gap: 8px;
  padding: 16px 24px 0;

  input {
    flex: 1;
    min-width: 0;
    height: 36px;
    box-sizing: border-box;
    padding: 0 12px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: var(--bg-card);
    color: var(--text-primary);
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 13px;
    outline: none;

    &::placeholder {
      color: var(--text-placeholder);
    }

    &:focus {
      border-color: var(--accent);
    }
  }

  .add-btn {
    flex-shrink: 0;
    padding: 0 18px;
    border: none;
    border-radius: 8px;
    background-color: var(--accent);
    color: var(--text-on-accent);
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 13px;
    cursor: pointer;
    transition: background-color 0.2s;

    &:hover:not(:disabled) {
      background-color: var(--accent-strong);
    }

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
  }
}

.error {
  margin: 8px 24px 0;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  color: var(--danger);
}

.panel-body {
  flex: 1;
  min-height: 160px;
  max-height: 360px;
  padding: 12px 24px;
  overflow-y: auto;
}

.category-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.category-item {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 48px;
  margin: 0 -10px;
  padding: 6px 10px;
  border-bottom: 1px solid var(--border-color);
  border-radius: 8px;
  transition:
    background-color 0.2s,
    box-shadow 0.2s;

  &:hover {
    background-color: var(--bg-hover);
    box-shadow: 0 2px 8px rgb(0 0 0 / 8%);
  }

  &:last-child {
    border-bottom: none;
  }

  .dot {
    width: 10px;
    height: 10px;
    flex-shrink: 0;
    border-radius: 50%;
  }

  .category-main {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: baseline;
    gap: 6px;
  }

  .category-name {
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 14px;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .category-count {
    flex-shrink: 0;
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 12px;
    color: var(--text-muted);
  }

  .item-actions {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.15s;
  }

  &:hover .item-actions,
  &:focus-within .item-actions {
    opacity: 1;
    pointer-events: auto;
  }

  .icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    transition:
      color 0.2s,
      background-color 0.2s;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }

    &.danger:hover {
      color: var(--danger);
      background-color: var(--bg-hover-strong);
    }
  }
}

.empty {
  padding: 48px 0;
  text-align: center;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 13px;
  color: var(--text-muted);
}

.panel-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 24px;
  border-top: 1px solid var(--border-color);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  color: var(--text-muted);
}

.preset-hint {
  color: var(--text-muted);
}

.category-dialog-enter-active,
.category-dialog-leave-active {
  transition: opacity 0.2s ease;

  .panel {
    transition: transform 0.2s ease;
  }
}

.category-dialog-enter-from,
.category-dialog-leave-to {
  opacity: 0;

  .panel {
    transform: translateY(8px) scale(0.98);
  }
}
</style>
