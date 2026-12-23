export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

/** 知识库文档（列表项） */
export interface KnowledgeDocument {
  id: string
  user_id: string
  md5: string
  filename: string
  file_size: number
  file_type: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  chunk_count: number
  created_at: string | null
  error_message?: string | null
}

/** 知识库文档分块 */
export interface KnowledgeChunk {
  chunk_id: string
  index: number
  content: string
  page: number
  images: string[]
}

/** 知识库文档详情 */
export interface KnowledgeDocumentDetail {
  id: string
  user_id: string
  md5: string
  filename: string
  chunk_count: number
  content: string
  images: string[]
  created_at: string | null
  chunks: KnowledgeChunk[]
}

/** 知识库列表接口返回数据 */
export interface KnowledgeListData {
  documents: KnowledgeDocument[]
  total_count: number
}

/** MD5 去重记录 */
export interface KnowledgeMd5Record {
  filename: string | null
  md5: string
  original_filename: string | null
  upload_time: string | null
}

/** MD5 去重记录列表 */
export interface KnowledgeMd5ListData {
  records: KnowledgeMd5Record[]
  total_count: number
}

/** 每日回顾列表项 */
export interface ReviewItem {
  review_id: string
  note_id: string
  title: string
  content_preview: string
  tags: string[]
  category: string
  review_count: number
  last_review_at: string | null
  interval_days: number
}

/** 每日回顾选择题 */
export interface ReviewQuestion {
  question: string
  choices: string[]
  answer: string
}

/** 每日回顾列表接口返回数据 */
export interface ReviewListData {
  reviews: ReviewItem[]
  total_count: number
}

/** AI 会话摘要（会话管理列表项） */
export interface ChatSessionSummary {
  id: string
  title: string
  pending_run_id: string | null
  created_at: string | null
  updated_at: string | null
}

/** AI 会话详情，history 为后端配对好的 [用户消息, 助手消息] */
export interface ChatSessionDetail {
  session_id: string
  pending_run_id: string | null
  history: [string, string][]
  timelines?: ChatTimelineEvent[][]
}

/** 前置检索模式：按需由 Agent 决定，或在回答前强制运行 Agentic RAG */
export type PreRetrievalMode = 'on_demand' | 'pre_retrieval'

/** 助手消息中持久化的思考、工具和回答事件时间线 */
export interface ChatTimelineEvent {
  type: 'thinking' | 'response'
  seq?: number
  stage?: string
  content?: string
  details?: Record<string, unknown>
}

/** 检索证据关联的知识库图片；url 需要携带 JWT 获取二进制内容 */
export interface ChatEvidenceImage {
  url: string
  document?: string
  page?: number | null
}

/** 会话待审批中断信息 */
export interface ChatPendingInfo {
  run_id: string
  payload?: Record<string, unknown>
  query?: string
  checkpoint_id?: string
  active?: boolean
}

/** AI 流式事件 */
export type ChatSSEEvent =
  | { type: 'thinking'; stage?: string; content?: string; details?: Record<string, unknown> }
  | { type: 'response'; content: string; session_id?: string }
  | {
      type: 'interrupt'
      run_id: string
      payload?: Record<string, unknown>
      session_id?: string
    }
  | { type: 'error'; content: string; session_id?: string }
  | { type: 'done'; session_id?: string }

/** 知识库上传 SSE 事件 */
export interface KnowledgeSSEMessage {
  event_type:
    'start' | 'processing' | 'slicing_completed' | 'writing' | 'completed' | 'error' | 'finish'
  filename?: string
  progress?: number
  current?: number
  total?: number
  total_files?: number
  file_index?: number
  step?: string
  chunk_count?: number
  success_count?: number
  failed_count?: number
  message?: string
  md5?: string
  knowledge_id?: string
  status?: string
  error_message?: string
}

/** 笔记 */
export interface Note {
  id: string
  user_id: string
  title: string
  content: string
  tags: string[] | null
  category: string | null
  is_pinned: boolean
  created_at: string | null
  updated_at: string | null
}

/** 笔记列表 */
export interface NoteListData {
  notes: Note[]
  total: number
}

/** 笔记搜索结果 */
export interface NoteSearchData {
  notes: Note[]
  total_count: number
}

/** 笔记分类统计项 */
export interface NoteCategoryStat {
  category: string
  count: number
}

/** 笔记统计 */
export interface NoteStatsData {
  total: number
  categories: NoteCategoryStat[]
  uncategorized: number
}

/** 新建笔记 */
export interface NoteCreatePayload {
  title: string
  content: string
  category?: string | null
  tags?: string[] | null
}

/** 更新笔记 */
export interface NoteUpdatePayload {
  title?: string
  content?: string
  category?: string
  tags?: string[]
  is_pinned?: boolean
}

/** 关联笔记/知识库片段 */
export interface RelatedNote {
  id: string
  title: string
  content_preview: string
  content?: string
  similarity: number
  source: 'note' | 'knowledge_base' | string
}

/** AI 补全结果 */
export interface NoteAutocompleteData {
  completion: string
}

/** 分类管理项 */
export interface CategoryItem {
  key: string
  label: string
  count: number
}

/** 笔记模板 */
export interface NoteTemplate {
  id: string
  user_id: string
  name: string
  icon: string
  category: string
  title: string
  content: string
  tags: string[] | null
  is_default: boolean
  sort_order: number
  created_at: string | null
  updated_at: string | null
}

/** 模板创建/更新请求 */
export interface NoteTemplatePayload {
  name?: string
  icon?: string
  category?: string
  title?: string
  content?: string
  tags?: string[]
}
