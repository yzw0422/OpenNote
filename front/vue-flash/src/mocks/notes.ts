/** 笔记 mock：后端未就绪时用 localStorage 提供完整笔记预览，切换 false 即走真实接口 */
import type {
  Note,
  NoteAutocompleteData,
  NoteCreatePayload,
  NoteListData,
  NoteStatsData,
  NoteTemplate,
  NoteTemplatePayload,
  NoteUpdatePayload,
  RelatedNote,
} from '@/types'

export const MOCK_NOTES_ENABLED = false
/** 笔记 AI 内联补全单独走真实后端，其他笔记接口继续使用 Mock。 */
export const MOCK_NOTE_AUTOCOMPLETE_ENABLED = false

const STORAGE_KEY = 'mock-notes'
const USER_ID = 'mock-user'

interface MockListParams {
  page?: number
  page_size?: number
  category?: string
  sort_by?: 'updated_at' | 'created_at' | 'title'
}

let cache: Note[] | null = null

function nowIso() {
  return new Date().toISOString()
}

function createId() {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `note-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

function delay(ms = 150) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function seedNotes(): Note[] {
  const now = Date.now()
  const day = 24 * 60 * 60 * 1000
  const items = [
    {
      title: 'RAG 技术要点整理',
      category: 'project',
      tags: ['RAG', '大模型', '检索'],
      content:
        '# RAG 技术要点\n\nRAG（检索增强生成）把信息检索与大模型生成结合，先根据问题检索相关资料，再让模型基于这些资料作答。\n\n## 关键流程\n\n1. 文档解析与切片\n2. 向量化与入库\n3. 查询改写与混合检索\n4. 重排序与证据融合',
    },
    {
      title: 'React Hooks 核心原理',
      category: 'study',
      tags: ['React', '前端', 'Hooks'],
      content:
        '# React Hooks\n\n`useState` 用于在函数组件中管理状态，`useEffect` 用于处理副作用。\n\n```ts\nconst [count, setCount] = useState(0)\n```',
    },
    {
      title: '数据库索引与查询优化',
      category: 'study',
      tags: ['数据库', 'MySQL', '性能'],
      content:
        '# 数据库索引\n\nB+ 树索引是关系型数据库中最常用的索引结构。合理使用索引可以大幅提升查询性能，但过多的索引会拖慢写入速度。',
    },
    {
      title: '本周工作计划',
      category: 'work',
      tags: ['计划', '待办'],
      content: '完成笔记模块联调、编写知识图谱接口文档、修复检索排序 bug、周会同步进度。',
    },
    {
      title: 'TCP 三次握手与四次挥手',
      category: 'study',
      tags: ['网络', 'TCP/IP'],
      content:
        '# TCP\n\n建立连接需要三次握手，确保双方都具备收发能力。断开连接则需要四次挥手，因为 TCP 连接是全双工的。',
    },
    {
      title: 'Transformer 架构笔记',
      category: 'project',
      tags: ['Transformer', '注意力机制'],
      content:
        '# Transformer\n\nTransformer 抛弃了循环结构，完全基于注意力机制建模序列，是现代大模型的基石。',
    },
    {
      title: '读书笔记：《深度工作》',
      category: 'other',
      tags: ['读书', '效率'],
      content:
        '深度工作是指在无干扰状态下专注进行职业活动，使认知能力达到极限，能创造新价值且难以复制。',
    },
    {
      title: '产品需求评审记录',
      category: 'work',
      tags: ['产品', '评审'],
      content: '本期优先实现知识库上传、AI 对话与笔记管理三个模块，问答结果需给出引用来源。',
    },
  ]

  return items.map((item, index) => {
    const createdAt = new Date(now - (index + 1) * day).toISOString()
    return {
      id: createId(),
      user_id: USER_ID,
      title: item.title,
      content: item.content,
      tags: item.tags,
      category: item.category,
      is_pinned: index === 0,
      created_at: createdAt,
      updated_at: createdAt,
    }
  })
}

function loadNotes(): Note[] {
  if (cache) return cache
  const raw = localStorage.getItem(STORAGE_KEY)
  if (raw) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) {
        cache = parsed
        return cache
      }
    } catch {
      // 数据损坏时重新生成
    }
  }
  cache = seedNotes()
  saveNotes()
  return cache
}

function saveNotes() {
  if (cache) localStorage.setItem(STORAGE_KEY, JSON.stringify(cache))
}

function sortedNotes(list: Note[], sortBy: MockListParams['sort_by'] = 'updated_at') {
  const sorted = [...list]
  if (sortBy === 'title') {
    sorted.sort((a, b) => a.title.localeCompare(b.title))
  } else if (sortBy === 'created_at') {
    sorted.sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''))
  } else {
    sorted.sort((a, b) => (b.updated_at ?? '').localeCompare(a.updated_at ?? ''))
  }
  return sorted
}

export async function mockNoteList(params: MockListParams = {}): Promise<NoteListData> {
  await delay()
  const page = params.page ?? 1
  const pageSize = params.page_size ?? 10
  let list = loadNotes()
  if (params.category) {
    list = list.filter((note) => (note.category ?? '') === params.category)
  }
  const sorted = sortedNotes(list, params.sort_by)
  return {
    notes: sorted.slice((page - 1) * pageSize, page * pageSize),
    total: sorted.length,
  }
}

export async function mockNoteSearch(q: string): Promise<Note[]> {
  await delay(250)
  const keyword = q.trim().toLowerCase()
  if (!keyword) return []
  return loadNotes().filter(
    (note) =>
      note.title.toLowerCase().includes(keyword) ||
      note.content.toLowerCase().includes(keyword) ||
      (note.tags ?? []).some((tag) => tag.toLowerCase().includes(keyword)),
  )
}

export async function mockNoteStats(): Promise<NoteStatsData> {
  await delay(100)
  const list = loadNotes()
  const map = new Map<string, number>()
  list.forEach((note) => {
    const key = note.category ?? ''
    map.set(key, (map.get(key) ?? 0) + 1)
  })
  const categories = [...map.entries()].map(([category, count]) => ({ category, count }))
  return {
    total: list.length,
    categories,
    uncategorized: map.get('') ?? 0,
  }
}

export async function mockNoteCreate(payload: NoteCreatePayload): Promise<Note> {
  await delay()
  const now = nowIso()
  const note: Note = {
    id: createId(),
    user_id: USER_ID,
    title: payload.title,
    content: payload.content,
    tags: payload.tags ?? [],
    category: payload.category ?? '',
    is_pinned: false,
    created_at: now,
    updated_at: now,
  }
  const list = loadNotes()
  list.unshift(note)
  saveNotes()
  return note
}

export async function mockNoteGet(id: string): Promise<Note | null> {
  await delay(100)
  return loadNotes().find((note) => note.id === id) ?? null
}

export async function mockNoteUpdate(id: string, payload: NoteUpdatePayload): Promise<Note | null> {
  await delay()
  const note = loadNotes().find((item) => item.id === id)
  if (!note) return null
  if (payload.title !== undefined) note.title = payload.title
  if (payload.content !== undefined) note.content = payload.content
  if (payload.category !== undefined) note.category = payload.category
  if (payload.tags !== undefined) note.tags = payload.tags
  if (payload.is_pinned !== undefined) note.is_pinned = payload.is_pinned
  note.updated_at = nowIso()
  saveNotes()
  return { ...note }
}

export async function mockNoteDelete(id: string): Promise<null> {
  await delay()
  cache = loadNotes().filter((note) => note.id !== id)
  saveNotes()
  return null
}

export async function mockNoteTogglePin(id: string): Promise<Note | null> {
  const note = loadNotes().find((item) => item.id === id)
  if (!note) return null
  return mockNoteUpdate(id, { is_pinned: !note.is_pinned })
}

export async function mockNoteBatchDelete(ids: string[]): Promise<null> {
  await delay()
  cache = loadNotes().filter((note) => !ids.includes(note.id))
  saveNotes()
  return null
}

export async function mockNoteBatchCategory(ids: string[], category: string): Promise<null> {
  await delay()
  loadNotes()
    .filter((note) => ids.includes(note.id))
    .forEach((note) => {
      note.category = category
      note.updated_at = nowIso()
    })
  saveNotes()
  return null
}

export async function mockNoteBatchPin(ids: string[], isPinned: boolean): Promise<null> {
  await delay()
  loadNotes()
    .filter((note) => ids.includes(note.id))
    .forEach((note) => {
      note.is_pinned = isPinned
      note.updated_at = nowIso()
    })
  saveNotes()
  return null
}

export async function mockNoteBatchDownload(ids: string[]): Promise<Blob> {
  await delay()
  const list = loadNotes().filter((note) => ids.includes(note.id))
  const content = list.map((note) => `# ${note.title}\n\n${note.content}\n`).join('\n---\n\n')
  return new Blob([content], { type: 'application/zip' })
}

export async function mockNoteDeleteCategory(category: string): Promise<{ deleted_count: number }> {
  await delay()
  const before = loadNotes().length
  cache = loadNotes().filter((note) => (note.category ?? '') !== category)
  saveNotes()
  return { deleted_count: before - loadNotes().length }
}

export async function mockNoteDownload(id: string): Promise<Blob> {
  await delay(100)
  const note = loadNotes().find((item) => item.id === id)
  const markdown = note ? `# ${note.title}\n\n${note.content}` : ''
  return new Blob([markdown], { type: 'text/markdown;charset=utf-8' })
}

export async function mockNoteRelated(id: string): Promise<RelatedNote[]> {
  await delay(200)
  return loadNotes()
    .filter((note) => note.id !== id)
    .slice(0, 3)
    .map((note) => ({
      id: note.id,
      title: note.title,
      content_preview: note.content.slice(0, 120),
      content: note.content,
      similarity: 0.82,
      source: 'note',
    }))
}

export async function mockNoteAutocomplete(context: string): Promise<NoteAutocompleteData> {
  await delay(300)
  if (!context.trim()) return { completion: '' }
  return {
    completion: '这是 AI 根据上文生成的补全示例，实际接口会返回更贴合上下文的内容。',
  }
}

/* ============ 笔记模板 mock ============ */

export const MOCK_NOTE_TEMPLATES_ENABLED = false

const TEMPLATE_STORAGE_KEY = 'mock-note-templates'

let templateCache: NoteTemplate[] | null = null

function seedTemplates(): NoteTemplate[] {
  const now = nowIso()
  const items = [
    {
      name: '空白笔记',
      icon: 'FileText',
      category: '',
      title: '',
      tags: [],
      content: '',
    },
    {
      name: '会议纪要',
      icon: 'Users',
      category: 'work',
      title: '会议纪要',
      tags: ['会议', '待办'],
      content: '## 会议主题\n\n## 参会人员\n\n## 讨论要点\n\n- \n\n## 待办事项\n\n- [ ] ',
    },
    {
      name: '读书笔记',
      icon: 'BookOpen',
      category: 'study',
      title: '读书笔记',
      tags: ['读书'],
      content: '## 书名\n\n## 核心观点\n\n## 金句摘录\n\n## 个人思考',
    },
    {
      name: '项目计划',
      icon: 'ListTodo',
      category: 'project',
      title: '项目计划',
      tags: ['项目', '计划'],
      content: '## 目标\n\n## 里程碑\n\n- [ ] \n\n## 风险与依赖\n\n## 验收标准',
    },
  ]
  return items.map((item, index) => ({
    id: createId(),
    user_id: USER_ID,
    name: item.name,
    icon: item.icon,
    category: item.category,
    title: item.title,
    content: item.content,
    tags: item.tags,
    is_default: true,
    sort_order: index,
    created_at: now,
    updated_at: now,
  }))
}

function loadTemplates(): NoteTemplate[] {
  if (templateCache) return templateCache
  const raw = localStorage.getItem(TEMPLATE_STORAGE_KEY)
  if (raw) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) {
        templateCache = parsed
        return templateCache
      }
    } catch {
      // 数据损坏时重新生成
    }
  }
  templateCache = seedTemplates()
  saveTemplates()
  return templateCache
}

function saveTemplates() {
  if (templateCache) localStorage.setItem(TEMPLATE_STORAGE_KEY, JSON.stringify(templateCache))
}

export async function mockTemplateList(): Promise<NoteTemplate[]> {
  await delay(100)
  return [...loadTemplates()].sort((a, b) => a.sort_order - b.sort_order)
}

export async function mockTemplateCreate(payload: NoteTemplatePayload): Promise<NoteTemplate> {
  await delay()
  const list = loadTemplates()
  const now = nowIso()
  const template: NoteTemplate = {
    id: createId(),
    user_id: USER_ID,
    name: payload.name ?? '新模板',
    icon: payload.icon ?? 'FileText',
    category: payload.category ?? '',
    title: payload.title ?? '',
    content: payload.content ?? '',
    tags: payload.tags ?? [],
    is_default: false,
    sort_order: list.length,
    created_at: now,
    updated_at: now,
  }
  list.push(template)
  saveTemplates()
  return template
}

export async function mockTemplateUpdate(
  id: string,
  payload: NoteTemplatePayload,
): Promise<NoteTemplate | null> {
  await delay()
  const template = loadTemplates().find((item) => item.id === id)
  if (!template || template.is_default) return null
  Object.assign(template, payload, { updated_at: nowIso() })
  saveTemplates()
  return { ...template }
}

export async function mockTemplateDelete(id: string): Promise<null> {
  await delay()
  const target = loadTemplates().find((item) => item.id === id)
  if (!target || target.is_default) return null
  templateCache = loadTemplates().filter((item) => item.id !== id)
  saveTemplates()
  return null
}

export async function mockTemplateReorder(ids: string[]): Promise<null> {
  await delay()
  const list = loadTemplates()
  ids.forEach((id, index) => {
    const template = list.find((item) => item.id === id)
    if (template) template.sort_order = index
  })
  saveTemplates()
  return null
}
