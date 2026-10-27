<!-- 笔记编辑页：标题/分类/标签、Markdown 编辑、保存、导出与 AI 辅助 -->
<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { notesApi } from '@/api/notes'
import { noteTemplatesApi } from '@/api/noteTemplates'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import NoteTemplates from '@/components/notes/NoteTemplates.vue'
import ToastMessage from '@/components/ToastMessage.vue'
import {
  CATEGORY_ORDER_KEY,
  EXTRA_CATEGORY_KEY,
  KNOWN_CATEGORIES,
  collectCategoryKeys,
  loadStringList,
} from '@/utils/noteCategories'
import type { Note, RelatedNote } from '@/types'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()

const AUTO_SAVE_DELAY = 1500

const note = ref<Note | null>(null)
const isNew = ref(false)
const title = ref('')
const content = ref('')
const category = ref('')
const tagsInput = ref('')
const loading = ref(true)
const saving = ref(false)
const saveState = ref<'idle' | 'saving' | 'saved' | 'error'>('idle')
const preview = ref(false)
const deleteOpen = ref(false)
const showSaveTemplate = ref(false)
const activePanel = ref<'outline' | 'related' | null>(null)
const contentRef = ref<HTMLTextAreaElement | null>(null)
const related = ref<RelatedNote[]>([])
const relatedLoading = ref(false)
/** 当前已有分类：预设 + 统计接口中的自定义分类 + 本地新建分类 */
const availableCategories = ref<{ key: string; label: string }[]>([])
const toast = ref<{ message: string; type: 'success' | 'error' }>({
  message: '',
  type: 'error',
})

let originalSnapshot = ''
let autoSaveTimer: ReturnType<typeof setTimeout> | undefined
let toastTimer: ReturnType<typeof setTimeout> | undefined
/** 新建保存后替换路由时跳过一次重复加载 */
let skipReloadId: string | null = null

/** 标签输入按中英文逗号拆分并去重 */
const tags = computed(() => {
  const parts = tagsInput.value.split(/[,，]/).map((item) => item.trim())
  return [...new Set(parts.filter(Boolean))]
})

function snapshot() {
  return JSON.stringify({
    title: title.value,
    content: content.value,
    category: category.value,
    tags: tags.value,
  })
}

const dirty = computed(() => {
  if (isNew.value) {
    return (
      title.value.trim() !== '' ||
      content.value.trim() !== '' ||
      category.value !== '' ||
      tags.value.length > 0
    )
  }
  return !!note.value && snapshot() !== originalSnapshot
})

const wordCount = computed(() => content.value.replace(/\s/g, '').length)

/** Markdown 标题大纲，offset 用于点击后定位到编辑区 */
const headings = computed(() => {
  const result: { level: number; text: string; offset: number }[] = []
  let offset = 0
  content.value.split('\n').forEach((line) => {
    const match = line.match(/^(#{1,6})\s+(.+)/)
    if (match) {
      const level = match[1]?.length ?? 0
      const text = match[2]?.trim()
      if (level && text) result.push({ level, text, offset })
    }
    offset += line.length + 1
  })
  return result
})

function showToast(message: string, type: 'success' | 'error' = 'error') {
  toast.value = { message, type }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = { message: '', type }
  }, 3000)
}

function categoryLabel(value: string) {
  if (!value) return t('note.uncategorized')
  return KNOWN_CATEGORIES.includes(value) ? t(`note.categories.${value}`) : value
}

function loadExtraCategories(): string[] {
  return loadStringList(EXTRA_CATEGORY_KEY)
}

async function loadCategories() {
  let statKeys: string[] = []
  try {
    const stats = await notesApi.stats()
    statKeys = stats.categories.map((item) => item.category).filter(Boolean)
  } catch {
    // 统计接口失败时仍展示预设和本地分类
  }
  const keys = collectCategoryKeys(
    statKeys,
    loadExtraCategories(),
    loadStringList(CATEGORY_ORDER_KEY),
  )
  availableCategories.value = keys.map((key) => ({ key, label: categoryLabel(key) }))
}

async function loadNote() {
  const id = String(route.params.id ?? '')
  if (!id) return
  if (id === 'new') {
    isNew.value = true
    note.value = null
    title.value = ''
    content.value = ''
    category.value = ''
    tagsInput.value = ''
    related.value = []
    loading.value = true
    const templateId = String(route.query.template ?? '')
    if (templateId) {
      try {
        const templates = await noteTemplatesApi.list()
        const template = templates.find((item) => item.id === templateId)
        if (template) {
          title.value = template.title
          content.value = template.content
          category.value = template.category
          tagsInput.value = (template.tags ?? []).join(', ')
        }
      } catch {
        showToast(t('note.templateLoadFailed'))
      }
    }
    originalSnapshot = snapshot()
    saveState.value = 'idle'
    loading.value = false
    return
  }
  isNew.value = false
  loading.value = true
  try {
    const data = await notesApi.get(id)
    if (!data) {
      showToast(t('note.notFound'))
      await router.replace({ name: 'notes' })
      return
    }
    note.value = data
    title.value = data.title
    content.value = data.content
    category.value = data.category ?? ''
    tagsInput.value = (data.tags ?? []).join(', ')
    originalSnapshot = snapshot()
    saveState.value = 'idle'
    void loadRelated()
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.loadFailed'))
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadNote()
  void loadCategories()
  window.addEventListener('beforeunload', onBeforeUnload)
  window.addEventListener('keydown', onKeydown)
})

watch(
  () => route.params.id,
  (id, oldId) => {
    if (!id || id === oldId) return
    if (skipReloadId && id === skipReloadId) {
      skipReloadId = null
      return
    }
    clearTimeout(autoSaveTimer)
    note.value = null
    related.value = []
    originalSnapshot = ''
    loading.value = true
    void loadNote()
  },
)

onUnmounted(() => {
  clearTimeout(autoSaveTimer)
  clearTimeout(toastTimer)
  window.removeEventListener('beforeunload', onBeforeUnload)
  window.removeEventListener('keydown', onKeydown)
})

function onKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    void save(false)
  }
}

function onBeforeUnload(event: BeforeUnloadEvent) {
  if (!dirty.value) return
  event.preventDefault()
  event.returnValue = ''
}

onBeforeRouteLeave(() => {
  if (!dirty.value) return true
  return window.confirm(t('note.unsavedConfirm'))
})

watch([title, content, category, tagsInput], () => {
  if (loading.value || isNew.value || !note.value) return
  clearTimeout(autoSaveTimer)
  if (!dirty.value) return
  autoSaveTimer = setTimeout(() => {
    void save(true)
  }, AUTO_SAVE_DELAY)
})

async function save(silent = false) {
  if (saving.value) return
  if (!isNew.value && !note.value) return
  clearTimeout(autoSaveTimer)
  saving.value = true
  saveState.value = 'saving'
  const payload = {
    title: title.value.trim() || t('note.untitled'),
    content: content.value,
    category: category.value,
    tags: tags.value,
  }
  try {
    if (isNew.value) {
      const created = await notesApi.create(payload)
      if (!created?.id) {
        saveState.value = 'error'
        showToast(t('note.createFailed'))
        return
      }
      note.value = created
      isNew.value = false
      title.value = created.title
      originalSnapshot = snapshot()
      saveState.value = 'saved'
      showToast(t('note.saveSuccess'), 'success')
      skipReloadId = created.id
      await router.replace({ name: 'note', params: { id: created.id } })
      void loadRelated()
      return
    }

    const updated = await notesApi.update(note.value!.id, payload)
    if (!updated) {
      saveState.value = 'error'
      showToast(t('note.notFound'))
      return
    }
    note.value = updated
    if (!title.value.trim()) title.value = updated.title
    originalSnapshot = snapshot()
    saveState.value = 'saved'
    if (!silent) showToast(t('note.saveSuccess'), 'success')
  } catch (err) {
    saveState.value = 'error'
    showToast(err instanceof Error ? err.message : t('note.saveFailed'))
  } finally {
    saving.value = false
  }
}

async function confirmDelete() {
  if (!note.value) return
  try {
    await notesApi.remove(note.value.id)
    originalSnapshot = snapshot()
    showToast(t('note.deleteSuccess'), 'success')
    await router.replace({ name: 'notes' })
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.deleteFailed'))
  }
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

async function downloadMarkdown() {
  if (!note.value) return
  try {
    const blob = await notesApi.download(note.value.id)
    saveBlob(blob, `${title.value || note.value.id}.md`)
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.downloadFailed'))
  }
}

async function autocomplete() {
  if (!content.value.trim()) {
    showToast(t('note.emptyContent'))
    return
  }
  try {
    const data = await notesApi.autocomplete(content.value.slice(-1000))
    if (!data.completion) {
      showToast(t('note.noCompletion'))
      return
    }
    content.value = `${content.value.trimEnd()}\n${data.completion}`
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.autocompleteFailed'))
  }
}

async function loadRelated() {
  if (!note.value) return
  relatedLoading.value = true
  try {
    related.value = await notesApi.related(note.value.id)
  } catch {
    related.value = []
  } finally {
    relatedLoading.value = false
  }
}

function openRelated(item: RelatedNote) {
  if (item.source === 'note') {
    void router.push({ name: 'note', params: { id: item.id } })
  }
}

function togglePanel(panel: 'outline' | 'related') {
  activePanel.value = activePanel.value === panel ? null : panel
}

/** 点击大纲跳到对应位置，并切回编辑模式 */
async function jumpToHeading(offset: number) {
  preview.value = false
  await nextTick()
  const textarea = contentRef.value
  if (!textarea) return
  textarea.focus()
  textarea.setSelectionRange(offset, offset)
  const lineHeight = 24
  const line = content.value.slice(0, offset).split('\n').length
  textarea.scrollTop = Math.max(0, (line - 3) * lineHeight)
}

function goBack() {
  router.push({ name: 'notes' })
}
</script>

<template>
  <div class="editor">
    <div v-if="loading" class="state">{{ t('note.loading') }}</div>
    <div v-else-if="!note && !isNew" class="state">{{ t('note.notFound') }}</div>
    <template v-else>
      <header class="editor-head">
        <button type="button" class="back-btn" :aria-label="t('note.back')" @click="goBack">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M19 12H5M12 19l-7-7 7-7"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
        <div class="head-actions">
          <span class="save-state" :class="saveState">
            {{
              saving
                ? t('note.saving')
                : isNew
                  ? dirty
                    ? t('note.unsaved')
                    : t('note.notCreated')
                  : dirty
                    ? t('note.unsaved')
                    : t('note.saved')
            }}
          </span>
          <button
            type="button"
            class="head-icon-btn"
            :class="{ active: activePanel === 'outline' }"
            :title="t('note.outline')"
            :aria-label="t('note.outline')"
            @click="togglePanel('outline')"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
              />
            </svg>
          </button>
          <button
            type="button"
            class="head-icon-btn"
            :title="t('note.templateSaveCurrent')"
            :aria-label="t('note.templateSaveCurrent')"
            @click="showSaveTemplate = true"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Zm0 0v5h5M12 12v6m-3-3h6"
                stroke="currentColor"
                stroke-width="1.7"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button
            v-if="!isNew"
            type="button"
            class="head-icon-btn"
            :class="{ active: activePanel === 'related' }"
            :title="t('note.related')"
            :aria-label="t('note.related')"
            @click="togglePanel('related')"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M10 13a5 5 0 0 0 7.54.54l2-2a5 5 0 0 0-7.07-7.07l-1.14 1.14M14 11a5 5 0 0 0-7.54-.54l-2 2a5 5 0 0 0 7.07 7.07l1.14-1.14"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button
            v-if="!isNew"
            type="button"
            class="head-icon-btn"
            :title="t('note.download')"
            :aria-label="t('note.download')"
            @click="downloadMarkdown"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M12 3v12m0 0 4-4m-4 4-4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button
            v-if="!isNew"
            type="button"
            class="head-icon-btn danger"
            :title="t('note.delete')"
            :aria-label="t('note.delete')"
            @click="deleteOpen = true"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m2 0v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6m3 4v6m4-6v6"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button type="button" class="action-btn primary" :disabled="saving" @click="save(false)">
            {{ t('note.save') }}
          </button>
        </div>
      </header>

      <div class="editor-body">
        <div class="editor-main">
          <input v-model="title" class="title-input" :placeholder="t('note.titlePlaceholder')" />

      <div class="category-row">
        <div class="category-pills">
          <button
            v-for="item in availableCategories"
            :key="item.key"
            type="button"
            class="category-pill"
            :class="{ active: category === item.key }"
            @click="category = item.key"
          >
            {{ item.label }}
          </button>
        </div>
      </div>

      <div class="meta-row">
        <label class="field tags-field">
          <span>{{ t('note.tags') }}</span>
          <input v-model="tagsInput" :placeholder="t('note.tagsPlaceholder')" />
        </label>
        <div class="tag-preview">
          <span v-for="tag in tags" :key="tag" class="tag">{{ tag }}</span>
        </div>
      </div>

      <div class="toolbar">
        <button type="button" class="tool-btn" :class="{ active: !preview }" @click="preview = false">
          {{ t('note.editMode') }}
        </button>
        <button type="button" class="tool-btn" :class="{ active: preview }" @click="preview = true">
          {{ t('note.preview') }}
        </button>
        <span class="divider"></span>
        <button type="button" class="tool-btn" @click="autocomplete">{{ t('note.autocomplete') }}</button>
        <span class="divider"></span>
        <span class="word-count">{{ t('note.wordCount', { n: wordCount }) }}</span>
      </div>

          <textarea
            v-if="!preview"
            ref="contentRef"
            v-model="content"
            class="content-input"
            :placeholder="t('note.contentPlaceholder')"
          ></textarea>
          <pre v-else class="content-preview">{{ content || t('note.noContent') }}</pre>
        </div>

        <aside v-if="activePanel" class="side-panel">
          <header class="side-head">
            <h2>{{ activePanel === 'outline' ? t('note.outline') : t('note.related') }}</h2>
            <button type="button" class="side-close" :aria-label="t('knowledge.close')" @click="activePanel = null">
              ×
            </button>
          </header>

          <div v-if="activePanel === 'outline'" class="outline-panel">
            <p v-if="!headings.length" class="side-empty">{{ t('note.outlineEmpty') }}</p>
            <template v-else>
              <button
                v-for="heading in headings"
                :key="`${heading.offset}-${heading.text}`"
                type="button"
                class="outline-item"
                :style="{ paddingLeft: `${(heading.level - 1) * 14 + 10}px` }"
                @click="jumpToHeading(heading.offset)"
              >
                {{ heading.text }}
              </button>
            </template>
          </div>

          <div v-else class="related-panel">
            <div v-if="relatedLoading" class="side-empty">{{ t('note.loading') }}</div>
            <div v-else-if="!related.length" class="side-empty">{{ t('note.relatedEmpty') }}</div>
            <ul v-else class="related-list">
              <li
                v-for="item in related"
                :key="`${item.source}-${item.id}`"
                class="related-item"
                :class="{ clickable: item.source === 'note' }"
                @click="openRelated(item)"
              >
                <div class="related-head">
                  <span class="related-title">{{ item.title }}</span>
                  <span class="related-score">{{ (item.similarity * 100).toFixed(0) }}%</span>
                </div>
                <span class="related-source">
                  {{ item.source === 'note' ? t('note.sourceNote') : t('note.sourceKnowledge') }}
                </span>
                <p class="related-preview">{{ item.content_preview }}</p>
              </li>
            </ul>
          </div>
        </aside>
      </div>

      <ConfirmDialog
        :open="deleteOpen"
        :title="t('note.deleteTitle')"
        :message="t('note.deleteConfirm')"
        :confirm-text="t('note.delete')"
        :cancel-text="t('note.cancel')"
        danger
        @update:open="deleteOpen = false"
        @confirm="confirmDelete"
      />

      <NoteTemplates
        v-model:open="showSaveTemplate"
        :note-title="title"
        :note-content="content"
        :note-category="category"
        :note-tags="tags"
        save-current
        close-on-save
        @notify="showToast"
      />

      <ToastMessage :message="toast.message" :type="toast.type" />
    </template>
  </div>
</template>

<style scoped lang="scss">
.editor {
  width: auto;
  max-width: none;
  box-sizing: border-box;
  margin-left: 50px;
  margin-right: 0;
  margin-top: 32px;
  padding-bottom: 48px;

  .state {
    padding: 80px 0;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-muted);
  }
}

.editor-body {
  display: flex;
  align-items: flex-start;
  justify-content: flex-start;
  gap: 20px;
}

.editor-main {
  flex: 1;
  min-width: 0;
  text-align: left;
}

.side-panel {
  position: sticky;
  top: 20px;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  width: 300px;
  height: calc(100vh - 40px);
  margin-top: 20px;
  margin-right: 20px;
  padding: 14px;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: #ffffff;
  overflow: hidden;

  .side-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;

    h2 {
      margin: 0;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      font-weight: 500;
      color: var(--text-primary);
    }
  }

  .side-close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border: none;
    border-radius: 6px;
    background: transparent;
    font-size: 22px;
    line-height: 1;
    color: var(--text-muted);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }

  .side-empty {
    margin: 0;
    padding: 20px 8px;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }

  .outline-panel {
    display: flex;
    flex-direction: column;
    flex: 1;
    gap: 2px;
    overflow-y: auto;
  }

  .outline-item {
    padding: 6px 10px;
    border: none;
    border-radius: 6px;
    background: transparent;
    text-align: left;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }

  .related-panel {
    flex: 1;
    overflow-y: auto;
  }

  .related-list {
    gap: 8px;
  }

  .related-item {
    padding: 10px 12px;
  }
}

.editor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-right: 50px;

  .back-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    margin-left: -20px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    transition:
      color 0.2s,
      background-color 0.2s;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }

  .head-actions {
    display: flex;
    align-items: center;
    flex-shrink: 0;
    gap: 8px;
    margin-left: auto;
  }

  .save-state {
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);

    &.saving {
      color: var(--accent);
    }

    &.error {
      color: var(--danger);
    }
  }

  .head-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    border: 1px solid transparent;
    border-radius: 8px;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    transition:
      color 0.2s,
      background-color 0.2s,
      border-color 0.2s;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }

    &.active {
      border-color: var(--accent);
      color: var(--accent);
      background-color: var(--accent-soft);
    }

    &.danger {
      color: var(--danger);

      &:hover {
        color: var(--danger);
        background-color: var(--bg-hover);
      }
    }
  }

  .action-btn {
    padding: 7px 14px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: transparent;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }

    &.primary {
      border-color: var(--accent);
      background-color: var(--accent);
      color: var(--text-on-accent);
    }

    &.danger {
      color: var(--danger);
    }
  }
}

.title-input {
  width: 100%;
  margin-top: 18px;
  padding: 8px 0;
  border: none;
  border-bottom: 1px solid var(--border-color);
  background: transparent;
  font-family: 'Noto Serif SC';
  font-size: 24px;
  font-weight: 500;
  color: var(--text-primary);
  text-align: left;
  outline: none;

  &::placeholder {
    color: var(--text-muted);
  }
}

.category-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-top: 16px;

  .category-pills {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-start;
    gap: 8px;
  }

  .category-pill {
    padding: 6px 14px;
    border: none;
    border-radius: 8px;
    background-color: var(--bg-soft);
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-secondary);
    cursor: pointer;
    transition:
      color 0.2s,
      background-color 0.2s;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }

    &.active {
      background-color: var(--accent);
      color: var(--text-on-accent);
    }
  }
}

.meta-row {
  display: flex;
  align-items: flex-end;
  justify-content: flex-start;
  gap: 16px;
  margin-top: 16px;

  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;

    span {
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-muted);
    }

    input {
      width: 150px;
      padding: 7px 10px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background: transparent;
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-primary);
      outline: none;
    }
  }

  .tags-field input {
    width: 260px;
  }

  .tag-preview {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding-bottom: 4px;

    .tag {
      padding: 2px 8px;
      border-radius: 999px;
      background-color: var(--bg-hover);
      font-family: 'Noto Sans SC';
      font-size: 11px;
      color: var(--text-secondary);
    }
  }
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-start;
  gap: 6px;
  margin-top: 16px;
  padding: 8px 10px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: var(--bg-soft);

  .tool-btn {
    padding: 5px 10px;
    border: 1px solid transparent;
    border-radius: 6px;
    background: transparent;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover:not(:disabled) {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }

    &.active {
      border-color: var(--border-color);
      background-color: var(--bg-card);
      color: var(--text-primary);
    }

    &.danger {
      color: var(--danger);
    }

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
  }

  .divider {
    width: 1px;
    height: 16px;
    background-color: var(--border-color);
    margin: 0 4px;
  }

  .word-count {
    margin-left: auto;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }
}

.content-input,
.content-preview {
  width: 100%;
  min-height: 420px;
  box-sizing: border-box;
  margin-top: 16px;
  padding: 20px;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-card);
  font-family: 'Noto Sans SC';
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-primary);
}

.content-input {
  resize: vertical;
  outline: none;

  &:focus {
    border-color: var(--accent);
  }

  &::placeholder {
    color: var(--text-muted);
  }
}

.content-preview {
  margin: 16px 0 0;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-y: auto;
}

.related-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.related-item {
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: var(--bg-card);

  &.clickable {
    cursor: pointer;

    &:hover {
      background-color: var(--bg-hover);
    }
  }

  .related-head {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .related-title {
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-primary);
  }

  .related-source {
    padding: 1px 7px;
    border-radius: 999px;
    background-color: var(--bg-hover);
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--text-muted);
  }

  .related-score {
    margin-left: auto;
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--accent);
  }

  .related-preview {
    margin: 6px 0 0;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    line-height: 18px;
    color: var(--text-secondary);
  }
}
</style>
