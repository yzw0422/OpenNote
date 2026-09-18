import request from '@/utils/request'
import { endpoints } from './endpoints'
import type { KnowledgeDocumentDetail, KnowledgeListData } from '@/types'
import {
  MOCK_KNOWLEDGE_ENABLED,
  mockKnowledgeList,
  mockKnowledgeDetail,
  mockKnowledgeDelete,
  mockKnowledgeCleanAll,
} from '@/mocks/knowledge'

export const knowledgeApi = {
  list: (): Promise<KnowledgeListData> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeList())
    return request.get<KnowledgeListData>(endpoints.knowledgeList)
  },

  detail: (filename: string): Promise<KnowledgeDocumentDetail | null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeDetail(filename))
    return request.get<KnowledgeDocumentDetail>(endpoints.knowledgeDetail, {
      params: { filename },
    })
  },

  deleteByFilename: (filename: string): Promise<null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeDelete(filename))
    return request.delete<null>(endpoints.knowledgeDeleteFilename, {
      params: { filename },
    })
  },

  cleanAll: (): Promise<null> => {
    if (MOCK_KNOWLEDGE_ENABLED) return Promise.resolve(mockKnowledgeCleanAll())
    return request.delete<null>(endpoints.knowledgeClean)
  },
}
