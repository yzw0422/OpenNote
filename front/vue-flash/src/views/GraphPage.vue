<!-- 知识图谱页面：总览、搜索、类型筛选、节点详情与抽取事件刷新 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { graphApi } from '@/api/graph'
import { knowledgeApi } from '@/api/knowledge'
import GraphCanvas from '@/components/graph/GraphCanvas.vue'
import EntityDetailPanel from '@/components/graph/EntityDetailPanel.vue'
import { useGraphEvents } from '@/composables/useGraphEvents'
import type { EntityType, GraphSearchResult, GraphSSEEvent, GraphView } from '@/types/graph'

const { t } = useI18n()
const router = useRouter()

const GRAPH_LIMIT = 100

const view = ref<GraphView>({ nodes: [], edges: [] })
const types = ref<EntityType[]>([])
const loading = ref(true)
const failed = ref(false)
const errorMessage = ref('')
const activeType = ref('')
const activeDocId = ref('')
const documentOptions = ref<{ id: string; label: string }[]>([])
const fitSignal = ref(0)
const selected = ref<{
  id: string
  nodeType: 'entity' | 'note' | 'doc'
  label: string
} | null>(null)
let graphRequestSeq = 0

const q = ref('')
const searchResults = ref<GraphSearchResult | null>(null)
const searchOpen = ref(false)
const searchBox = ref<HTMLElement | null>(null)
let searchSeq = 0
let searchTimer: ReturnType<typeof setTimeout> | undefined
let reloadTimer: ReturnType<typeof setTimeout> | undefined

const typeColors = computed(() =>
  Object.fromEntries(types.value.map((item) => [item.id, item.color])),
)

const displayedNodes = computed(() => view.value.nodes)
const nodeStats = computed(() => ({
  entities: view.value.nodes.filter((node) => node.node_type === 'entity').length,
  notes: view.value.nodes.filter((node) => node.node_type === 'note').length,
  docs: view.value.nodes.filter((node) => node.node_type === 'doc').length,
  relations: view.value.edges.length,
}))
const visibleEntityTypes = computed(() =>
  types.value.filter((type) => view.value.nodes.some((node) => node.entity_type_id === type.id)),
)

async function loadGraph(silent = false) {
  const requestSeq = ++graphRequestSeq
  if (!silent) loading.value = true
  failed.value = false
  errorMessage.value = ''
  try {
    const [graphView, entityTypes] = await Promise.all([
      activeDocId.value
        ? graphApi.docRelated(activeDocId.value)
        : graphApi.overview({
            types: activeType.value || undefined,
            limit: GRAPH_LIMIT,
          }),
      graphApi.types(),
    ])
    if (requestSeq !== graphRequestSeq) return
    view.value = graphView
    types.value = entityTypes
  } catch (error) {
    if (requestSeq !== graphRequestSeq) return
    failed.value = true
    const detail = (error as { response?: { data?: { detail?: string } } }).response?.data?.detail
    errorMessage.value = detail || (error instanceof Error ? error.message : '')
  } finally {
    if (requestSeq === graphRequestSeq) loading.value = false
  }
}

async function loadDocumentOptions() {
  try {
    const data = await knowledgeApi.list()
    documentOptions.value = data.documents
      .map((doc) => ({ id: doc.id, label: doc.filename }))
      .sort((a, b) => a.label.localeCompare(b.label))
  } catch {
    documentOptions.value = view.value.nodes
      .filter((node) => node.node_type === 'doc')
      .map((node) => ({ id: node.id, label: node.label }))
      .sort((a, b) => a.label.localeCompare(b.label))
  }
}

onMounted(() => {
  void loadGraph()
  void loadDocumentOptions()
  document.addEventListener('mousedown', onDocumentMouseDown)
  document.addEventListener('keydown', onDocumentKeyDown)
})

onBeforeUnmount(() => {
  graphRequestSeq += 1
  clearTimeout(searchTimer)
  clearTimeout(reloadTimer)
  document.removeEventListener('mousedown', onDocumentMouseDown)
  document.removeEventListener('keydown', onDocumentKeyDown)
})

function onDocumentMouseDown(event: MouseEvent) {
  if (!searchOpen.value) return
  const target = event.target as Node | null
  if (target && !searchBox.value?.contains(target)) closeSearch()
}

function onDocumentKeyDown(event: KeyboardEvent) {
  if (event.key === 'Escape' && selected.value) selected.value = null
}

const onGraphEvent = (event: GraphSSEEvent) => {
  if (event.type !== 'extract_done' && event.type !== 'extract_failed') return
  clearTimeout(reloadTimer)
  reloadTimer = setTimeout(() => {
    void loadGraph(true)
    void loadDocumentOptions()
  }, 1500)
}

const { connected } = useGraphEvents(onGraphEvent)

function refresh() {
  fitSignal.value += 1
  void loadGraph()
  void loadDocumentOptions()
}

function onTypeChange() {
  if (activeType.value) activeDocId.value = ''
  selected.value = null
  void loadGraph()
}

function onDocumentChange() {
  if (activeDocId.value) activeType.value = ''
  selected.value = null
  fitSignal.value += 1
  void loadGraph()
}

function selectNode(id: string) {
  const node = view.value.nodes.find((item) => item.id === id)
  if (node) selected.value = { id: node.id, nodeType: node.node_type, label: node.label }
}

function selectSearchEntity(id: string) {
  if (!view.value.nodes.some((node) => node.id === id)) {
    activeDocId.value = ''
    activeType.value = ''
    void loadGraph(true)
  }
  const entity = searchResults.value?.entities.find((item) => item.id === id)
  const node = view.value.nodes.find((item) => item.id === id)
  selected.value = { id, nodeType: 'entity', label: entity?.name || node?.label || id }
  closeSearch()
}

function openSearchNote(id: string) {
  void router.push({ name: 'note', params: { id } })
  closeSearch()
}

function onSearchInput() {
  clearTimeout(searchTimer)
  const seq = ++searchSeq
  const keyword = q.value.trim()
  if (!keyword) {
    searchResults.value = null
    searchOpen.value = false
    return
  }
  searchTimer = setTimeout(async () => {
    try {
      const result = await graphApi.search(keyword)
      if (seq !== searchSeq || q.value.trim() !== keyword) return
      searchResults.value = result
      searchOpen.value = true
    } catch {
      if (seq === searchSeq) searchResults.value = null
    }
  }, 300)
}

function onSearchEnter() {
  const firstEntity = searchResults.value?.entities[0]
  if (firstEntity) {
    selectSearchEntity(firstEntity.id)
    return
  }
  const firstNote = searchResults.value?.notes[0]
  if (firstNote) openSearchNote(firstNote.id)
}

function closeSearch() {
  searchSeq += 1
  q.value = ''
  searchResults.value = null
  searchOpen.value = false
}

function typeLabel(name: string) {
  return name || t('graph.entityTitle')
}
</script>

<template>
  <div class="graph-page">
    <div class="graph-toolbar">
      <span
        class="sse-dot"
        :class="{ online: connected }"
        :title="connected ? t('graph.sseConnected') : t('graph.sseReconnecting')"
      ></span>
      <div ref="searchBox" class="search-box">
        <input
          v-model="q"
          type="text"
          :placeholder="t('graph.searchPlaceholder')"
          @input="onSearchInput"
          @keydown.enter="onSearchEnter"
          @keydown.escape="closeSearch"
        />
        <div v-if="searchOpen && searchResults" class="search-panel">
          <p
            v-if="!searchResults.entities.length && !searchResults.notes.length"
            class="search-empty"
          >
            {{ t('graph.searchNoResult') }}
          </p>
          <template v-if="searchResults.entities.length">
            <p class="search-group">{{ t('graph.entitiesGroup') }}</p>
            <button
              v-for="item in searchResults.entities"
              :key="item.id"
              type="button"
              class="search-item"
              @click="selectSearchEntity(item.id)"
            >
              <span
                class="search-dot"
                :style="{
                  backgroundColor: (item.type_id && typeColors[item.type_id]) || '#64748b',
                }"
              ></span>
              {{ item.name }}
            </button>
          </template>
          <template v-if="searchResults.notes.length">
            <p class="search-group">{{ t('graph.notesGroup') }}</p>
            <button
              v-for="item in searchResults.notes"
              :key="item.id"
              type="button"
              class="search-item"
              @click="openSearchNote(item.id)"
            >
              {{ item.title || item.id }}
            </button>
          </template>
        </div>
      </div>
      <select
        v-model="activeDocId"
        class="type-select document-select"
        :title="t('graph.documentFilter')"
        @change="onDocumentChange"
      >
        <option value="">{{ t('graph.allDocuments') }}</option>
        <option v-for="doc in documentOptions" :key="doc.id" :value="doc.id">
          {{ doc.label }}
        </option>
      </select>
      <select
        v-model="activeType"
        class="type-select"
        :disabled="Boolean(activeDocId)"
        @change="onTypeChange"
      >
        <option value="">{{ t('graph.allTypes') }}</option>
        <option v-for="item in types" :key="item.id" :value="item.id">
          {{ typeLabel(item.display_name) }}
        </option>
      </select>
      <button type="button" class="refresh-btn" @click="refresh">{{ t('graph.refresh') }}</button>
    </div>

    <GraphCanvas
      :view="view"
      :fit-signal="fitSignal"
      :selected-id="selected?.id"
      @select="selectNode"
      @clear="selected = null"
    />

    <div v-if="loading" class="overlay-state">{{ t('graph.loading') }}</div>
    <div v-else-if="failed && !displayedNodes.length" class="overlay-state">
      <p>{{ t('graph.loadFailed') }}</p>
      <p v-if="errorMessage" class="error-detail">{{ errorMessage }}</p>
      <button type="button" class="refresh-btn" @click="loadGraph()">{{ t('graph.retry') }}</button>
    </div>
    <div v-else-if="!displayedNodes.length" class="overlay-state">
      <p>{{ t('graph.emptyMessage') }}</p>
    </div>

    <div
      v-if="displayedNodes.length >= GRAPH_LIMIT && !activeType && !activeDocId"
      class="truncated-hint"
    >
      {{ t('graph.truncatedHint', { count: GRAPH_LIMIT }) }}
    </div>

    <div v-if="!loading && displayedNodes.length" class="graph-stats">
      <span
        ><b>{{ nodeStats.entities }}</b
        >{{ t('graph.statEntities') }}</span
      >
      <span
        ><b>{{ nodeStats.notes }}</b
        >{{ t('graph.statNotes') }}</span
      >
      <span
        ><b>{{ nodeStats.docs }}</b
        >{{ t('graph.statDocs') }}</span
      >
      <span
        ><b>{{ nodeStats.relations }}</b
        >{{ t('graph.statRelations') }}</span
      >
    </div>

    <div v-if="!loading && displayedNodes.length" class="graph-legend">
      <div class="legend-row">
        <span class="legend-title">{{ t('graph.legend') }}</span>
        <span class="legend-item">
          <i class="legend-shape entity"></i>
          {{ t('graph.statEntities') }}
        </span>
        <span class="legend-item">
          <i class="legend-shape note"></i>
          {{ t('graph.statNotes') }}
        </span>
        <span class="legend-item">
          <i class="legend-shape doc"></i>
          {{ t('graph.statDocs') }}
        </span>
        <span class="legend-divider"></span>
        <span class="legend-item">
          <i class="legend-line relation"></i>
          {{ t('graph.relationLegend') }}
        </span>
        <span class="legend-item">
          <i class="legend-line mention"></i>
          {{ t('graph.mentionLegend') }}
        </span>
        <span class="legend-item">
          <i class="legend-line wiki"></i>
          {{ t('graph.wikiLegend') }}
        </span>
      </div>
      <div v-if="visibleEntityTypes.length" class="legend-row type-row">
        <span class="legend-title">{{ t('graph.entityTypeLegend') }}</span>
        <span v-for="type in visibleEntityTypes" :key="type.id" class="legend-item">
          {{ typeLabel(type.display_name) }}
        </span>
      </div>
    </div>

    <div v-if="!loading && displayedNodes.length && !selected" class="interaction-hint">
      {{ t('graph.interactionHint') }}
    </div>

    <EntityDetailPanel
      v-if="selected"
      :key="`${selected.nodeType}:${selected.id}`"
      :node-id="selected.id"
      :node-type="selected.nodeType"
      :node-label="selected.label"
      :types="types"
      @close="selected = null"
      @changed="loadGraph(true)"
    />
  </div>
</template>

<style scoped lang="scss">
.graph-page {
  position: relative;
  height: calc(100vh - 32px);
  margin: 16px 20px 16px 50px;
  overflow: hidden;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-page);
}

.graph-toolbar {
  position: absolute;
  top: 14px;
  left: 14px;
  z-index: 15;
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: calc(100% - 28px);
  padding: 8px 10px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: var(--bg-card);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.08);

  .sse-dot {
    width: 8px;
    height: 8px;
    flex-shrink: 0;
    border-radius: 50%;
    background-color: var(--danger);

    &.online {
      background-color: #22c55e;
    }
  }

  .search-box {
    position: relative;

    input {
      width: 220px;
      padding: 7px 10px;
      border: 1px solid var(--border-color);
      border-radius: 7px;
      background-color: var(--bg-soft);
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-primary);
      outline: none;

      &:focus {
        border-color: var(--accent);
      }
    }
  }

  .search-panel {
    position: absolute;
    top: calc(100% + 6px);
    left: 0;
    z-index: 20;
    width: 280px;
    max-height: 360px;
    overflow-y: auto;
    padding: 4px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: var(--bg-card);
    box-shadow: 0 10px 26px rgba(0, 0, 0, 0.12);
  }

  .search-group {
    margin: 6px 8px 3px;
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--text-muted);
  }

  .search-empty {
    margin: 0;
    padding: 14px 10px;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }

  .search-item {
    display: flex;
    align-items: center;
    gap: 7px;
    width: 100%;
    padding: 6px 8px;
    border: none;
    border-radius: 6px;
    background: transparent;
    text-align: left;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-primary);
    cursor: pointer;

    &:hover {
      background-color: var(--bg-hover);
    }
  }

  .search-dot {
    width: 7px;
    height: 7px;
    flex-shrink: 0;
    border-radius: 50%;
  }

  .type-select {
    max-width: 190px;
    padding: 7px 9px;
    border: 1px solid var(--border-color);
    border-radius: 7px;
    background-color: var(--bg-soft);
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-primary);
    outline: none;

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
  }

  .document-select {
    width: 180px;
    text-overflow: ellipsis;
  }

  .refresh-btn {
    padding: 7px 12px;
    border: none;
    border-radius: 7px;
    background-color: var(--accent);
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-on-accent);
    cursor: pointer;

    &:hover {
      background-color: var(--accent-strong);
    }
  }
}

.overlay-state {
  position: absolute;
  inset: 0;
  z-index: 10;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  background-color: color-mix(in srgb, var(--bg-page) 75%, transparent);
  font-family: 'Noto Sans SC';
  font-size: 13px;
  color: var(--text-muted);
  pointer-events: none;

  button {
    pointer-events: auto;
  }

  .error-detail {
    max-width: min(520px, calc(100% - 40px));
    color: var(--danger);
    text-align: center;
    word-break: break-word;
  }
}

.truncated-hint {
  position: absolute;
  right: 14px;
  top: 64px;
  z-index: 15;
  padding: 5px 9px;
  border-radius: 7px;
  background-color: var(--bg-card);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  font-family: 'Noto Sans SC';
  font-size: 11px;
  color: var(--text-muted);
}

.graph-stats {
  position: absolute;
  top: 14px;
  right: 14px;
  z-index: 15;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 8px 12px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: color-mix(in srgb, var(--bg-card) 92%, transparent);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(8px);
  font-family: 'Noto Sans SC';
  font-size: 11px;
  color: var(--text-muted);

  span {
    display: inline-flex;
    align-items: baseline;
    gap: 4px;
  }

  b {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
  }
}

.graph-legend {
  position: absolute;
  left: 14px;
  bottom: 14px;
  z-index: 15;
  display: flex;
  flex-direction: column;
  gap: 7px;
  max-width: min(760px, calc(100% - 28px));
  padding: 8px 11px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: color-mix(in srgb, var(--bg-card) 92%, transparent);
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06);
  backdrop-filter: blur(8px);
  font-family: 'Noto Sans SC';
  font-size: 11px;
  color: var(--text-muted);
}

.legend-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;

  &.type-row {
    padding-top: 6px;
    border-top: 1px solid var(--border-color);
  }
}

.legend-title {
  font-weight: 600;
  color: var(--text-secondary);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}

.legend-shape {
  display: inline-block;
  width: 9px;
  height: 9px;

  &.entity {
    border-radius: 50%;
    background-color: var(--accent-bright);
  }

  &.note {
    border-radius: 2px;
    background-color: #3b82f6;
  }

  &.doc {
    width: 8px;
    height: 8px;
    background-color: #8b5cf6;
    transform: rotate(45deg);
  }
}

.legend-line {
  display: inline-block;
  width: 18px;
  height: 0;
  border-top: 2px solid var(--text-muted);

  &.mention {
    border-top-style: dashed;
    border-top-color: #4f9cf9;
  }

  &.wiki {
    border-top-style: dotted;
    border-top-color: #a78bfa;
  }
}

.legend-divider {
  width: 1px;
  height: 14px;
  background-color: var(--border-color);
}

.interaction-hint {
  position: absolute;
  right: 14px;
  bottom: 14px;
  z-index: 14;
  padding: 7px 10px;
  border-radius: 8px;
  background-color: color-mix(in srgb, var(--bg-card) 88%, transparent);
  font-family: 'Noto Sans SC';
  font-size: 11px;
  color: var(--text-muted);
  pointer-events: none;
}

@media (max-width: 980px) {
  .graph-stats {
    display: none;
  }

  .interaction-hint {
    display: none;
  }
}
</style>
