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
  status: string
  chunk_count: number
  created_at: string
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

/** 每日回顾列表项 */
export interface ReviewItem {
  review_id: string
  note_id: string
  title: string
  content_preview: string
  tags: string[]
  category: string
  review_count: number
  last_reviewed_at: string | null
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

/** 知识库上传 SSE 事件 */
export interface KnowledgeSSEMessage {
  event_type: 'processing' | 'completed' | 'error' | 'finish'
  filename?: string
  progress?: number
  current?: number
  total?: number
  message?: string
  md5?: string
  knowledge_id?: string
  status?: string
  error_message?: string
}
