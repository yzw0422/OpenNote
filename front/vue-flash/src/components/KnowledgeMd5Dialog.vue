<!-- MD5 去重记录管理弹窗：查看、单条删除、清空 -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { knowledgeApi } from '@/api/knowledge'
import ConfirmDialog from './ConfirmDialog.vue'
import type { KnowledgeMd5Record } from '@/types'

const props = defineProps<{
  /** 是否显示弹窗 */
  open: boolean
}>()

const emit = defineEmits<{
  (e: 'update:open', value: boolean): void
  (e: 'changed', deleteDocuments: boolean): void
  (e: 'notify', message: string, type: 'success' | 'error'): void
}>()

const { t } = useI18n()
const records = ref<KnowledgeMd5Record[]>([])
const loading = ref(false)
const failed = ref(false)
/** 删除记录时是否同时删除知识库文档 */
const deleteDocuments = ref(true)
const deleteTarget = ref<KnowledgeMd5Record | null>(null)
const showClear = ref(false)

async function loadRecords() {
  loading.value = true
  failed.value = false
  try {
    const data = await knowledgeApi.md5List()
    records.value = data.records
  } catch {
    failed.value = true
    emit('notify', t('knowledge.md5LoadFailed'), 'error')
  } finally {
    loading.value = false
  }
}

watch(
  () => props.open,
  (open) => {
    if (open) void loadRecords()
  },
)

function close() {
  emit('update:open', false)
}

async function confirmDelete() {
  const target = deleteTarget.value
  if (!target) return
  const withDocs = deleteDocuments.value
  try {
    await knowledgeApi.deleteMd5(target.md5, withDocs)
    emit('notify', t('knowledge.md5Deleted'), 'success')
    emit('changed', withDocs)
    await loadRecords()
  } catch {
    emit('notify', t('knowledge.md5DeleteFailed'), 'error')
  }
}

async function confirmClear() {
  const withDocs = deleteDocuments.value
  try {
    await knowledgeApi.clearMd5(withDocs)
    emit('notify', t('knowledge.md5Cleared'), 'success')
    emit('changed', withDocs)
    await loadRecords()
  } catch {
    emit('notify', t('knowledge.md5ClearFailed'), 'error')
  }
}

/** 格式化后端时间，空值返回空串 */
function formatTime(value: string | null) {
  if (!value) return ''
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** 优先展示文件名，其次原始文件名，最后退回 md5 */
function recordName(record: KnowledgeMd5Record) {
  return record.filename || record.original_filename || record.md5
}
</script>

<template>
  <Teleport to="body">
    <Transition name="md5-dialog">
      <div v-if="open" class="overlay" @click.self="close">
        <div class="panel" role="dialog" aria-modal="true">
          <header class="panel-head">
            <div>
              <h2 class="panel-title">{{ t('knowledge.md5Title') }}</h2>
              <p class="panel-hint">{{ t('knowledge.md5Hint') }}</p>
            </div>
            <button type="button" class="close" :aria-label="t('knowledge.close')" @click="close">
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

          <div class="toolbar">
            <label class="with-docs">
              <input v-model="deleteDocuments" type="checkbox" />
              <span>{{ t('knowledge.md5DeleteWithDocs') }}</span>
            </label>
            <button
              v-if="records.length"
              type="button"
              class="danger-btn"
              @click="showClear = true"
            >
              {{ t('knowledge.md5ClearRecords') }}
            </button>
          </div>

          <div class="panel-body">
            <div v-if="loading" class="state">{{ t('knowledge.loading') }}</div>
            <div v-else-if="failed" class="state error">{{ t('knowledge.md5LoadFailed') }}</div>
            <div v-else-if="!records.length" class="state">{{ t('knowledge.md5Empty') }}</div>
            <ul v-else class="record-list">
              <li v-for="record in records" :key="record.md5" class="record">
                <div class="record-main">
                  <span class="record-name" :title="recordName(record)">
                    {{ recordName(record) }}
                  </span>
                  <span class="record-md5" :title="record.md5">{{ record.md5 }}</span>
                </div>
                <div class="record-meta">
                  <span v-if="record.upload_time">{{ formatTime(record.upload_time) }}</span>
                  <button
                    type="button"
                    class="delete-btn"
                    :aria-label="t('knowledge.md5DeleteRecord')"
                    @click="deleteTarget = record"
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
              </li>
            </ul>
          </div>

          <footer class="panel-foot">
            {{ t('knowledge.md5Count', { n: records.length }) }}
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>

  <ConfirmDialog
    :open="!!deleteTarget"
    :title="t('knowledge.confirm')"
    :message="t('knowledge.md5DeleteConfirm')"
    :confirm-text="t('knowledge.delete')"
    :cancel-text="t('knowledge.cancel')"
    danger
    @update:open="deleteTarget = null"
    @confirm="confirmDelete"
  />
  <ConfirmDialog
    :open="showClear"
    :title="t('knowledge.md5ClearRecords')"
    :message="t('knowledge.md5ClearConfirm')"
    :confirm-text="t('knowledge.md5ClearRecords')"
    :cancel-text="t('knowledge.cancel')"
    danger
    @update:open="showClear = false"
    @confirm="confirmClear"
  />
</template>

<style scoped lang="scss">
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background-color: rgba(0, 0, 0, 0.4);
}

.panel {
  display: flex;
  flex-direction: column;
  width: 560px;
  max-width: 100%;
  max-height: calc(100vh - 48px);
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-card);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.16);
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 24px;
  border-bottom: 1px solid var(--border-color);

  .panel-title {
    margin: 0;
    font-family: 'Noto Sans SC';
    font-size: 17px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .panel-hint {
    margin: 6px 0 0;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    line-height: 18px;
    color: var(--text-muted);
  }

  .close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 30px;
    height: 30px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 24px;
  border-bottom: 1px solid var(--border-color);

  .with-docs {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-secondary);
    cursor: pointer;

    input {
      accent-color: var(--accent);
    }
  }

  .danger-btn {
    padding: 6px 14px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: transparent;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--danger);
    cursor: pointer;

    &:hover {
      background-color: var(--bg-hover);
    }
  }
}

.panel-body {
  flex: 1;
  overflow-y: auto;
  padding: 12px 24px;

  .state {
    padding: 48px 0;
    text-align: center;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-muted);

    &.error {
      color: var(--danger);
    }
  }
}

.record-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.record {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: var(--bg-soft);

  .record-main {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .record-name {
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-primary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .record-md5 {
    font-family: monospace;
    font-size: 11px;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .record-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-shrink: 0;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
  }

  .delete-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover {
      color: var(--danger);
      background-color: var(--bg-hover);
    }
  }
}

.panel-foot {
  padding: 12px 24px;
  border-top: 1px solid var(--border-color);
  font-family: 'Noto Sans SC';
  font-size: 12px;
  color: var(--text-muted);
  text-align: right;
}

.md5-dialog-enter-active,
.md5-dialog-leave-active {
  transition: opacity 0.2s ease;
}

.md5-dialog-enter-from,
.md5-dialog-leave-to {
  opacity: 0;
}
</style>
