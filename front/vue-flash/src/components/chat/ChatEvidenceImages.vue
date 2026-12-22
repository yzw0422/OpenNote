<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { knowledgeApi } from '@/api/knowledge'
import type { ChatEvidenceImage } from '@/types'

interface ImageState {
  status: 'loading' | 'loaded' | 'error'
  objectUrl?: string
}

const props = defineProps<{
  /** thinking 事件的 details；图片引用位于 details.results[].images */
  details?: Record<string, unknown>
}>()

const imageStates = ref<Record<string, ImageState>>({})
const preview = ref<ChatEvidenceImage | null>(null)
let loadGeneration = 0

function asRecord(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null
}

/**
 * 从检索证据事件中提取去重后的知识库图片。
 * 仅接受知识库鉴权图片路径，避免把模型生成的任意外链当作证据图片加载。
 */
function extractImages(details?: Record<string, unknown>): ChatEvidenceImage[] {
  const results = details?.results
  if (!Array.isArray(results)) return []

  const images = new Map<string, ChatEvidenceImage>()
  results.forEach((result) => {
    const evidence = asRecord(result)
    if (!Array.isArray(evidence?.images)) return
    evidence.images.forEach((raw) => {
      const image = asRecord(raw)
      if (
        typeof image?.url !== 'string' ||
        !image.url.startsWith('/knowledge/image/') ||
        images.has(image.url)
      ) {
        return
      }
      images.set(image.url, {
        url: image.url,
        document: typeof image.document === 'string' ? image.document : undefined,
        page: typeof image.page === 'number' ? image.page : null,
      })
    })
  })
  return [...images.values()]
}

const images = computed(() => extractImages(props.details))
const loadedCount = computed(
  () => images.value.filter((image) => imageStates.value[image.url]?.status === 'loaded').length,
)

function revokeObjectUrls() {
  Object.values(imageStates.value).forEach((state) => {
    if (state.objectUrl) URL.revokeObjectURL(state.objectUrl)
  })
  preview.value = null
}

/** 图片接口要求 JWT，先拉取二进制，再转换为可供 <img> 使用的 Blob URL */
async function loadImages(items: ChatEvidenceImage[], generation: number) {
  revokeObjectUrls()
  imageStates.value = Object.fromEntries(
    items.map((image) => [image.url, { status: 'loading' as const }]),
  )

  const loaded = await Promise.all(
    items.map(async (image) => {
      try {
        const blob = await knowledgeApi.image(image.url)
        return { url: image.url, objectUrl: URL.createObjectURL(blob) }
      } catch {
        return { url: image.url, objectUrl: null }
      }
    }),
  )

  if (generation !== loadGeneration) {
    loaded.forEach((entry) => {
      if (entry.objectUrl) URL.revokeObjectURL(entry.objectUrl)
    })
    return
  }

  imageStates.value = Object.fromEntries(
    loaded.map((entry) => [
      entry.url,
      entry.objectUrl
        ? ({ status: 'loaded', objectUrl: entry.objectUrl } as ImageState)
        : ({ status: 'error' } as ImageState),
    ]),
  )
}

watch(
  () => images.value.map((image) => image.url).join('|'),
  () => void loadImages(images.value, ++loadGeneration),
  { immediate: true },
)

function openPreview(image: ChatEvidenceImage) {
  if (imageStates.value[image.url]?.status === 'loaded') preview.value = image
}

function previewUrl(): string {
  return preview.value ? (imageStates.value[preview.value.url]?.objectUrl ?? '') : ''
}

function closePreview() {
  preview.value = null
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') closePreview()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onUnmounted(() => {
  loadGeneration++
  window.removeEventListener('keydown', onKeydown)
  revokeObjectUrls()
})
</script>

<template>
  <section v-if="images.length" class="evidence-images" aria-label="检索命中的图片">
    <header class="evidence-images-head">
      <span>检索命中的图片</span>
      <span class="evidence-images-count">{{ loadedCount }}/{{ images.length }}</span>
    </header>
    <div class="evidence-images-grid">
      <button
        v-for="image in images"
        :key="image.url"
        class="evidence-image"
        :class="imageStates[image.url]?.status ?? 'loading'"
        type="button"
        :disabled="imageStates[image.url]?.status !== 'loaded'"
        :aria-label="`查看 ${image.document ?? '知识库文档'} 的图片`"
        @click="openPreview(image)"
      >
        <img
          v-if="imageStates[image.url]?.objectUrl"
          :src="imageStates[image.url]?.objectUrl"
          :alt="`${image.document ?? '知识库文档'}${image.page ? `第 ${image.page} 页` : ''}的检索图片`"
        />
        <span v-else class="evidence-image-state">
          {{ imageStates[image.url]?.status === 'error' ? '图片加载失败' : '正在加载图片…' }}
        </span>
        <span v-if="image.page" class="evidence-image-page">第 {{ image.page }} 页</span>
      </button>
    </div>
  </section>

  <Teleport to="body">
    <div v-if="preview" class="evidence-preview-overlay" @click.self="closePreview">
      <figure class="evidence-preview-card">
        <button
          class="evidence-preview-close"
          type="button"
          aria-label="关闭图片预览"
          @click="closePreview"
        >
          ×
        </button>
        <img :src="previewUrl()" :alt="preview?.document ?? '检索命中的图片'" />
        <figcaption>
          <span>{{ preview?.document ?? '知识库文档' }}</span>
          <span v-if="preview?.page">第 {{ preview.page }} 页</span>
        </figcaption>
      </figure>
    </div>
  </Teleport>
</template>

<style scoped lang="scss">
.evidence-images {
  margin-top: 10px;
  padding: 10px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background: var(--bg-card);
}

.evidence-images-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
}

.evidence-images-count {
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
}

.evidence-images-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
  gap: 8px;
}

.evidence-image {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 92px;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background: var(--bg-soft);
  color: var(--text-muted);
  cursor: zoom-in;

  &:disabled {
    cursor: default;
  }

  &.error {
    cursor: not-allowed;
  }

  img {
    display: block;
    width: 100%;
    height: 104px;
    object-fit: cover;
    transition: transform 0.18s ease;
  }

  &:not(:disabled):hover img {
    transform: scale(1.025);
  }
}

.evidence-image-state {
  padding: 8px;
  font-size: 11px;
  line-height: 1.5;
}

.evidence-image-page {
  position: absolute;
  right: 6px;
  bottom: 6px;
  padding: 2px 6px;
  border-radius: 999px;
  background: rgb(15 23 42 / 72%);
  color: #fff;
  font-size: 10px;
  line-height: 16px;
}

.evidence-preview-overlay {
  position: fixed;
  z-index: 3000;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 32px;
  background: rgb(8 15 28 / 76%);
  backdrop-filter: blur(4px);
}

.evidence-preview-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-width: min(1100px, 92vw);
  max-height: 92vh;
  margin: 0;
  padding: 12px;
  border-radius: 14px;
  background: var(--bg-card);
  box-shadow: 0 24px 80px rgb(0 0 0 / 35%);

  img {
    display: block;
    max-width: 100%;
    max-height: calc(92vh - 92px);
    margin: 0 auto;
    border-radius: 8px;
    object-fit: contain;
  }

  figcaption {
    display: flex;
    justify-content: space-between;
    gap: 16px;
    padding: 0 4px 2px;
    color: var(--text-secondary);
    font-size: 13px;
  }
}

.evidence-preview-close {
  position: absolute;
  z-index: 1;
  top: 18px;
  right: 18px;
  width: 32px;
  height: 32px;
  border: 0;
  border-radius: 50%;
  background: rgb(15 23 42 / 72%);
  color: #fff;
  font-size: 22px;
  line-height: 30px;
  cursor: pointer;
}

@media (max-width: 640px) {
  .evidence-preview-overlay {
    padding: 14px;
  }

  .evidence-images-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
