<!-- 新建笔记前的模板选择页：选择模板后进入笔记编辑页，保存后才真正创建 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { noteTemplatesApi } from '@/api/noteTemplates'
import NoteTemplates from '@/components/notes/NoteTemplates.vue'
import ToastMessage from '@/components/ToastMessage.vue'
import type { NoteTemplate } from '@/types'

const { t } = useI18n()
const router = useRouter()

const templates = ref<NoteTemplate[]>([])
const loading = ref(true)
const failed = ref(false)
const showManager = ref(false)
const toast = ref<{ message: string; type: 'success' | 'error' }>({
  message: '',
  type: 'error',
})
let toastTimer: ReturnType<typeof setTimeout> | undefined

function showToast(message: string, type: 'success' | 'error' = 'error') {
  toast.value = { message, type }
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toast.value = { message: '', type }
  }, 3000)
}

function isBlank(template: NoteTemplate) {
  return !template.title.trim() && !template.content.trim() && (template.tags ?? []).length === 0
}

const blankTemplate = computed(() => templates.value.find(isBlank) ?? null)
const otherTemplates = computed(() => templates.value.filter((template) => !isBlank(template)))

async function loadTemplates() {
  loading.value = true
  failed.value = false
  try {
    templates.value = await noteTemplatesApi.list()
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(loadTemplates)

function useTemplate(template: NoteTemplate | null) {
  const query = template ? { template: template.id } : {}
  router.push({ name: 'note', params: { id: 'new' }, query })
}

function categoryLabel(category: string) {
  if (!category) return ''
  const known = ['work', 'study', 'life', 'project', 'other']
  return known.includes(category) ? t(`note.categories.${category}`) : category
}
</script>

<template>
  <div class="picker">
    <header class="picker-head">
      <button type="button" class="back-btn" :aria-label="t('note.back')" @click="router.push({ name: 'notes' })">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M19 12H5M12 19l-7-7 7-7"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </button>
      <div>
        <h1>{{ t('note.templatePickerTitle') }}</h1>
        <p>{{ t('note.templatePickerHint') }}</p>
      </div>
      <button type="button" class="manage-btn" @click="showManager = true">
        {{ t('note.templateManage') }}
      </button>
    </header>

    <div v-if="loading" class="state">{{ t('note.loading') }}</div>
    <div v-else-if="failed" class="state error">{{ t('note.templateLoadFailed') }}</div>
    <div v-else class="template-grid">
      <button type="button" class="template-card blank" @click="useTemplate(blankTemplate)">
        <span class="template-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Zm0 0v5h5"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </span>
        <div class="template-info">
          <span class="template-name">{{ t('note.blankTemplate') }}</span>
          <span class="template-desc">{{ t('note.blankTemplateHint') }}</span>
        </div>
      </button>

      <button
        v-for="template in otherTemplates"
        :key="template.id"
        type="button"
        class="template-card"
        @click="useTemplate(template)"
      >
        <span class="template-icon">{{ template.name.slice(0, 1) }}</span>
        <div class="template-info">
          <div class="template-title-row">
            <span class="template-name">{{ template.name }}</span>
            <span v-if="template.category" class="template-category">
              {{ categoryLabel(template.category) }}
            </span>
          </div>
          <span class="template-desc">
            {{ template.content ? template.content.slice(0, 80) : t('note.noContent') }}
          </span>
        </div>
      </button>
    </div>

    <NoteTemplates
      v-model:open="showManager"
      note-title=""
      note-content=""
      note-category=""
      :note-tags="[]"
      hide-save-current
      @changed="loadTemplates"
      @notify="showToast"
    />

    <ToastMessage :message="toast.message" :type="toast.type" />
  </div>
</template>

<style scoped lang="scss">
.picker {
  width: 900px;
  max-width: calc(100vw - 360px);
  box-sizing: border-box;
  margin-left: 280px;
  margin-top: 32px;
  padding-bottom: 48px;
}

.picker-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 24px;

  .back-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    margin-top: 2px;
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

  h1 {
    margin: 0;
    font-family: 'Noto Serif SC';
    font-size: 22px;
    font-weight: 500;
    color: var(--text-primary);
  }

  p {
    margin: 5px 0 0;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-muted);
  }

  .manage-btn {
    margin-left: auto;
    margin-top: 2px;
    padding: 7px 14px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: transparent;
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }
}

.state {
  padding: 80px 0;
  text-align: center;
  font-family: 'Noto Sans SC';
  font-size: 14px;
  color: var(--text-muted);

  &.error {
    color: var(--danger);
  }
}

.template-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.template-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 18px;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-card);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.2s,
    background-color 0.2s;

  &:hover {
    border-color: var(--accent);
    background-color: var(--bg-soft);
  }

  &.blank {
    border-style: dashed;
  }

  .template-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 42px;
    height: 42px;
    border-radius: 10px;
    background-color: var(--accent-soft);
    font-family: 'Noto Sans SC';
    font-size: 18px;
    color: var(--accent);
  }

  .template-info {
    display: flex;
    flex-direction: column;
    gap: 5px;
    min-width: 0;
  }

  .template-title-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
  }

  .template-name {
    font-family: 'Noto Sans SC';
    font-size: 15px;
    font-weight: 500;
    color: var(--text-primary);
  }

  .template-category {
    padding: 1px 7px;
    border-radius: 6px;
    background-color: var(--bg-hover);
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--text-muted);
  }

  .template-desc {
    font-family: 'Noto Sans SC';
    font-size: 12px;
    line-height: 18px;
    color: var(--text-muted);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
}
</style>
