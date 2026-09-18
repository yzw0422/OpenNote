<!-- 知识库文档详情抽屉：查看正文与分块 -->
<script setup lang="ts">
import { ref, watch } from 'vue'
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
const tab = ref<'content' | 'chunks'>('content')
const detail = ref<KnowledgeDocumentDetail | null>(null)
const loading = ref(false)
const error = ref(false)

/** 根据文件名加载详情，文件名变化时重置状态 */
watch(
  () => props.filename,
  async (filename) => {
    if (!filename) {
      detail.value = null
      return
    }
    tab.value = 'content'
    loading.value = true
    error.value = false
    try {
      detail.value = await knowledgeApi.detail(filename)
      if (!detail.value) error.value = true
    } catch {
      error.value = true
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)
</script>

<template>
  <Teleport to="body">
    <Transition name="drawer">
      <div v-if="filename" class="overlay" @click.self="emit('close')">
        <aside class="drawer">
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

          <div class="drawer-body">
            <div v-if="loading" class="state">{{ t('knowledge.loading') }}</div>
            <div v-else-if="error" class="state error">{{ t('knowledge.detailFailed') }}</div>
            <template v-else-if="detail">
              <template v-if="tab === 'content'">
                <pre class="content">{{ detail.content }}</pre>
                <img
                  v-for="(img, index) in detail.images"
                  :key="index"
                  :src="img"
                  class="doc-image"
                  :alt="`image-${index}`"
                />
              </template>
              <template v-else>
                <div v-for="chunk in detail.chunks" :key="chunk.chunk_id" class="chunk">
                  <div class="chunk-meta">
                    <span class="chunk-index">#{{ chunk.index + 1 }}</span>
                    <span v-if="chunk.page > 0">{{ t('knowledge.page') }} {{ chunk.page }}</span>
                  </div>
                  <pre class="chunk-content">{{ chunk.content }}</pre>
                  <img
                    v-for="(img, index) in chunk.images"
                    :key="index"
                    :src="img"
                    class="doc-image"
                    :alt="`chunk-${chunk.index}-image-${index}`"
                  />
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
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  justify-content: flex-end;
  background-color: rgba(0, 0, 0, 0.4);
}

.drawer {
  display: flex;
  flex-direction: column;
  width: 640px;
  max-width: 90vw;
  height: 100%;
  background-color: var(--bg-card);
  border-left: 1px solid var(--border-color);

  .drawer-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 16px 24px;
    border-bottom: 1px solid var(--border-color);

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

  .drawer-body {
    flex: 1;
    overflow-y: auto;
    padding: 24px;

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

    .content {
      margin: 0;
      font-family: 'Noto Sans SC';
      font-size: 14px;
      line-height: 1.8;
      color: var(--text-primary);
      white-space: pre-wrap;
      word-break: break-word;
    }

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

    .doc-image {
      display: block;
      width: 100%;
      margin-top: 16px;
      border: 1px solid var(--border-color);
      border-radius: 10px;
    }
  }
}

.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.2s ease;
}

.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
</style>
