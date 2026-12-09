<!-- 图谱右侧详情面板：实体 / 笔记 / 文档 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { graphApi } from '@/api/graph'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import type { EntityNoteLink, EntityType, GraphEntity, GraphView } from '@/types/graph'

const props = defineProps<{
  nodeId: string
  nodeType: 'entity' | 'note' | 'doc'
  nodeLabel?: string
  types: EntityType[]
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'changed'): void
}>()

const { t } = useI18n()
const router = useRouter()

const entity = ref<GraphEntity | null>(null)
const links = ref<EntityNoteLink[]>([])
const docView = ref<GraphView | null>(null)
const loading = ref(false)
const error = ref(false)
const confirmDelete = ref(false)
const reExtracting = ref(false)
const actionMessage = ref('')

const entityType = computed(() => props.types.find((item) => item.id === entity.value?.type_id))

const docEntities = computed(() =>
  (docView.value?.nodes ?? []).filter((node) => node.node_type === 'entity'),
)

watch(
  () => [props.nodeId, props.nodeType] as const,
  async ([id, type]) => {
    loading.value = true
    error.value = false
    entity.value = null
    links.value = []
    docView.value = null
    actionMessage.value = ''
    try {
      if (type === 'entity') {
        const [detailResult, sourceResult] = await Promise.allSettled([
          graphApi.entity(id),
          graphApi.sources(id),
        ])
        if (detailResult.status === 'fulfilled') {
          entity.value = detailResult.value
        } else {
          error.value = true
        }
        if (sourceResult.status === 'fulfilled') {
          links.value = sourceResult.value ?? []
        } else {
          actionMessage.value = t('graph.sourcesLoadFailed')
        }
      } else if (type === 'doc') {
        docView.value = await graphApi.docRelated(id)
      }
    } catch {
      error.value = true
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

function openNote(noteId: string) {
  void router.push({ name: 'note', params: { id: noteId } })
}

async function reExtractNote() {
  if (reExtracting.value) return
  reExtracting.value = true
  actionMessage.value = ''
  try {
    await graphApi.reExtract(props.nodeId)
    actionMessage.value = t('graph.reExtractStarted')
    emit('changed')
  } catch {
    actionMessage.value = t('graph.reExtractFailed')
  } finally {
    reExtracting.value = false
  }
}

async function deleteEntity() {
  if (!entity.value) return
  try {
    await graphApi.deleteEntity(entity.value.id)
    emit('changed')
    emit('close')
  } catch {
    error.value = true
  }
}
</script>

<template>
  <aside class="detail-panel">
    <header class="panel-head">
      <h2>
        {{
          nodeType === 'entity'
            ? t('graph.entityTitle')
            : nodeType === 'note'
              ? t('graph.noteTitle')
              : t('graph.docTitle')
        }}
      </h2>
      <button type="button" class="close-btn" :aria-label="t('graph.close')" @click="emit('close')">
        ×
      </button>
    </header>

    <div class="panel-body">
      <div v-if="loading" class="state">{{ t('graph.loading') }}</div>
      <div v-else-if="error" class="state error">{{ t('graph.loadFailed') }}</div>

      <template v-else-if="nodeType === 'entity'">
        <template v-if="entity">
          <div class="entity-title">
            <span
              class="type-dot"
              :style="{ backgroundColor: entityType?.color || '#64748b' }"
            ></span>
            <span>{{ entity.display_name || entity.name }}</span>
          </div>
          <p v-if="entityType" class="meta-line">
            {{ t('graph.entityType') }}：{{ entityType.display_name }}
          </p>
          <p class="meta-line">
            {{ t('graph.confidence') }}：{{ (entity.confidence * 100).toFixed(0) }}%
          </p>
          <p v-if="entity.description" class="description">{{ entity.description }}</p>

          <section v-if="entity.aliases.length" class="section">
            <h3>{{ t('graph.aliases') }}</h3>
            <div class="aliases">
              <span v-for="alias in entity.aliases" :key="alias" class="alias">{{ alias }}</span>
            </div>
          </section>

          <section class="section">
            <h3>{{ t('graph.sources') }}</h3>
            <p v-if="!links.length" class="empty-line">{{ t('graph.noSources') }}</p>
            <button
              v-for="link in links"
              :key="`${link.source_type}-${link.note_id}`"
              type="button"
              class="source-item"
              :disabled="link.source_type !== 'note'"
              @click="openNote(link.note_id)"
            >
              <span class="source-name">{{ link.source_name || link.note_id }}</span>
              <span class="source-meta">
                {{ link.source_type === 'note' ? t('graph.noteSource') : t('graph.docSource') }}
                · {{ link.mention_count }}
              </span>
            </button>
          </section>

          <div class="panel-actions">
            <button type="button" class="danger-btn" @click="confirmDelete = true">
              {{ t('graph.deleteEntity') }}
            </button>
          </div>
        </template>
        <div v-else class="state">{{ t('graph.entityNotFound') }}</div>
      </template>

      <template v-else-if="nodeType === 'note'">
        <p class="entity-title">{{ nodeLabel || nodeId }}</p>
        <div class="note-actions">
          <button type="button" class="primary-btn" @click="openNote(nodeId)">
            {{ t('graph.openNote') }}
          </button>
          <button
            type="button"
            class="secondary-btn"
            :disabled="reExtracting"
            @click="reExtractNote"
          >
            {{ reExtracting ? t('graph.reExtracting') : t('graph.reExtract') }}
          </button>
        </div>
        <p v-if="actionMessage" class="action-message">{{ actionMessage }}</p>
      </template>

      <template v-else>
        <p class="entity-title">
          {{ docView?.nodes.find((node) => node.node_type === 'doc')?.label || nodeId }}
        </p>
        <section class="section">
          <h3>{{ t('graph.relatedEntities') }}</h3>
          <p v-if="!docEntities.length" class="empty-line">{{ t('graph.noRelatedEntities') }}</p>
          <div v-for="node in docEntities" :key="node.id" class="doc-entity">
            {{ node.label }}
          </div>
        </section>
      </template>
    </div>

    <ConfirmDialog
      :open="confirmDelete"
      :title="t('graph.deleteEntity')"
      :message="
        t('graph.deleteEntityConfirm', { name: entity?.display_name || entity?.name || '' })
      "
      :confirm-text="t('graph.deleteEntity')"
      :cancel-text="t('graph.cancel')"
      danger
      @update:open="confirmDelete = false"
      @confirm="deleteEntity"
    />
  </aside>
</template>

<style scoped lang="scss">
.detail-panel {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 20;
  display: flex;
  flex-direction: column;
  width: 360px;
  max-width: 90vw;
  border-left: 1px solid var(--border-color);
  background-color: var(--bg-card);
  box-shadow: -8px 0 24px rgba(0, 0, 0, 0.08);
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-color);

  h2 {
    margin: 0;
    font-family: 'Noto Sans SC';
    font-size: 15px;
    font-weight: 500;
    color: var(--text-primary);
  }

  .close-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border: none;
    border-radius: 6px;
    background: transparent;
    font-size: 20px;
    color: var(--text-muted);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }
}

.panel-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px;

  .state {
    padding: 48px 0;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-muted);

    &.error {
      color: var(--danger);
    }
  }
}

.entity-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-family: 'Noto Sans SC';
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
  word-break: break-all;

  .type-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    flex-shrink: 0;
  }
}

.meta-line {
  margin: 8px 0 0;
  font-family: 'Noto Sans SC';
  font-size: 12px;
  color: var(--text-muted);
}

.description {
  margin: 12px 0 0;
  font-family: 'Noto Sans SC';
  font-size: 13px;
  line-height: 20px;
  color: var(--text-secondary);
}

.section {
  margin-top: 18px;

  h3 {
    margin: 0 0 8px;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
  }
}

.aliases {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.alias {
  padding: 2px 8px;
  border-radius: 6px;
  background-color: var(--bg-soft);
  font-family: 'Noto Sans SC';
  font-size: 11px;
  color: var(--text-secondary);
}

.source-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  margin-bottom: 6px;
  padding: 8px 10px;
  border: 1px solid var(--border-color);
  border-radius: 8px;
  background-color: var(--bg-soft);
  text-align: left;
  cursor: pointer;

  &:hover:not(:disabled) {
    border-color: var(--accent);
  }

  &:disabled {
    cursor: default;
  }

  .source-name {
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-primary);
  }

  .source-meta {
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--text-muted);
  }
}

.empty-line {
  margin: 0;
  font-family: 'Noto Sans SC';
  font-size: 12px;
  color: var(--text-muted);
}

.doc-entity {
  padding: 6px 0;
  border-bottom: 1px solid var(--border-color);
  font-family: 'Noto Sans SC';
  font-size: 13px;
  color: var(--text-primary);

  &:last-child {
    border-bottom: none;
  }
}

.panel-actions {
  margin-top: 20px;
}

.note-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.action-message {
  margin: 10px 0 0;
  font-family: 'Noto Sans SC';
  font-size: 12px;
  color: var(--text-muted);
}

.primary-btn,
.secondary-btn,
.danger-btn {
  padding: 8px 14px;
  border-radius: 8px;
  font-family: 'Noto Sans SC';
  font-size: 13px;
  cursor: pointer;
}

.primary-btn {
  border: none;
  background-color: var(--accent);
  color: var(--text-on-accent);
}

.secondary-btn {
  border: 1px solid var(--border-color);
  background-color: transparent;
  color: var(--text-secondary);

  &:hover:not(:disabled) {
    color: var(--text-primary);
    background-color: var(--bg-hover);
  }

  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
}

.danger-btn {
  border: 1px solid var(--border-color);
  background-color: transparent;
  color: var(--danger);

  &:hover {
    background-color: var(--bg-hover);
  }
}
</style>
