<!-- 知识库文档详情抽屉：查看正文与分块 -->
<script setup lang="ts">
import { onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { knowledgeApi } from '@/api/knowledge'
import type { KnowledgeDocumentDetail } from '@/types'

const props = defineProps<{
  /** 当前查看的文件名，为空时关闭抽屉 */
  filename: string | null
}>()

const emit = defineEmits<{
  (e: 'close'): void
}>()

const { t } = useI18n()
/** 当前标签页：正文 / 分块 */
const tab = ref<'content' | 'chunks'>('content')
/** 后端返回的文档详情，未加载完成时为 null */
const detail = ref<KnowledgeDocumentDetail | null>(null)
/** 详情请求是否进行中 */
const loading = ref(false)
/** 详情请求是否失败 */
const error = ref(false)
/** 图片原始地址 -> blob URL，<img> 使用 blob URL 才能带上鉴权后的二进制 */
const imageUrls = ref<Record<string, string>>({})
/** 加载失败的图片地址 */
const imageErrors = ref<Record<string, boolean>>({})
/** 请求序号：快速切换文档时用于丢弃过期请求的结果 */
let loadId = 0

/** 释放所有已创建的 blob URL，避免内存泄漏 */
function revokeImages() {
  Object.values(imageUrls.value).forEach((url) => URL.revokeObjectURL(url))
  imageUrls.value = {}
  imageErrors.value = {}
}

/**
 * 图片接口需要 JWT，不能直接作为 <img src>，统一拉成 blob URL 再渲染。
 * id 用于判断加载期间是否已经切换到别的文档。
 */
async function loadImages(doc: KnowledgeDocumentDetail, id: number) {
  // 文档级图片 + 每个分块的图片，先去重
  const urls = new Set<string>()
  doc.images.forEach((url) => urls.add(url))
  doc.chunks.forEach((chunk) => chunk.images.forEach((url) => urls.add(url)))
  const loaded = await Promise.all(
    [...urls].map(async (url) => {
      try {
        const blob = await knowledgeApi.image(url)
        return { url, blobUrl: URL.createObjectURL(blob) }
      } catch {
        // 单张图片失败不影响其它图片和正文展示
        return { url, blobUrl: null }
      }
    }),
  )
  // 加载期间用户已切换文档：丢弃并释放这批 blob URL
  if (id !== loadId) {
    loaded.forEach((entry) => {
      if (entry.blobUrl) URL.revokeObjectURL(entry.blobUrl)
    })
    return
  }
  const nextUrls: Record<string, string> = {}
  const nextErrors: Record<string, boolean> = {}
  loaded.forEach((entry) => {
    if (entry.blobUrl) nextUrls[entry.url] = entry.blobUrl
    else nextErrors[entry.url] = true
  })
  imageUrls.value = nextUrls
  imageErrors.value = nextErrors
}

/** 文件名变化时重新加载详情；filename 为空则关闭抽屉内容 */
watch(
  () => props.filename,
  async (filename) => {
    const id = ++loadId
    revokeImages()
    if (!filename) {
      detail.value = null
      return
    }
    // 切换文档时重置标签页和请求状态
    tab.value = 'content'
    loading.value = true
    error.value = false
    try {
      const data = await knowledgeApi.detail(filename)
      if (id !== loadId) return
      detail.value = data
      if (!data) error.value = true
      else void loadImages(data, id)
    } catch {
      if (id === loadId) error.value = true
    } finally {
      if (id === loadId) loading.value = false
    }
  },
  { immediate: true },
)

/** 组件卸载时让进行中的请求失效，并释放图片资源 */
onUnmounted(() => {
  loadId++
  revokeImages()
})
</script>

<template>
  <!-- 挂到 body 下，避免受父页面的 overflow / z-index 影响 -->
  <Teleport to="body">
    <!-- 打开/关闭时的淡入淡出动画 -->
    <Transition name="drawer">
      <!-- filename 有值才显示；点击遮罩空白处关闭 -->
      <div v-if="filename" class="overlay" @click.self="emit('close')">
        <aside class="drawer">
          <!-- 头部：标题优先用后端返回的文件名，未加载完时用 props -->
          <header class="drawer-head">
            <h2 class="drawer-title">{{ detail?.filename || filename }}</h2>
            <button
              type="button"
              class="close"
              :aria-label="t('knowledge.close')"
              @click="emit('close')"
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

          <!-- 正文 / 分块 标签页 -->
          <div class="tabs">
            <button
              type="button"
              class="tab"
              :class="{ active: tab === 'content' }"
              @click="tab = 'content'"
            >
              {{ t('knowledge.detail') }}
            </button>
            <button
              type="button"
              class="tab"
              :class="{ active: tab === 'chunks' }"
              @click="tab = 'chunks'"
            >
              {{ t('knowledge.chunks') }}（{{ detail?.chunks.length || 0 }}）
            </button>
          </div>

          <!-- 内容区：加载中 / 失败 / 详情，三态互斥 -->
          <div class="drawer-body">
            <div v-if="loading" class="state">{{ t('knowledge.loading') }}</div>
            <div v-else-if="error" class="state error">{{ t('knowledge.detailFailed') }}</div>
            <template v-else-if="detail">
              <!-- 正文标签页 -->
              <template v-if="tab === 'content'">
                <pre class="content">{{ detail.content }}</pre>
                <!-- 文档级图片：加载中 / 失败 / 成功三态 -->
                <template v-for="(img, index) in detail.images" :key="index">
                  <img
                    v-if="imageUrls[img]"
                    :src="imageUrls[img]"
                    class="doc-image"
                    :alt="`image-${index}`"
                  />
                  <div v-else-if="imageErrors[img]" class="image-state error">
                    {{ t('knowledge.imageFailed') }}
                  </div>
                  <div v-else class="image-state">{{ t('knowledge.imageLoading') }}</div>
                </template>
              </template>
              <!-- 分块标签页 -->
              <template v-else>
                <div v-for="chunk in detail.chunks" :key="chunk.chunk_id" class="chunk">
                  <div class="chunk-meta">
                    <span class="chunk-index">#{{ chunk.index + 1 }}</span>
                    <span v-if="chunk.page > 0">{{ t('knowledge.page') }} {{ chunk.page }}</span>
                  </div>
                  <pre class="chunk-content">{{ chunk.content }}</pre>
                  <!-- 当前分块内的图片：加载中 / 失败 / 成功三态 -->
                  <template v-for="(img, index) in chunk.images" :key="index">
                    <img
                      v-if="imageUrls[img]"
                      :src="imageUrls[img]"
                      class="doc-image"
                      :alt="`chunk-${chunk.index}-image-${index}`"
                    />
                    <div v-else-if="imageErrors[img]" class="image-state error">
                      {{ t('knowledge.imageFailed') }}
                    </div>
                    <div v-else class="image-state">{{ t('knowledge.imageLoading') }}</div>
                  </template>
                </div>
              </template>
            </template>
          </div>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped lang="scss">
/* 全屏遮罩：固定在视口上，抽屉靠右 */
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  justify-content: flex-end;
  background-color: rgba(0, 0, 0, 0.4);
}

/* 抽屉主体：右侧贴边，宽度随屏幕收缩 */
.drawer {
  display: flex;
  flex-direction: column;
  width: 640px;
  max-width: 90vw;
  height: 100%;
  background-color: var(--bg-card);
  border-left: 1px solid var(--border-color);

  /* 头部：标题 + 关闭按钮 */
  .drawer-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 16px 24px;
    border-bottom: 1px solid var(--border-color);

    /* 标题单行显示，超出省略 */
    .drawer-title {
      flex: 1;
      min-width: 0;
      margin: 0;
      font-family: 'Noto Sans SC';
      font-size: 16px;
      font-weight: 500;
      line-height: 22px;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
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
      transition:
        color 0.2s,
        background-color 0.2s;

      &:hover {
        color: var(--text-primary);
        background-color: var(--bg-hover);
      }
    }
  }

  /* 标签页：当前页用底部高亮线标识 */
  .tabs {
    display: flex;
    gap: 8px;
    padding: 0 24px;
    border-bottom: 1px solid var(--border-color);

    .tab {
      padding: 12px 4px;
      border: none;
      border-bottom: 2px solid transparent;
      background: transparent;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      color: var(--text-secondary);
      cursor: pointer;
      transition:
        color 0.2s,
        border-color 0.2s;

      &.active {
        color: var(--accent);
        border-bottom-color: var(--accent);
      }
    }
  }

  /* 内容区：自身滚动，头部和标签页固定 */
  .drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 24px;

    /* 加载中 / 失败提示 */
    .state {
      padding: 64px 0;
      text-align: center;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      color: var(--text-muted);

      &.error {
        color: var(--danger);
      }
    }

    /* 正文：保留换行和空格 */
    .content {
      margin: 0;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      line-height: 1.8;
      color: var(--text-primary);
      white-space: pre-wrap;
      word-break: break-word;
    }

    /* 单个分块卡片 */
    .chunk {
      padding: 16px;
      border: 1px solid var(--border-color);
      border-radius: 10px;
      background-color: var(--bg-soft);

      &:not(:last-child) {
        margin-bottom: 16px;
      }

      .chunk-meta {
        display: flex;
        gap: 8px;
        margin-bottom: 8px;
        font-family: 'Noto Sans SC';
        font-size: 12px;
        color: var(--text-muted);

        .chunk-index {
          color: var(--text-secondary);
          font-weight: 500;
        }
      }

      .chunk-content {
        margin: 0;
        font-family: 'Noto Sans SC';
        font-size: 14px;
        line-height: 1.8;
        color: var(--text-primary);
        white-space: pre-wrap;
        word-break: break-word;
      }
    }

    /* 文档 / 分块图片统一样式 */
    .doc-image {
      display: block;
      width: 100%;
      margin-top: 16px;
      border: 1px solid var(--border-color);
      border-radius: 10px;
    }

    /* 图片加载中 / 失败的占位 */
    .image-state {
      margin-top: 16px;
      padding: 24px 16px;
      border: 1px dashed var(--border-color);
      border-radius: 10px;
      text-align: center;
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-muted);

      &.error {
        color: var(--danger);
      }
    }
  }
}

/* 抽屉整体淡入淡出 */
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.2s ease;
}

.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
</style>
