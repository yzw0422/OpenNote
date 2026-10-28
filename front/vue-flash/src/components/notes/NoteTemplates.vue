<!-- 笔记模板弹窗：选择套用、从当前笔记保存、编辑/删除/排序 -->
<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { noteTemplatesApi } from '@/api/noteTemplates'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import type { NoteTemplate } from '@/types'

const props = defineProps<{
  open: boolean
  noteTitle: string
  noteContent: string
  noteCategory: string
  noteTags: string[]
  /** 打开时直接显示“保存当前笔记为模板”表单 */
  saveCurrent?: boolean
  /** 保存成功后自动关闭弹窗 */
  closeOnSave?: boolean
  /** 管理模板时隐藏“把当前笔记存为模板” */
  hideSaveCurrent?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'notify', message: string, type: 'success' | 'error'): void
  (e: 'changed'): void
}>()

const { t } = useI18n()
const templates = ref<NoteTemplate[]>([])
const loading = ref(false)
const failed = ref(false)
const showForm = ref(false)
const editingId = ref<string | null>(null)
const saving = ref(false)
const deleteTarget = ref<NoteTemplate | null>(null)
const managerMode = ref(false)
const dragIndex = ref<number | null>(null)
const dragOverIndex = ref<number | null>(null)
const showList = computed(() => !props.saveCurrent || managerMode.value)

const form = reactive({
  name: '',
  title: '',
  category: '',
  tags: '',
  content: '',
})

function resetForm() {
  form.name = ''
  form.title = ''
  form.category = ''
  form.tags = ''
  form.content = ''
  editingId.value = null
}

function close() {
  emit('update:open', false)
}

async function loadTemplates() {
  loading.value = true
  failed.value = false
  try {
    templates.value = await noteTemplatesApi.list()
  } catch {
    failed.value = true
    emit('notify', t('note.templateLoadFailed'), 'error')
  } finally {
    loading.value = false
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return
    deleteTarget.value = null
    managerMode.value = false
    if (props.saveCurrent) {
      saveCurrent()
    } else {
      showForm.value = false
      resetForm()
    }
    void loadTemplates()
  },
)

function openCreate() {
  resetForm()
  showForm.value = true
}

function openManager() {
  showForm.value = false
  resetForm()
  managerMode.value = true
}

function saveCurrent() {
  resetForm()
  form.name = props.noteTitle || t('note.untitled')
  form.title = props.noteTitle
  form.category = props.noteCategory
  form.tags = props.noteTags.join(', ')
  form.content = props.noteContent
  showForm.value = true
}

function openEdit(template: NoteTemplate) {
  editingId.value = template.id
  form.name = template.name
  form.title = template.title
  form.category = template.category
  form.tags = (template.tags ?? []).join(', ')
  form.content = template.content
  showForm.value = true
}

async function submitForm() {
  if (!form.name.trim() || saving.value) return
  saving.value = true
  const payload = {
    name: form.name.trim(),
    title: form.title,
    category: form.category,
    tags: form.tags.split(',').map((tag) => tag.trim()).filter(Boolean),
    content: form.content,
  }
  try {
    if (editingId.value) {
      await noteTemplatesApi.update(editingId.value, payload)
    } else {
      await noteTemplatesApi.create(payload)
    }
    emit('notify', t('note.templateSaved'), 'success')
    showForm.value = false
    resetForm()
    await loadTemplates()
    emit('changed')
    if (props.closeOnSave && !managerMode.value) close()
  } catch {
    emit('notify', t('note.templateSaveFailed'), 'error')
  } finally {
    saving.value = false
  }
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  try {
    await noteTemplatesApi.remove(deleteTarget.value.id)
    deleteTarget.value = null
    emit('notify', t('note.templateDeleted'), 'success')
    await loadTemplates()
    emit('changed')
  } catch {
    emit('notify', t('note.templateDeleteFailed'), 'error')
  }
}

/** 拖拽排序并把完整顺序提交给后端 */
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

async function onDrop(index: number) {
  const from = dragIndex.value
  dragIndex.value = null
  dragOverIndex.value = null
  if (from === null || from === index) return
  const next = [...templates.value]
  const [moved] = next.splice(from, 1)
  if (!moved) return
  next.splice(index, 0, moved)
  templates.value = next
  try {
    await noteTemplatesApi.reorder(next.map((item) => item.id))
    emit('changed')
  } catch {
    emit('notify', t('note.templateSaveFailed'), 'error')
    await loadTemplates()
  }
}

function onDragEnd() {
  dragIndex.value = null
  dragOverIndex.value = null
}

function categoryLabel(category: string) {
  if (!category) return ''
  const known = ['work', 'study', 'life', 'project', 'other']
  return known.includes(category) ? t(`note.categories.${category}`) : category
}
</script>

<template>
  <Teleport to="body">
    <Transition name="template-dialog">
      <div v-if="open" class="overlay" @click.self="close">
        <div class="panel" role="dialog" aria-modal="true">
          <header class="panel-head">
            <div>
              <h2 class="panel-title">
                {{
                  managerMode
                    ? t('note.templateTitle')
                    : props.saveCurrent
                      ? t('note.templateSaveCurrent')
                      : t('note.templateTitle')
                }}
              </h2>
              <p class="panel-hint">{{ t('note.templateHint') }}</p>
            </div>
            <button type="button" class="close" :aria-label="t('note.templateClose')" @click="close">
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

          <div v-if="showList" class="toolbar">
            <button type="button" class="primary-btn" @click="openCreate">
              {{ t('note.templateNew') }}
            </button>
            <button
              v-if="!hideSaveCurrent"
              type="button"
              class="ghost-btn"
              @click="saveCurrent"
            >
              {{ t('note.templateSaveCurrent') }}
            </button>
          </div>

          <div v-if="showForm" class="form">
            <label>
              <span>{{ t('note.templateName') }}</span>
              <input v-model="form.name" :placeholder="t('note.templateNamePlaceholder')" />
            </label>
            <label>
              <span>{{ t('note.templateTitleField') }}</span>
              <input v-model="form.title" :placeholder="t('note.titlePlaceholder')" />
            </label>
            <label>
              <span>{{ t('note.category') }}</span>
              <input v-model="form.category" :placeholder="t('note.categoryPlaceholder')" />
            </label>
            <label>
              <span>{{ t('note.tags') }}</span>
              <input v-model="form.tags" :placeholder="t('note.tagsPlaceholder')" />
            </label>
            <label class="full">
              <span>{{ t('note.templateContent') }}</span>
              <textarea v-model="form.content" rows="8"></textarea>
            </label>
            <div class="form-actions">
              <button
                v-if="props.saveCurrent"
                type="button"
                class="ghost-btn manage-form-btn"
                @click="openManager"
              >
                {{ t('note.templateManage') }}
              </button>
              <button
                type="button"
                class="ghost-btn"
                @click="managerMode || !props.saveCurrent ? (showForm = false) : close()"
              >
                {{ t('note.templateCancel') }}
              </button>
              <button
                type="button"
                class="primary-btn"
                :disabled="!form.name.trim() || saving"
                @click="submitForm"
              >
                {{ saving ? t('note.saving') : t('note.templateSave') }}
              </button>
            </div>
          </div>

          <div v-if="showList" class="panel-body">
            <div v-if="loading" class="state">{{ t('note.loading') }}</div>
            <div v-else-if="failed" class="state error">{{ t('note.templateLoadFailed') }}</div>
            <div v-else-if="!templates.length" class="state">{{ t('note.templateEmpty') }}</div>
            <ul v-else class="template-list">
              <li
                v-for="(template, index) in templates"
                :key="template.id"
                class="template-item"
                :class="{ dragging: dragOverIndex === index }"
                draggable="true"
                @dragstart="onDragStart(index, $event)"
                @dragover.prevent="onDragOver(index)"
                @drop.prevent="onDrop(index)"
                @dragend="onDragEnd"
              >
                <div class="template-head">
                  <svg class="drag-handle" width="18" height="26" viewBox="0 0 24 32" fill="currentColor" aria-hidden="true">
                    <circle cx="9" cy="7" r="1.6" />
                    <circle cx="15" cy="7" r="1.6" />
                    <circle cx="9" cy="16" r="1.6" />
                    <circle cx="15" cy="16" r="1.6" />
                    <circle cx="9" cy="25" r="1.6" />
                    <circle cx="15" cy="25" r="1.6" />
                  </svg>
                  <span class="template-icon">{{ template.name.slice(0, 1) }}</span>
                  <div class="template-title">
                    <span class="template-name">{{ template.name }}</span>
                    <div class="template-badges">
                      <span v-if="template.is_default" class="badge">
                        {{ t('note.templateDefault') }}
                      </span>
                      <span v-if="template.category" class="badge">
                        {{ categoryLabel(template.category) }}
                      </span>
                    </div>
                  </div>
                </div>
                <p v-if="template.content" class="template-preview">
                  {{ template.content.slice(0, 80) }}
                </p>
                <div class="template-actions">
                  <button
                    type="button"
                    class="mini-btn"
                    :disabled="template.is_default"
                    @click="openEdit(template)"
                  >
                    {{ t('note.templateEdit') }}
                  </button>
                  <button
                    v-if="!template.is_default"
                    type="button"
                    class="mini-btn danger"
                    @click="deleteTarget = template"
                  >
                    {{ t('note.templateDelete') }}
                  </button>
                </div>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>

  <ConfirmDialog
    :open="!!deleteTarget"
    :title="t('note.templateDeleteTitle')"
    :message="t('note.templateDeleteConfirm', { name: deleteTarget?.name || '' })"
    :confirm-text="t('note.templateDelete')"
    :cancel-text="t('note.templateCancel')"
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
  width: 760px;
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
    font-family: 'Noto Sans SC';
    font-size: 17px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .panel-hint {
    margin: 6px 0 0;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }

  .close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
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

.toolbar {
  display: flex;
  gap: 8px;
  padding: 12px 24px;
  border-bottom: 1px solid var(--border-color);
}

.primary-btn,
.ghost-btn {
  padding: 7px 14px;
  border-radius: 8px;
  font-family: 'Noto Sans SC';
  font-size: 13px;
  cursor: pointer;
}

.primary-btn {
  border: none;
  background-color: var(--accent);
  color: var(--text-on-accent);

  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

.ghost-btn {
  border: 1px solid var(--border-color);
  background: transparent;
  color: var(--text-secondary);

  &:hover {
    color: var(--text-primary);
    background-color: var(--bg-hover);
  }
}

.form {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 14px;
  padding: 16px 24px;
  border-bottom: 1px solid var(--border-color);
  background-color: var(--bg-soft);

  label {
    display: flex;
    flex-direction: column;
    gap: 5px;

    &.full {
      grid-column: 1 / -1;
    }

    span {
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-muted);
    }

    input,
    textarea {
      padding: 7px 10px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background-color: var(--bg-card);
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-primary);
      outline: none;
      resize: vertical;
    }
  }

  .form-actions {
    grid-column: 1 / -1;
    display: flex;
    justify-content: flex-end;
    gap: 8px;

    .manage-form-btn {
      margin-right: auto;
    }
  }
}

.panel-body {
  flex: 1;
  overflow-y: auto;
  padding: 12px 24px;

  .state {
    padding: 40px 0;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-muted);

    &.error {
      color: var(--danger);
    }
  }
}

.template-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.template-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-card);
  transition: border-color 0.2s;

  &:hover {
    border-color: var(--accent);
  }

  &.dragging {
    border-color: var(--accent);
    box-shadow: inset 0 2px 0 var(--accent);
  }

  .template-head {
    display: flex;
    align-items: flex-start;
    gap: 10px;
  }

  .drag-handle {
    flex-shrink: 0;
    margin-top: 9px;
    color: var(--text-muted);
    cursor: grab;
  }

  .template-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 40px;
    height: 48px;
    border-radius: 10px;
    background-color: var(--accent-soft);
    font-family: 'Noto Sans SC';
    font-size: 18px;
    color: var(--accent);
  }

  .template-title {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .template-name {
    font-family: 'Noto Sans SC';
    font-size: 14px;
    font-weight: 500;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .template-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  .badge {
    padding: 1px 7px;
    border-radius: 6px;
    background-color: var(--bg-hover);
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--text-muted);
  }

  .template-preview {
    margin: 0;
    min-height: 18px;
    font-family: 'Noto Sans SC';
    font-size: 11px;
    line-height: 18px;
    color: var(--text-muted);
    display: -webkit-box;
    -webkit-line-clamp: 1;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .template-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: auto;
  }

  .mini-btn {
    padding: 3px 7px;
    border: 1px solid var(--border-color);
    border-radius: 6px;
    background: transparent;
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover:not(:disabled) {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }

    &.primary {
      border-color: transparent;
      background-color: var(--accent-soft);
      color: var(--accent);
    }

    &.danger {
      color: var(--danger);
    }

    &:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
  }
}

.template-dialog-enter-active,
.template-dialog-leave-active {
  transition: opacity 0.2s ease;
}

.template-dialog-enter-from,
.template-dialog-leave-to {
  opacity: 0;
}
</style>
