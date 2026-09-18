<!-- 知识库管理页面：文档上传、列表、详情与删除 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { knowledgeApi } from '@/api/knowledge'
import { uploadKnowledgeFiles } from '@/utils/knowledgeUpload'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import KnowledgeDetailDrawer from '@/components/KnowledgeDetailDrawer.vue'
import type { KnowledgeDocument, KnowledgeSSEMessage } from '@/types'

const { t } = useI18n()

/** 允许上传的文件后缀 */
const ACCEPT = '.pdf,.txt,.md,.markdown,.doc,.docx,.ppt,.pptx'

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
const deleteTarget = ref<KnowledgeDocument | null>(null)
const detailFilename = ref<string | null>(null)

let uploadController: AbortController | null = null

const count = computed(() => docs.value.length)
const allUploadDone = computed(
  () => uploadFiles.value.length > 0 && uploadFiles.value.every((u) => u.status === 'success'),
)

/** 拉取知识库文档列表 */
async function loadDocs() {
  loading.value = true
  try {
    const data = await knowledgeApi.list()
    docs.value = data.documents
  } catch {
    alert(t('knowledge.loadFailed'))
  } finally {
    loading.value = false
  }
}

onMounted(loadDocs)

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
    loadDocs()
    if (allUploadDone.value) uploadFiles.value = []
    return
  }
  const item = uploadFiles.value.find((u) => u.file.name === msg.filename)
  if (!item) return

  if (msg.event_type === 'processing') {
    item.status = 'uploading'
    item.progress = msg.progress ?? item.progress
  } else if (msg.event_type === 'completed') {
    item.status = 'success'
    item.progress = 100
  } else if (msg.event_type === 'error') {
    item.status = 'fail'
    item.error = msg.error_message ?? t('knowledge.uploadFailed')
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
}

/** 开始上传：过滤不支持的文件并消费 SSE 进度流 */
async function startUpload(files: File[]) {
  const supported = files.filter((file) => isSupported(file.name))
  if (supported.length < files.length) alert(t('knowledge.unsupported'))
  if (!supported.length) return

  uploadController?.abort()
  uploadController = new AbortController()

  uploadFiles.value = supported.map((file) => ({
    key: `${file.name}-${file.size}-${Math.random().toString(16).slice(2)}`,
    file,
    progress: 0,
    status: 'pending',
    error: '',
  }))

  try {
    await uploadKnowledgeFiles(
      supported,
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
  } catch {
    alert(t('knowledge.deleteFailed'))
  }
}

/** 确认清空知识库 */
async function confirmClean() {
  try {
    await knowledgeApi.cleanAll()
    docs.value = []
  } catch {
    alert(t('knowledge.cleanFailed'))
  }
}

/** 格式化文件大小 */
function formatSize(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

/** 格式化创建时间 */
function formatDate(value: string) {
  if (!value) return ''
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}
</script>

<template>
  <div class="kb">
    <div class="kb-head">
      <h1>{{ t('knowledge.title') }}</h1>
      <button v-if="count" type="button" class="clean-btn" @click="showClean = true">
        <span class="clean-icon" aria-hidden="true"></span>
        {{ t('knowledge.cleanAll') }}
      </button>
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
        <span v-if="item.status === 'uploading'" class="progress">
          <span class="progress-bar" :style="{ width: `${item.progress}%` }"></span>
        </span>
      </div>
      <p v-if="allUploadDone" class="upload-done">{{ t('knowledge.uploadSuccess') }}</p>
    </div>

    <!-- 知识库文档列表 -->
    <div class="section">
      <div class="section-head">
        <span class="section-title">{{ t('knowledge.sectionTitle') }}（{{ count }}）</span>
      </div>

      <div v-if="loading" class="skeleton-list">
        <div v-for="i in 3" :key="i" class="skeleton"></div>
      </div>

      <div v-else-if="count" class="doc-list">
        <div
          v-for="doc in docs"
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
            <span class="doc-meta">
              {{
                doc.chunk_count > 0
                  ? `${t('knowledge.chunkCount', { n: doc.chunk_count })} · ${formatDate(doc.created_at)}`
                  : t('knowledge.parsing')
              }}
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

      <div v-else class="empty">{{ t('knowledge.empty') }}</div>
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

    .progress {
      flex-shrink: 0;
      width: 96px;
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
    }

    .upload-done {
      margin: 0;
      text-align: center;
      font-family: 'Noto Sans SC';
      font-size: 12px;
      color: var(--accent);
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
      padding: 16px 20px;
      border-bottom: 1px solid var(--border-color);

      .section-title {
        font-family: Noto Sans SC;
        font-size: 17px;
        line-height: 20px;
        color: var(--text-primary);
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
