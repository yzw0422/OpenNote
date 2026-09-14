<!-- 该组件用于显示知识库管理页面 -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()

/** 允许上传的文件后缀 */
const ACCEPT = '.pdf,.txt,.md,.markdown,.doc,.docx,.ppt,.pptx'

/** 知识库文档项 */
interface DocItem {
  id: string
  name: string
  size: number
}

const docs = ref<DocItem[]>([])
const fileInput = ref<HTMLInputElement | null>(null)
const dragging = ref(false)

const count = computed(() => docs.value.length)

/** 打开系统文件选择框 */
function openPicker() {
  fileInput.value?.click()
}

/** 校验后缀是否为支持的类型 */
function isSupported(name: string) {
  const ext = name.slice(name.lastIndexOf('.')).toLowerCase()
  return ACCEPT.split(',').includes(ext)
}

/** 将文件加入知识库列表 */
function addFiles(files: FileList | null) {
  if (!files) return
  Array.from(files).forEach((file) => {
    if (!isSupported(file.name)) return
    docs.value.push({
      id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      name: file.name,
      size: file.size,
    })
  })
}

/** 选择文件后回调 */
function onPick(event: Event) {
  const input = event.target as HTMLInputElement
  addFiles(input.files)
  input.value = ''
}

/** 拖拽放下文件 */
function onDrop(event: DragEvent) {
  dragging.value = false
  addFiles(event.dataTransfer?.files ?? null)
}

/** 从知识库移除文档 */
function removeDoc(id: string) {
  docs.value = docs.value.filter((doc) => doc.id !== id)
}

/** 格式化文件大小 */
function formatSize(size: number) {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}
</script>

<template>
  <div class="kb">
    <h1>{{ t('knowledge.title') }}</h1>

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

    <!-- 知识库文档列表 -->
    <div class="section">
      <div class="section-head">
        <span class="section-title">{{ t('knowledge.sectionTitle') }}（{{ count }}）</span>
      </div>

      <div v-if="count" class="doc-list">
        <div v-for="doc in docs" :key="doc.id" class="doc-item">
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
          <span class="doc-name">{{ doc.name }}</span>
          <span class="doc-size">{{ formatSize(doc.size) }}</span>
          <button
            type="button"
            class="doc-delete"
            :aria-label="t('knowledge.remove')"
            @click="removeDoc(doc.id)"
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
  </div>
</template>

<style scoped lang="scss">
.kb {
  width: 672px;
  box-sizing: border-box;
  margin-left: 322px;
  margin-top: 32px;

  h1 {
    font-family: Noto Serif SC;
    font-size: 24px;
    font-weight: 500;
    color: var(--text-primary);
    margin: 0;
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
      color: var(--accent-bright);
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

    .doc-item {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 16px 20px;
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

      .doc-name {
        flex: 1;
        min-width: 0;
        font-family: Noto Sans SC;
        font-size: 15px;
        line-height: 20px;
        color: var(--text-primary);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }

      .doc-size {
        flex-shrink: 0;
        font-family: Noto Sans SC;
        font-size: 13px;
        line-height: 18px;
        color: var(--text-secondary);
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
</style>
