<!-- 知识库管理页面：文档上传、列表、详情与删除 -->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { knowledgeApi } from '@/api/knowledge'
import { useGraphEvents } from '@/composables/useGraphEvents'
import { uploadKnowledgeFiles } from '@/utils/knowledgeUpload'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import KnowledgeDetailDrawer from '@/components/KnowledgeDetailDrawer.vue'
import KnowledgeMd5Dialog from '@/components/KnowledgeMd5Dialog.vue'
import ToastMessage from '@/components/ToastMessage.vue'
import type { KnowledgeDocument, KnowledgeSSEMessage } from '@/types'
import type { GraphSSEEvent } from '@/types/graph'

const { t } = useI18n()

/** 允许上传的文件后缀（与后端 document.yaml 保持一致） */
const ACCEPT = '.pdf,.txt,.md,.docx,.pptx'
/** 单文件大小上限，与后端 MAX_FILE_SIZE 一致 */
const MAX_FILE_SIZE = 20 * 1024 * 1024
/** 单批次总大小上限，与后端 MAX_FOLDER_SIZE 一致 */
const MAX_FOLDER_SIZE = 200 * 1024 * 1024
/** 文档列表每页条数 */
const PAGE_SIZE = 8

/** 上传项状态 */
type UploadStatus = 'pending' | 'uploading' | 'success' | 'fail'

/** 上传中的文件项 */
interface UploadItem {
  key: string
  file: File
  progress: number
  status: UploadStatus
  error: string
}

const docs = ref<KnowledgeDocument[]>([])
const loading = ref(true)
const fileInput = ref<HTMLInputElement | null>(null)
const dragging = ref(false)

const uploadFiles = ref<UploadItem[]>([])
const showClean = ref(false)
const showMd5 = ref(false)
const deleteTarget = ref<KnowledgeDocument | null>(null)
const detailFilename = ref<string | null>(null)
/** 文档搜索关键词 */
const search = ref('')
/** 当前页码（从 1 开始） */
const page = ref(1)
/** 顶部轻提示 */
const toast = ref<{ message: string; type: 'success' | 'error' }>({ message: '', type: 'error' })
let toastTimer: ReturnType<typeof setTimeout> | undefined
let docRefreshTimer: ReturnType<typeof setTimeout> | undefined
let docsRequestSeq = 0

let uploadController: AbortController | null = null
const uploadFinished = ref(false)

const count = computed(() => docs.value.length)
/** 是否有排队中或上传中的文件，用于显示“取消上传” */
const hasActiveUpload = computed(() =>
  uploadFiles.value.some((u) => u.status === 'pending' || u.status === 'uploading'),
)
/** 失败文件数量，用于显示“重试失败文件” */
const failedCount = computed(() => uploadFiles.value.filter((u) => u.status === 'fail').length)
/** 已结束处理（成功或失败）的文件数量 */
const processedCount = computed(
  () => uploadFiles.value.filter((u) => u.status === 'success' || u.status === 'fail').length,
)
/** 批次总进度：完成后固定显示 100% */
const uploadOverallProgress = computed(() => {
  if (!uploadFiles.value.length) return 0
  if (uploadFinished.value) return 100
  const total = uploadFiles.value.reduce(
    (sum, item) => sum + (item.status === 'success' ? 100 : item.progress),
    0,
  )
  return Math.min(99, Math.round(total / uploadFiles.value.length))
})
/** 批次状态摘要 */
const uploadSummary = computed(() => {
  if (uploadFinished.value) {
    return failedCount.value
      ? t('knowledge.uploadFinishedFailed', { n: failedCount.value })
      : t('knowledge.uploadSuccess')
  }
  return t('knowledge.uploadProcessed', {
    done: processedCount.value,
    total: uploadFiles.value.length,
  })
})
/** 按文件名筛选后的文档 */
const filteredDocs = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  if (!keyword) return docs.value
  return docs.value.filter((doc) => doc.filename.toLowerCase().includes(keyword))
})
/** 总页数，至少为 1 */
const pageCount = computed(() => Math.max(1, Math.ceil(filteredDocs.value.length / PAGE_SIZE)))
/** 当前页的文档 */
const pagedDocs = computed(() =>
  filteredDocs.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE),
)

watch(search, () => {
  page.value = 1
})
watch(pageCount, (value) => {
  if (page.value > value) page.value = value
})

/** 显示一条自动消失的轻提示 */
function showToast(message: string, type: 'success' | 'error' = 'error') {
  toast.value = { message, type }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = { message: '', type }
  }, 3000)
}

onUnmounted(() => {
  clearTimeout(toastTimer)
  clearTimeout(docRefreshTimer)
  document.removeEventListener('visibilitychange', refreshWhenPageActive)
  window.removeEventListener('focus', refreshWhenPageActive)
})

function isDocumentProcessing(doc: KnowledgeDocument) {
  // 分片已经可读时立即视为完成，避免短暂的任务状态延迟覆盖真实结果。
  if (doc.chunk_count > 0) return false
  return doc.status === 'pending' || doc.status === 'processing'
}

/** 仅为仍在后台解析的文档安排刷新；无处理中任务时彻底停止轮询。 */
function scheduleDocumentRefresh(delay = 2000, force = false) {
  clearTimeout(docRefreshTimer)
  docRefreshTimer = undefined
  if (!force && !docs.value.some(isDocumentProcessing)) return
  docRefreshTimer = setTimeout(() => {
    docRefreshTimer = undefined
    void loadDocs(true)
  }, delay)
}

function onGraphEvent(event: GraphSSEEvent) {
  if (event.source_type !== 'doc') return
  // 图谱事件先于任务最终状态落库时，短暂延迟可避免读到旧状态。
  scheduleDocumentRefresh(500, true)
}

useGraphEvents(onGraphEvent)

function refreshWhenPageActive() {
  if (document.visibilityState === 'visible') void loadDocs(true)
}

/** 拉取知识库文档列表 */
async function loadDocs(silent = false) {
  const requestSeq = ++docsRequestSeq
  if (!silent) loading.value = true
  try {
    const data = await knowledgeApi.list()
    if (requestSeq !== docsRequestSeq) return
    docs.value = data.documents
    if (!silent) page.value = 1
    scheduleDocumentRefresh()
  } catch {
    if (requestSeq !== docsRequestSeq) return
    if (!silent) showToast(t('knowledge.loadFailed'))
    scheduleDocumentRefresh(3000)
  } finally {
    if (!silent && requestSeq === docsRequestSeq) loading.value = false
  }
}

onMounted(loadDocs)
onMounted(() => {
  document.addEventListener('visibilitychange', refreshWhenPageActive)
  window.addEventListener('focus', refreshWhenPageActive)
})

/** 上传完成后短暂重试列表：兼容 Neo4j 写入与图谱注册的短暂可见性延迟。 */
async function refreshDocsAfterUpload() {
  const expectedNames = new Set(
    uploadFiles.value.filter((item) => item.status === 'success').map((item) => item.file.name),
  )
  if (!expectedNames.size) {
    await loadDocs(true)
    return
  }

  for (let attempt = 0; attempt < 5; attempt += 1) {
    await loadDocs(true)
    const ready = [...expectedNames].every((name) => {
      const doc = docs.value.find((item) => item.filename === name)
      return doc && doc.chunk_count > 0
    })
    if (ready) return
    if (attempt < 4) {
      await new Promise((resolve) => setTimeout(resolve, 600))
    }
  }
}

/** 打开系统文件选择框 */
function openPicker() {
  fileInput.value?.click()
}

/** 校验后缀是否为支持的类型 */
function isSupported(name: string) {
  const dot = name.lastIndexOf('.')
  if (dot < 0) return false
  return ACCEPT.split(',').includes(name.slice(dot).toLowerCase())
}

/** 选择文件后回调 */
function onPick(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files) startUpload(Array.from(input.files))
  input.value = ''
}

/** 拖拽放下文件 */
function onDrop(event: DragEvent) {
  dragging.value = false
  const files = event.dataTransfer?.files
  if (files) startUpload(Array.from(files))
}

/** 按文件名更新对应上传项的进度 / 状态 */
function handleProgress(msg: KnowledgeSSEMessage) {
  if (msg.event_type === 'finish') {
    uploadFinished.value = true
    uploadFiles.value.forEach((item) => {
      if (item.status === 'pending' || item.status === 'uploading') {
        item.status = 'fail'
        item.error = item.error || t('knowledge.uploadFailed')
      }
    })
    void refreshDocsAfterUpload()
    return
  }
  if (msg.event_type === 'start') {
    uploadFiles.value.forEach((item) => {
      if (item.status === 'pending') item.status = 'uploading'
    })
    return
  }
  const item =
    typeof msg.file_index === 'number'
      ? uploadFiles.value[msg.file_index]
      : uploadFiles.value.find((u) => u.file.name === msg.filename)
  if (!item) {
    // 没有 file_index 的错误（如整批文件超过总大小限制）标记全部未完成项
    if (msg.event_type === 'error') {
      markFailed(msg.error_message ?? t('knowledge.uploadFailed'))
    }
    return
  }

  if (msg.event_type === 'error') {
    item.status = 'fail'
    item.progress = msg.progress ?? item.progress
    item.error = msg.error_message ?? t('knowledge.uploadFailed')
  } else if (msg.event_type === 'completed') {
    item.status = 'success'
    item.progress = 100
  } else if (msg.event_type === 'slicing_completed' || msg.event_type === 'writing') {
    item.status = 'uploading'
    item.progress = msg.progress ?? item.progress
  } else if (msg.event_type === 'processing') {
    item.status = 'uploading'
    item.progress = msg.progress ?? item.progress
  }
}

/** 将未完成的上传项标记为失败 */
function markFailed(message: string) {
  uploadFiles.value.forEach((item) => {
    if (item.status === 'pending' || item.status === 'uploading') {
      item.status = 'fail'
      item.error = message
    }
  })
  uploadFinished.value = true
}

/** 取消当前批次的 SSE 请求，未完成项标记为失败以便重试 */
function cancelUpload() {
  uploadController?.abort()
  uploadController = null
  markFailed(t('knowledge.cancelled'))
  uploadFinished.value = true
}

/** 清除当前批次的进度列表 */
function clearUploadProgress() {
  uploadFiles.value = []
  uploadFinished.value = false
}

/** 重新上传所有失败的文件 */
function retryFailed() {
  const files = uploadFiles.value.filter((item) => item.status === 'fail').map((item) => item.file)
  if (files.length) void startUpload(files)
}

/** 开始上传：过滤不支持/超限文件并消费 SSE 进度流 */
async function startUpload(files: File[]) {
  const supported = files.filter((file) => isSupported(file.name))
  if (supported.length < files.length) showToast(t('knowledge.unsupported'))
  if (!supported.length) return

  // 单文件大小校验，超限文件跳过；其余合法文件继续上传
  const validFiles = supported.filter((file) => file.size <= MAX_FILE_SIZE)
  if (validFiles.length < supported.length) showToast(t('knowledge.fileTooLarge'))
  if (!validFiles.length) return

  // 整批总大小校验，和后端 MAX_FOLDER_SIZE 保持一致
  const totalSize = validFiles.reduce((sum, file) => sum + file.size, 0)
  if (totalSize > MAX_FOLDER_SIZE) {
    showToast(t('knowledge.totalTooLarge'))
    return
  }

  uploadController?.abort()
  uploadController = new AbortController()
  uploadFinished.value = false

  uploadFiles.value = validFiles.map((file) => ({
    key: `${file.name}-${file.size}-${Math.random().toString(16).slice(2)}`,
    file,
    progress: 0,
    status: 'pending',
    error: '',
  }))

  try {
    await uploadKnowledgeFiles(
      validFiles,
      {
        onProgress: handleProgress,
        onError: (message) => markFailed(message || t('knowledge.uploadFailed')),
      },
      uploadController.signal,
    )
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') return
    markFailed(err instanceof Error ? err.message : t('knowledge.uploadFailed'))
  }
}

/** 打开删除确认弹窗 */
function askDelete(doc: KnowledgeDocument) {
  deleteTarget.value = doc
}

/** 确认删除文档 */
async function confirmDelete() {
  const target = deleteTarget.value
  if (!target) return
  try {
    await knowledgeApi.deleteByFilename(target.filename)
    docs.value = docs.value.filter((doc) => doc.id !== target.id)
    showToast(t('knowledge.deleteSuccess'), 'success')
  } catch {
    showToast(t('knowledge.deleteFailed'))
  }
}

/** 确认清空知识库 */
async function confirmClean() {
  try {
    await knowledgeApi.cleanAll()
    docs.value = []
    showToast(t('knowledge.cleanSuccess'), 'success')
  } catch {
    showToast(t('knowledge.cleanFailed'))
  }
}

/** MD5 记录变更后，如果连带删除了文档就刷新列表 */
function onMd5Changed(deleteDocuments: boolean) {
  if (deleteDocuments) void loadDocs()
}

/** 格式化文件大小 */
function formatSize(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

/** 格式化创建时间 */
function formatDate(value: string | null) {
  if (!value) return ''
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** 文档列表的副标题：分块数 + 创建时间，创建时间缺失时不显示分隔符 */
function docMeta(doc: KnowledgeDocument) {
  if (doc.chunk_count <= 0) {
    if (doc.status === 'failed') return t('knowledge.parseFailed')
    if (doc.status !== 'completed') return t('knowledge.parsing')
  }
  const chunkText = t('knowledge.chunkCount', { n: doc.chunk_count })
  const timeText = formatDate(doc.created_at)
  return timeText ? `${chunkText} · ${timeText}` : chunkText
}
</script>

<template>
  <div class="kb">
    <div class="kb-head">
      <h1>{{ t('knowledge.title') }}</h1>
      <div class="head-actions">
        <button type="button" class="md5-btn" @click="showMd5 = true">
          {{ t('knowledge.md5Title') }}
        </button>
        <button v-if="count" type="button" class="clean-btn" @click="showClean = true">
          <span class="clean-icon" aria-hidden="true"></span>
          {{ t('knowledge.cleanAll') }}
        </button>
      </div>
    </div>

    <!-- 拖拽 / 点击上传区域 -->
    <div
      class="dropzone"
      :class="{ active: dragging }"
      role="button"
      tabindex="0"
      @click="openPicker"
      @keydown.enter="openPicker"
      @dragover.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <input
        ref="fileInput"
        class="file-input"
        type="file"
        multiple
        :accept="ACCEPT"
        @change="onPick"
      />
      <svg
        class="drop-icon"
        width="40"
        height="40"
        viewBox="0 0 24 24"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M12 16V4m0 0L8 8m4-4 4 4M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <p class="drop-title">{{ t('knowledge.dropTitle') }}</p>
      <p class="drop-hint">{{ t('knowledge.dropHint') }}</p>

      <!-- 上传文档按钮 -->
      <button type="button" class="upload-btn" @click.stop="openPicker">
        {{ t('knowledge.upload') }}
      </button>
    </div>

    <!-- 上传进度列表 -->
    <div v-if="uploadFiles.length" class="upload-list">
      <div class="upload-overview">
        <div class="upload-overview-head">
          <span class="upload-overview-title">{{ t('knowledge.uploadProgress') }}</span>
          <span class="upload-overview-stat" :class="{ failed: uploadFinished && failedCount }">
            {{ uploadOverallProgress }}% · {{ uploadSummary }}
          </span>
        </div>
        <div class="overall-progress" :class="{ failed: uploadFinished && failedCount }">
          <span class="overall-progress-bar" :style="{ width: `${uploadOverallProgress}%` }"></span>
        </div>
      </div>
      <div class="upload-toolbar">
        <button v-if="hasActiveUpload" type="button" class="upload-action" @click="cancelUpload">
          {{ t('knowledge.cancelUpload') }}
        </button>
        <template v-else>
          <button v-if="failedCount" type="button" class="upload-action" @click="retryFailed">
            {{ t('knowledge.retryFailed') }}（{{ failedCount }}）
          </button>
          <button
            v-if="uploadFinished"
            type="button"
            class="upload-action"
            @click="clearUploadProgress"
          >
            {{ t('knowledge.close') }}
          </button>
        </template>
      </div>
      <div v-for="item in uploadFiles" :key="item.key" class="upload-item">
        <span class="upload-state" :class="item.status">
          <svg
            v-if="item.status === 'success'"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
          >
            <path
              d="M20 6 9 17l-5-5"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          <svg
            v-else-if="item.status === 'fail'"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
          >
            <circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2" />
            <path
              d="M12 8v4m0 4h.01"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
            />
          </svg>
          <svg v-else class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none">
            <path
              d="M12 3a9 9 0 1 0 9 9"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
            />
          </svg>
        </span>
        <span class="upload-name">{{ item.file.name }}</span>
        <span v-if="item.status === 'fail' && item.error" class="upload-error">{{
          item.error
        }}</span>
        <span v-else class="upload-size">{{ formatSize(item.file.size) }}</span>
        <span class="progress-wrap">
          <span class="progress" :class="{ failed: item.status === 'fail' }">
            <span class="progress-bar" :style="{ width: `${item.progress}%` }"></span>
          </span>
          <span class="progress-value">{{ item.progress }}%</span>
        </span>
      </div>
    </div>

    <!-- 知识库文档列表 -->
    <div class="section">
      <div class="section-head">
        <span class="section-title">
          {{ t('knowledge.sectionTitle') }}（{{ filteredDocs.length }}）
        </span>
        <input
          v-model="search"
          type="search"
          class="search-input"
          :placeholder="t('knowledge.searchPlaceholder')"
        />
      </div>

      <div v-if="loading" class="skeleton-list">
        <div v-for="i in 3" :key="i" class="skeleton"></div>
      </div>

      <div v-else-if="filteredDocs.length" class="doc-list">
        <div
          v-for="doc in pagedDocs"
          :key="doc.id"
          class="doc-item"
          @click="detailFilename = doc.filename"
        >
          <svg
            class="doc-icon"
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Zm0 0v5h5"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          <div class="doc-info">
            <span class="doc-name">{{ doc.filename }}</span>
            <span
              class="doc-meta"
              :class="{ failed: doc.status === 'failed' }"
              :title="doc.status === 'failed' ? (doc.error_message ?? '') : undefined"
            >
              {{ docMeta(doc) }}
            </span>
          </div>
          <button
            type="button"
            class="doc-delete"
            :aria-label="t('knowledge.remove')"
            @click.stop="askDelete(doc)"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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
      </div>

      <div v-else class="empty">
        {{ count ? t('knowledge.noResults') : t('knowledge.empty') }}
      </div>

      <!-- 分页：仅超过一页时显示 -->
      <div v-if="pageCount > 1" class="pager">
        <button type="button" :disabled="page <= 1" @click="page--">
          {{ t('knowledge.prevPage') }}
        </button>
        <span>{{ page }} / {{ pageCount }}</span>
        <button type="button" :disabled="page >= pageCount" @click="page++">
          {{ t('knowledge.nextPage') }}
        </button>
      </div>
    </div>

    <!-- 删除 / 清空确认弹窗 -->
    <ConfirmDialog
      :open="!!deleteTarget"
      :title="t('knowledge.confirm')"
      :message="t('knowledge.deleteConfirm')"
      :confirm-text="t('knowledge.delete')"
      :cancel-text="t('knowledge.cancel')"
      danger
      @update:open="deleteTarget = null"
      @confirm="confirmDelete"
    />
    <ConfirmDialog
      :open="showClean"
      :title="t('knowledge.cleanAll')"
      :message="t('knowledge.cleanConfirm')"
      :confirm-text="t('knowledge.cleanAll')"
      :cancel-text="t('knowledge.cancel')"
      danger
      @update:open="showClean = false"
      @confirm="confirmClean"
    />

    <!-- 文档详情抽屉 -->
    <KnowledgeDetailDrawer :filename="detailFilename" @close="detailFilename = null" />

    <!-- MD5 去重记录管理 -->
    <KnowledgeMd5Dialog v-model:open="showMd5" @changed="onMd5Changed" @notify="showToast" />

    <!-- 轻提示 -->
    <ToastMessage :message="toast.message" :type="toast.type" />
  </div>
</template>

<style scoped lang="scss">
.kb {
  width: 672px;
  box-sizing: border-box;
  margin-left: 322px;
  margin-top: 32px;

  .kb-head {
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

    .head-actions {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-shrink: 0;
    }

    .md5-btn {
      flex-shrink: 0;
      padding: 8px 16px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background-color: transparent;
      font-family: 'Noto Sans SC';
      font-size: 14px;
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

    .clean-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
      padding: 8px 16px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background-color: transparent;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      color: #9f2f2d;
      cursor: pointer;
      transition:
        background-color 0.2s,
        border-color 0.2s;

      &:hover {
        background-color: rgb(253, 235, 236);
      }

      /* 垃圾桶图标：用遮罩跟随文字颜色 */
      .clean-icon {
        width: 15px;
        height: 15px;
        flex-shrink: 0;
        background-color: currentColor;
        -webkit-mask: url('../assets/knowlegeicon/ic_public_delete.svg') no-repeat center / contain;
        mask: url('../assets/knowlegeicon/ic_public_delete.svg') no-repeat center / contain;
      }
    }
  }

  /* 拖拽 / 点击上传区域 */
  .dropzone {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    margin-top: 20px;
    padding: 40px 24px;
    border: 1.5px dashed var(--border-color);
    border-radius: 12px;
    background-color: transparent;
    color: var(--text-muted);
    transition:
      border-color 0.2s,
      background-color 0.2s;

    &:hover,
    &.active {
      border-color: var(--accent-bright);
    }

    .file-input {
      display: none;
    }

    .drop-icon {
      color: #a09e9a;
    }

    .drop-title {
      font-family: Noto Sans SC;
      font-size: 15px;
      line-height: 22px;
      color: var(--text-primary);
      margin: 0;
    }

    .drop-hint {
      font-family: Noto Sans SC;
      font-size: 13px;
      line-height: 18px;
      color: var(--text-secondary);
      margin: 0;
    }
  }

  /* 上传文档按钮 */
  .upload-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    margin-top: 8px;
    border: none;
    border-radius: 10px;
    background-color: var(--accent);
    color: var(--text-on-accent);
    font-family: Noto Sans SC;
    font-size: 14px;
    line-height: 20px;
    padding: 9px 20px;
    cursor: pointer;
    transition: background-color 0.2s;

    &:hover {
      background-color: var(--accent-strong);
    }
  }

  /* 上传进度列表 */
  .upload-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-top: 16px;

    .upload-overview {
      padding: 12px 16px;
      border: 1px solid var(--border-color);
      border-radius: 10px;
      background-color: var(--bg-card);
    }

    .upload-overview-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 8px;
    }

    .upload-overview-title {
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-primary);
    }

    .upload-overview-stat {
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-secondary);

      &.failed {
        color: var(--danger);
      }
    }

    .overall-progress {
      height: 8px;
      overflow: hidden;
      border-radius: 999px;
      background-color: var(--bg-hover-strong);

      .overall-progress-bar {
        display: block;
        width: 0;
        height: 100%;
        border-radius: inherit;
        background-color: var(--accent);
        transition: width 0.25s ease;
      }

      &.failed .overall-progress-bar {
        background-color: var(--danger);
      }
    }

    .upload-toolbar {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
    }

    .upload-action {
      padding: 6px 14px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background-color: transparent;
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-secondary);
      cursor: pointer;
      transition:
        color 0.2s,
        border-color 0.2s,
        background-color 0.2s;

      &:hover {
        color: var(--text-primary);
        border-color: var(--text-secondary);
        background-color: var(--bg-hover);
      }
    }

    .upload-item {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 16px;
      border: 1px solid var(--border-color);
      border-radius: 10px;
      background-color: var(--bg-card);
    }

    .upload-state {
      display: inline-flex;
      flex-shrink: 0;
      color: var(--accent);

      &.success {
        color: var(--accent-bright);
      }

      &.fail {
        color: var(--danger);
      }

      .spin {
        animation: kb-spin 0.9s linear infinite;
      }
    }

    .upload-name {
      flex: 1;
      min-width: 0;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .upload-size {
      flex-shrink: 0;
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--text-muted);
    }

    .upload-error {
      flex-shrink: 0;
      max-width: 240px;
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--danger);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .progress-wrap {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
      width: 136px;
    }

    .progress {
      flex: 1;
      height: 6px;
      border-radius: 999px;
      background-color: var(--bg-hover-strong);
      overflow: hidden;

      .progress-bar {
        display: block;
        height: 100%;
        border-radius: 999px;
        background-color: var(--accent);
        transition: width 0.2s;
      }

      &.failed .progress-bar {
        background-color: var(--danger);
      }
    }

    .progress-value {
      width: 32px;
      flex-shrink: 0;
      text-align: right;
      font-family: 'Noto Sans SC';
      font-size: 11px;
      color: var(--text-muted);
    }
  }

  /* 知识库列表 */
  .section {
    width: 100%;
    box-sizing: border-box;
    background-color: transparent;
    border: 0.666667px solid var(--border-color);
    border-radius: 12px;
    margin-top: 24px;
    overflow: hidden;

    .section-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 16px 20px;
      border-bottom: 1px solid var(--border-color);

      .section-title {
        font-family: Noto Sans SC;
        font-size: 17px;
        line-height: 20px;
        color: var(--text-primary);
      }

      .search-input {
        width: 200px;
        padding: 7px 12px;
        border: 1px solid var(--border-color);
        border-radius: 8px;
        background-color: transparent;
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
    }

    .skeleton-list {
      display: flex;
      flex-direction: column;
      gap: 12px;
      padding: 16px 20px;

      .skeleton {
        height: 40px;
        border-radius: 8px;
        background-color: var(--bg-hover);
        animation: kb-pulse 1.4s ease-in-out infinite;
      }
    }

    .doc-item {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 16px 20px;
      cursor: pointer;
      transition: background-color 0.2s;

      &:not(:last-child) {
        border-bottom: 1px solid var(--border-color);
      }

      &:hover {
        background-color: var(--bg-hover);
      }

      .doc-icon {
        flex-shrink: 0;
        color: var(--text-secondary);
      }

      .doc-info {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 2px;

        .doc-name {
          font-family: Noto Sans SC;
          font-size: 15px;
          line-height: 20px;
          color: var(--text-primary);
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }

        .doc-meta {
          font-family: Noto Sans SC;
          font-size: 12px;
          line-height: 16px;
          color: var(--text-muted);

          &.failed {
            color: var(--danger);
          }
        }
      }

      .doc-delete {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        width: 28px;
        height: 28px;
        padding: 0;
        border: none;
        border-radius: 8px;
        background: transparent;
        color: var(--text-muted);
        cursor: pointer;
        transition:
          color 0.2s,
          background-color 0.2s;

        &:hover {
          color: var(--danger);
          background-color: var(--bg-hover-strong);
        }
      }
    }

    .empty {
      padding: 48px 20px;
      text-align: center;
      font-family: Noto Sans SC;
      font-size: 14px;
      color: var(--text-muted);
    }

    .pager {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      padding: 14px 20px;
      border-top: 1px solid var(--border-color);

      button {
        padding: 6px 12px;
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
}

@keyframes kb-spin {
  to {
    transform: rotate(360deg);
  }
}

@keyframes kb-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}
</style>
