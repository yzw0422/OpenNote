<!-- 分类管理弹窗：新建分类、拖拽排序、删除分类（会删除分类下的笔记） -->
<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import type { CategoryItem } from '@/types'

const props = defineProps<{
  open: boolean
  categories: CategoryItem[]
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'create', category: string): void
  (e: 'reorder', categories: string[]): void
  (e: 'delete', category: string): void
}>()

const { t } = useI18n()
const PREDEFINED = new Set(['work', 'study', 'life', 'project', 'other'])

const newCategory = ref('')
const deleteTarget = ref<CategoryItem | null>(null)
const dragIndex = ref<number | null>(null)
const dragOverIndex = ref<number | null>(null)

function close() {
  emit('update:open', false)
}

function isPreset(category: string) {
  return PREDEFINED.has(category)
}

function createCategory() {
  const name = newCategory.value.trim()
  if (!name) return
  if (props.categories.some((item) => item.key === name || item.label === name)) return
  emit('create', name)
  newCategory.value = ''
}

function onDragStart(index: number, event: DragEvent) {
  dragIndex.value = index
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(index))
  }
}

function onDragOver(index: number) {
  dragOverIndex.value = index
}

function onDrop(index: number) {
  const from = dragIndex.value
  dragIndex.value = null
  dragOverIndex.value = null
  if (from === null || from === index) return
  const list = [...props.categories]
  const [moved] = list.splice(from, 1)
  if (!moved) return
  list.splice(index, 0, moved)
  emit(
    'reorder',
    list.map((item) => item.key),
  )
}

function onDragEnd() {
  dragIndex.value = null
  dragOverIndex.value = null
}

function confirmDelete() {
  if (!deleteTarget.value) return
  emit('delete', deleteTarget.value.key)
  deleteTarget.value = null
}
</script>

<template>
  <Teleport to="body">
    <Transition name="category-dialog">
      <div v-if="props.open" class="overlay" @click.self="close">
        <div class="panel" role="dialog" aria-modal="true">
          <header class="panel-head">
            <div>
              <h2 class="panel-title">{{ t('note.categoryManager.title') }}</h2>
              <p class="panel-hint">{{ t('note.categoryManager.hint') }}</p>
            </div>
            <button type="button" class="close" :aria-label="t('note.categoryManager.close')" @click="close">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M6 6l12 12M18 6L6 18"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                />
              </svg>
            </button>
          </header>

          <div class="create-row">
            <input
              v-model="newCategory"
              type="text"
              :placeholder="t('note.categoryManager.addPlaceholder')"
              @keydown.enter="createCategory"
            />
            <button type="button" :disabled="!newCategory.trim()" @click="createCategory">
              + {{ t('note.categoryManager.add') }}
            </button>
          </div>

          <div class="category-list">
            <p v-if="!categories.length" class="empty">
              {{ t('note.categoryManager.empty') }}
            </p>
            <template v-else>
              <div
                v-for="(item, index) in categories"
                :key="item.key || '__none__'"
                class="category-item"
                :class="{ dragging: dragOverIndex === index }"
                draggable="true"
                @dragstart="onDragStart(index, $event)"
                @dragover.prevent="onDragOver(index)"
                @drop.prevent="onDrop(index)"
                @dragend="onDragEnd"
              >
                <svg class="drag-handle" width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <circle cx="9" cy="6" r="1.5" />
                  <circle cx="15" cy="6" r="1.5" />
                  <circle cx="9" cy="12" r="1.5" />
                  <circle cx="15" cy="12" r="1.5" />
                  <circle cx="9" cy="18" r="1.5" />
                  <circle cx="15" cy="18" r="1.5" />
                </svg>
                <svg class="folder-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                  <path
                    d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"
                    stroke="currentColor"
                    stroke-width="1.8"
                    stroke-linejoin="round"
                  />
                </svg>
                <span class="category-name">{{ item.label }}</span>
                <span class="category-count">({{ item.count }})</span>
                <button
                  v-if="!isPreset(item.key)"
                  type="button"
                  class="delete-btn"
                  :aria-label="t('note.categoryManager.delete')"
                  @click="deleteTarget = item"
                >
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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
            </template>
          </div>

          <footer class="panel-foot">
            {{ t('note.categoryManager.presetHint') }}
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>

  <ConfirmDialog
    :open="!!deleteTarget"
    :title="t('note.categoryManager.deleteTitle')"
    :message="
      t('note.categoryManager.deleteConfirm', {
        name: deleteTarget?.label || '',
        n: deleteTarget?.count ?? 0,
      })
    "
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
  width: 440px;
  max-width: 100%;
  max-height: 80vh;
  padding: 24px;
  border-radius: 12px;
  background-color: var(--bg-card);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.16);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;

  .panel-title {
    margin: 0;
    font-family: 'Noto Sans SC';
    font-size: 16px;
    font-weight: 500;
    color: var(--text-primary);
  }

  .panel-hint {
    margin: 5px 0 0;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }

  .close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 26px;
    height: 26px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }
}

.create-row {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;

  input {
    flex: 1;
    padding: 7px 12px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: var(--bg-soft);
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-primary);
    outline: none;

    &::placeholder {
      color: var(--text-muted);
    }

    &:focus {
      border-color: var(--accent);
    }
  }

  button {
    flex-shrink: 0;
    padding: 7px 14px;
    border: none;
    border-radius: 8px;
    background-color: var(--accent);
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-on-accent);
    cursor: pointer;

    &:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
  }
}

.category-list {
  flex: 1;
  overflow-y: auto;
  min-height: 80px;

  .empty {
    margin: 0;
    padding: 32px 0;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }
}

.category-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-top: 2px solid transparent;
  border-radius: 8px;
  color: var(--text-secondary);
  cursor: default;
  transition:
    background-color 0.2s,
    border-color 0.2s;

  &:hover {
    background-color: var(--bg-soft);
  }

  &.dragging {
    border-top-color: var(--accent);
    background-color: var(--bg-soft);
  }

  .drag-handle {
    flex-shrink: 0;
    color: var(--text-muted);
    cursor: grab;
    user-select: none;
  }

  .folder-icon {
    flex-shrink: 0;
    color: var(--text-muted);
  }

  .category-name {
    flex: 0 1 auto;
    min-width: 0;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .category-count {
    flex-shrink: 0;
    margin-right: auto;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }

  .delete-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 26px;
    height: 26px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--text-muted);
    opacity: 0;
    cursor: pointer;
    transition:
      opacity 0.2s,
      color 0.2s,
      background-color 0.2s;

    &:hover {
      color: var(--danger);
      background-color: var(--bg-hover);
    }
  }

  &:hover .delete-btn {
    opacity: 1;
  }
}

.panel-foot {
  margin-top: 12px;
  text-align: center;
  font-family: 'Noto Sans SC';
  font-size: 12px;
  color: var(--text-muted);
}

.category-dialog-enter-active,
.category-dialog-leave-active {
  transition: opacity 0.2s ease;
}

.category-dialog-enter-from,
.category-dialog-leave-to {
  opacity: 0;
}
</style>
