import request from '@/utils/request'
import { endpoints } from './endpoints'
import type {
  KnowledgeChunk,
  KnowledgeDocumentDetail,
  KnowledgeListData,
  KnowledgeMd5ListData,
  KnowledgeMd5Record,
} from '@/types'
import {
  MOCK_KNOWLEDGE_ENABLED,
  mockKnowledgeList,
  mockKnowledgeDetail,
  mockKnowledgeDelete,
  mockKnowledgeCleanAll,
  mockKnowledgeImage,
  mockKnowledgeMd5List,
  mockKnowledgeMd5Detail,
  mockKnowledgeDeleteMd5,
  mockKnowledgeClearMd5,
} from '@/mocks/knowledge'

interface RawKnowledgeChunk extends Omit<KnowledgeChunk, 'content' | 'page' | 'images'> {
  content?: string
  content_type?: string
  page?: number | null
  images?: string[]
}

interface RawKnowledgeDocumentDetail
  extends Omit<KnowledgeDocumentDetail, 'content' | 'images' | 'chunks'> {
  content?: string
  context?: string
  images?: string[]
  chunks?: RawKnowledgeChunk[]
}

/** 后端详情用 context/content_type，这里统一成页面使用的 content */
function normalizeDetail(raw: RawKnowledgeDocumentDetail): KnowledgeDocumentDetail {
  return {
    id: raw.id,
    user_id: raw.user_id,
    md5: raw.md5,
    filename: raw.filename,
    chunk_count: raw.chunk_count,
    created_at: raw.created_at ?? null,
    images: raw.images ?? [],
    content: raw.content ?? raw.context ?? '',
    chunks: (raw.chunks ?? []).map((chunk) => ({
      chunk_id: chunk.chunk_id,
      index: chunk.index,
      content: chunk.content ?? chunk.content_type ?? '',
      page: chunk.page ?? 0,
      images: chunk.images ?? [],
    })),
  }
}

export const knowledgeApi = {
  list: (): Promise<KnowledgeListData> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeList())
    return request.get<KnowledgeListData>(endpoints.knowledgeList, {
      headers: { 'Cache-Control': 'no-cache', Pragma: 'no-cache' },
    })
  },

  detail: async (filename: string): Promise<KnowledgeDocumentDetail | null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return mockKnowledgeDetail(filename)
    const raw = await request.get<RawKnowledgeDocumentDetail>(endpoints.knowledgeDetail, {
      params: { filename },
    })
    return raw ? normalizeDetail(raw) : null
  },

  image: (url: string): Promise<Blob> => {
    if (MOCK_KNOWLEDGE_ENABLED) return mockKnowledgeImage(url)
    return request.get<Blob>(url, { responseType: 'blob' })
  },

  deleteByFilename: (filename: string): Promise<null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeDelete(filename))
    return request.get<null>(endpoints.knowledgeDeleteFilename, {
      params: { filename },
    })
  },

  cleanAll: (): Promise<null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeCleanAll())
    return request.delete<null>(endpoints.knowledgeClean)
  },

  md5List: (): Promise<KnowledgeMd5ListData> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeMd5List())
    return request.get<KnowledgeMd5ListData>(endpoints.knowledgeMd5List)
  },

  md5Detail: (md5: string): Promise<KnowledgeMd5Record | null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeMd5Detail(md5))
    return request.get<KnowledgeMd5Record>(endpoints.knowledgeMd5Detail(md5))
  },

  deleteMd5: (md5: string, deleteDocuments = true): Promise<null> => {
    if (MOCK_KNOWLEDGE_ENABLED)
      return Promise.resolve(mockKnowledgeDeleteMd5(md5, deleteDocuments))
    return request.post<null>(endpoints.knowledgeMd5Delete(md5), null, {
      params: { delete_documents: deleteDocuments },
    })
  },

  clearMd5: (deleteDocuments = true): Promise<null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeClearMd5(deleteDocuments))
    return request.post<null>(endpoints.knowledgeMd5Clear, null, {
      params: { delete_documents: deleteDocuments },
    })
  },
}
