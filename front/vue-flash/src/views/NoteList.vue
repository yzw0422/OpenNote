<!-- 笔记列表页面：搜索、分类筛选、分页、置顶、批量操作与新建笔记 -->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { notesApi } from '@/api/notes'
import CategoryManageDialog from '@/components/notes/CategoryManageDialog.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import ToastMessage from '@/components/ToastMessage.vue'
import {
  CATEGORY_ORDER_KEY,
  EXTRA_CATEGORY_KEY,
  collectCategoryKeys,
  loadStringList,
} from '@/utils/noteCategories'
import type { CategoryItem, Note, NoteStatsData } from '@/types'
import iconAdd from '../assets/sessionicon/ic_public_add_filled.svg'
import iconSearch from '../assets/layoutasideicon/ic_public_input_search.svg'
import iconFolder from '../assets/layoutasideicon/ic_public_folder.svg'

const { t } = useI18n()
const router = useRouter()

const PAGE_SIZE = 10
const KNOWN_CATEGORIES = ['work', 'study', 'life', 'project', 'other']

const notes = ref<Note[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(true)
const keyword = ref('')
const activeCategory = ref('')
const searchResults = ref<Note[] | null>(null)
const stats = ref<NoteStatsData | null>(null)

const categoryOrder = ref<string[]>(loadStringList(CATEGORY_ORDER_KEY))
const extraCategories = ref<string[]>(loadStringList(EXTRA_CATEGORY_KEY))

function persistCategories() {
  localStorage.setItem(CATEGORY_ORDER_KEY, JSON.stringify(categoryOrder.value))
  localStorage.setItem(EXTRA_CATEGORY_KEY, JSON.stringify(extraCategories.value))
}

/** 当前鼠标悬停的笔记；用状态控制而不是 CSS :hover，便于点击后立即取消高亮 */
const hoveredId = ref<string | null>(null)
/** 点击进入编辑页的笔记，鼠标不移出时不再显示悬停边框 */
const suppressHoverId = ref<string | null>(null)
const showCategoryManager = ref(false)
const deleteTarget = ref<Note | null>(null)
const deleting = ref(false)

const toast = ref<{ message: string; type: 'success' | 'error' }>({
  message: '',
  type: 'error',
})
let toastTimer: ReturnType<typeof setTimeout> | undefined
let searchTimer: ReturnType<typeof setTimeout> | undefined

/** 关闭页面时清理定时器 */
onUnmounted(() => {
  clearTimeout(toastTimer)
  clearTimeout(searchTimer)
})

function showToast(message: string, type: 'success' | 'error' = 'error') {
  toast.value = { message, type }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = { message: '', type }
  }, 3000)
}

function categoryLabel(category: string) {
  if (!category) return t('note.uncategorized')
  return KNOWN_CATEGORIES.includes(category) ? t(`note.categories.${category}`) : category
}

/** 当前所有分类（预设 + 统计 + 本地新建），按分类管理里的顺序排列 */
const categoryItems = computed<CategoryItem[]>(() => {
  const statCategories = stats.value?.categories ?? []
  const counts = new Map(statCategories.map((item) => [item.category, item.count]))
  const keys = collectCategoryKeys(
    statCategories.map((item) => item.category),
    extraCategories.value,
    categoryOrder.value,
  )
  return keys.map((key) => ({
    key,
    label: categoryLabel(key),
    count: counts.get(key) ?? 0,
  }))
})

/** 分类筛选项：全部分类 + 全部 */
const categories = computed(() => [
  { key: '', label: t('note.all'), count: stats.value?.total ?? total.value },
  ...categoryItems.value,
])

/** 搜索结果按分类在前端过滤，普通列表由后端过滤 */
const displayedNotes = computed(() => {
  if (keyword.value.trim() && searchResults.value) {
    if (!activeCategory.value) return searchResults.value
    return searchResults.value.filter((note) => (note.category ?? '') === activeCategory.value)
  }
  return notes.value
})

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / PAGE_SIZE)))

/** 置顶笔记排在前面，其余保持原顺序 */
function sortPinned(list: Note[]) {
  return [...list].sort((a, b) => Number(b.is_pinned) - Number(a.is_pinned))
}

async function loadStats() {
  try {
    stats.value = await notesApi.stats()
  } catch {
    // 统计失败不影响列表
  }
}

/** 刷新当前视图：搜索态刷新搜索结果，普通态刷新列表 */
async function refreshCurrent() {
  if (keyword.value.trim()) await runSearch()
  else await loadNotes()
}

async function loadNotes() {
  loading.value = true
  try {
    const data = await notesApi.list({
      page: page.value,
      page_size: PAGE_SIZE,
      category: activeCategory.value || undefined,
    })
    notes.value = sortPinned(data.notes ?? [])
    total.value = data.total ?? 0
    const pages = Math.max(1, Math.ceil(total.value / PAGE_SIZE))
    if (page.value > pages) {
      page.value = pages
      await loadNotes()
    }
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.loadFailed'))
  } finally {
    loading.value = false
  }
}

async function runSearch() {
  const q = keyword.value.trim()
  if (!q) {
    searchResults.value = null
    page.value = 1
    await loadNotes()
    return
  }
  loading.value = true
  try {
    searchResults.value = sortPinned(await notesApi.search(q))
  } catch (err) {
    searchResults.value = []
    showToast(err instanceof Error ? err.message : t('note.searchFailed'))
  } finally {
    loading.value = false
  }
}

watch(keyword, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    void runSearch()
  }, 350)
})

watch(activeCategory, () => {
  if (keyword.value.trim()) return
  page.value = 1
  void loadNotes()
})

onMounted(() => {
  void Promise.all([loadNotes(), loadStats()])
})

function changePage(next: number) {
  if (next < 1 || next > totalPages.value) return
  page.value = next
  void loadNotes()
}

/** 笔记摘要：去掉 Markdown 符号并截断 */
function excerpt(content: string) {
  const text = (content || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/[#>*`_\-[\]()]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  return text.length > 120 ? `${text.slice(0, 120)}...` : text
}

function formatDate(value: string | null) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

async function createNote() {
  await router.push({ name: 'note-template-picker' })
}

function openNote(id: string) {
  suppressHoverId.value = id
  hoveredId.value = null
  router.push({ name: 'note', params: { id } })
}

function onNoteEnter(id: string) {
  if (suppressHoverId.value === id) return
  hoveredId.value = id
}

function onNoteLeave(id: string) {
  if (hoveredId.value === id) hoveredId.value = null
  if (suppressHoverId.value === id) suppressHoverId.value = null
}

async function togglePin(note: Note) {
  try {
    const updated = await notesApi.togglePin(note.id)
    if (updated) {
      const target = notes.value.find((item) => item.id === note.id)
      if (target) target.is_pinned = updated.is_pinned
      const searched = searchResults.value?.find((item) => item.id === note.id)
      if (searched) searched.is_pinned = updated.is_pinned
      notes.value = sortPinned(notes.value)
      if (searchResults.value) searchResults.value = sortPinned(searchResults.value)
    } else {
      await loadNotes()
    }
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.pinFailed'))
  }
}

async function confirmDelete() {
  const target = deleteTarget.value
  if (!target || deleting.value) return
  deleting.value = true
  try {
    await notesApi.remove(target.id)
    deleteTarget.value = null
    showToast(t('note.deleteSuccess'), 'success')
    await Promise.all([refreshCurrent(), loadStats()])
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.deleteFailed'))
  } finally {
    deleting.value = false
  }
}

function createCategory(category: string) {
  if (extraCategories.value.includes(category)) return
  extraCategories.value = [...extraCategories.value, category]
  persistCategories()
  showToast(t('note.categoryCreated'), 'success')
}

function reorderCategories(keys: string[]) {
  categoryOrder.value = keys
  persistCategories()
}

async function deleteCategory(category: string) {
  try {
    await notesApi.deleteCategory(category)
    extraCategories.value = extraCategories.value.filter((item) => item !== category)
    persistCategories()
    showToast(t('note.categoryDeleted'), 'success')
    if (activeCategory.value === category) activeCategory.value = ''
    await Promise.all([refreshCurrent(), loadStats()])
  } catch (err) {
    showToast(err instanceof Error ? err.message : t('note.categoryDeleteFailed'))
  }
}
</script>

<template>
  <div class="notes">
    <div class="notes-head">
      <h1>{{ t('note.title') }}</h1>
      <button type="button" class="new-note" @click="createNote">
        <img :src="iconAdd" alt="" />
        {{ t('note.newNote') }}
      </button>
    </div>

    <div class="toolbar">
      <div class="search">
        <img class="search-icon" :src="iconSearch" alt="" />
        <input v-model="keyword" type="text" :placeholder="t('note.searchPlaceholder')" />
      </div>
      <button type="button" class="manage-btn" @click="showCategoryManager = true">
        <img :src="iconFolder" alt="" />
        {{ t('note.manageCategory') }}
      </button>
    </div>

    <div class="cats">
      <button
        v-for="cat in categories"
        :key="cat.key || '__all__'"
        type="button"
        class="cat"
        :class="{ active: activeCategory === cat.key }"
        @click="activeCategory = cat.key"
      >
        {{ cat.label }}
        <span class="cat-count">{{ cat.count }}</span>
      </button>
    </div>

    <div v-if="loading" class="note-list">
      <div v-for="i in 3" :key="i" class="note-skeleton"></div>
    </div>

    <div v-else-if="displayedNotes.length" class="note-list">
      <div
        v-for="note in displayedNotes"
        :key="note.id"
        class="note-item"
        :class="{ hovered: hoveredId === note.id }"
        @mouseenter="onNoteEnter(note.id)"
        @mouseleave="onNoteLeave(note.id)"
      >
        <div class="note-body" @click="openNote(note.id)">
          <div class="note-top">
            <h3 class="note-title">
              <span v-if="note.is_pinned" class="pin-mark" :title="t('note.pinned')">★</span>
              {{ note.title || t('note.untitled') }}
            </h3>
            <span class="note-date">{{ formatDate(note.updated_at) }}</span>
          </div>
          <p class="note-excerpt">{{ excerpt(note.content) || t('note.noContent') }}</p>
          <div class="note-meta">
            <span v-for="tag in note.tags ?? []" :key="tag" class="tag">{{ tag }}</span>
            <span class="note-cat">
              <img :src="iconFolder" alt="" />
              {{ categoryLabel(note.category ?? '') }}
            </span>
          </div>
        </div>
        <div class="note-actions" @click.stop>
          <button
            type="button"
            class="icon-btn"
            :class="{ active: note.is_pinned }"
            :title="note.is_pinned ? t('note.unpin') : t('note.pin')"
            @click="togglePin(note)"
          >
            <svg
              width="15"
              height="15"
              viewBox="0 0 24 24"
              :fill="note.is_pinned ? 'currentColor' : 'none'"
              aria-hidden="true"
            >
              <path
                d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"
                stroke="currentColor"
                stroke-width="1.6"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
          <button
            type="button"
            class="icon-btn danger"
            :title="t('note.delete')"
            @click="deleteTarget = note"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m2 0v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6m3 4v6m4-6v6"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
        </div>
      </div>
    </div>

    <div v-else class="empty">
      <p>{{ keyword ? t('note.empty') : t('note.emptyAll') }}</p>
      <button v-if="!keyword" type="button" class="new-note" @click="createNote">
        {{ t('note.newNote') }}
      </button>
    </div>

    <div v-if="!keyword.trim() && totalPages > 1" class="pager">
      <button type="button" :disabled="page <= 1" @click="changePage(page - 1)">
        {{ t('note.prevPage') }}
      </button>
      <span>{{ page }} / {{ totalPages }}</span>
      <button type="button" :disabled="page >= totalPages" @click="changePage(page + 1)">
        {{ t('note.nextPage') }}
      </button>
    </div>

    <CategoryManageDialog
      v-model:open="showCategoryManager"
      :categories="categoryItems"
      @create="createCategory"
      @reorder="reorderCategories"
      @delete="deleteCategory"
    />

    <ConfirmDialog
      :open="!!deleteTarget"
      :title="t('note.deleteTitle')"
      :message="t('note.deleteConfirm')"
      :confirm-text="t('note.delete')"
      :cancel-text="t('note.cancel')"
      danger
      @update:open="deleteTarget = null"
      @confirm="confirmDelete"
    />

    <ToastMessage :message="toast.message" :type="toast.type" />
  </div>
</template>

<style scoped lang="scss">
.notes {
  width: 890px;
  box-sizing: border-box;
  margin-left: 280px;
  margin-top: 32px;

  .notes-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;

    h1 {
      font-family: Noto Serif SC;
      font-size: 24px;
      font-weight: 500;
      color: var(--text-primary);
      margin: 0;
    }
  }

  .new-note,
  .manage-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    border: none;
    border-radius: 10px;
    padding: 9px 16px;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    cursor: pointer;
    transition: background-color 0.2s;

    img {
      width: 16px;
      height: 16px;
    }
  }

  .new-note {
    background-color: var(--accent);
    color: var(--text-on-accent);

    img {
      filter: brightness(0) invert(1);
    }

    &:hover {
      background-color: var(--accent-strong);
    }
  }
  .toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 20px;
  }

  .search {
    display: flex;
    align-items: center;
    gap: 10px;
    flex: 1;
    padding: 11px 16px;
    border: 1px solid var(--border-color);
    border-radius: 10px;
    background-color: var(--bg-card);

    .search-icon {
      width: 16px;
      height: 16px;
      opacity: 0.6;
    }

    input {
      flex: 1;
      border: none;
      outline: none;
      background: transparent;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      color: var(--text-primary);

      &::placeholder {
        color: var(--text-muted);
      }
    }
  }

  .manage-btn {
    border: 1px solid var(--border-color);
    background-color: transparent;
    color: var(--text-secondary);

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }

  .cats {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;

    .cat {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 7px 14px;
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
        color: var(--accent);
        background-color: var(--accent-soft);
      }
    }

    .cat-count {
      font-size: 11px;
      color: var(--text-muted);
    }
  }

  .note-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-top: 20px;
  }

  .note-skeleton {
    height: 96px;
    border-radius: 12px;
    background-color: var(--bg-hover);
    animation: note-pulse 1.4s ease-in-out infinite;
  }

  .note-item {
    display: flex;
    gap: 12px;
    padding: 20px 22px;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    background-color: var(--bg-card);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.02);
    transition:
      background-color 0.2s,
      border-color 0.2s;

    &.hovered {
      border-color: var(--accent);
    }

    .note-body {
      flex: 1;
      min-width: 0;
      cursor: pointer;
    }

    .note-top {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
    }

    .note-title {
      margin: 0;
      font-family: 'Noto Sans SC';
      font-size: 16px;
      font-weight: 600;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .pin-mark {
      color: var(--accent);
      margin-right: 4px;
    }

    .note-date {
      flex-shrink: 0;
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-muted);
    }

    .note-excerpt {
      margin: 8px 0 12px;
      font-family: 'Noto Sans SC';
      font-size: 13px;
      line-height: 22px;
      color: var(--text-secondary);
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }

    .note-meta {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }

    .tag {
      padding: 3px 10px;
      border-radius: 6px;
      background-color: var(--accent-soft);
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--accent);
    }

    .note-cat {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-muted);

      img {
        width: 13px;
        height: 13px;
        opacity: 0.7;
      }
    }

    .note-actions {
      display: flex;
      align-items: flex-start;
      gap: 4px;

      .icon-btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 28px;
        height: 28px;
        border: none;
        border-radius: 6px;
        background: transparent;
        color: var(--text-muted);
        cursor: pointer;

        &.active {
          color: var(--accent);
        }

        &:hover {
          color: var(--accent);
          background-color: var(--bg-hover-strong);
        }

        &.danger:hover {
          color: var(--danger);
        }
      }
    }
  }

  .empty {
    padding: 64px 0;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-muted);

    p {
      margin: 0 0 16px;
    }
  }

  .pager {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 12px;
    margin-top: 20px;

    button {
      padding: 6px 14px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background-color: transparent;
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-secondary);
      cursor: pointer;

      &:hover:not(:disabled) {
        color: var(--text-primary);
        background-color: var(--bg-hover);
      }

      &:disabled {
        opacity: 0.45;
        cursor: not-allowed;
      }
    }

    span {
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-muted);
    }
  }
}

@keyframes note-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}
</style>
