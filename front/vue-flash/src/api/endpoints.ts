/** 后端接口路径集中管理，baseURL 已包含 /api 前缀 */
export const endpoints = {
  knowledgeList: '/knowledge/list',
  knowledgeDetail: '/knowledge/detail',
  knowledgeDeleteFilename: '/knowledge/delete/filename',
  knowledgeClean: '/knowledge/clean',
  knowledgeUploadStream: '/knowledge/add/multiple/stream',
  knowledgeMd5List: '/knowledge/md5/list',
  knowledgeMd5Clear: '/knowledge/md5/clear',
  knowledgeMd5Delete: (md5: string) => `/knowledge/md5/delete/${md5}`,
  knowledgeMd5Detail: (md5: string) => `/knowledge/md5/${md5}`,

  // 每日回顾
  reviewToday: '/review/today',
  reviewDone: (id: string) => `/review/done/${id}`,
  reviewQuestion: (id: string) => `/review/question/${id}`,

  // 笔记
  noteList: '/note/list',
  noteSearch: '/note/search',
  noteStats: '/note/stats',
  noteCreate: '/note/create',
  noteDetail: (id: string) => `/note/${id}`,
  notePin: (id: string) => `/note/${id}/pin`,
  noteBatchDelete: '/note/batch/delete',
  noteBatchDownload: '/note/batch/download',
  noteBatchCategory: '/note/batch/category',
  noteBatchPin: '/note/batch/pin',
  noteDeleteCategory: (category: string) => `/note/category/${encodeURIComponent(category)}`,
  noteRelated: (id: string) => `/note/${id}/related`,
  noteDownload: (id: string) => `/note/${id}/download`,
  noteAutocomplete: '/note/autocomplete',

  // 笔记模板
  noteTemplateList: '/note_template/list',
  noteTemplateCreate: '/note_template/create',
  noteTemplateReorder: '/note_template/reorder',
  noteTemplateUpdate: (id: string) => `/note_template/${id}`,
  noteTemplateDelete: (id: string) => `/note_template/${id}`,

  // 知识图谱
  graphOverview: '/graph/overview',
  graphEvents: '/graph/events',
  graphEntity: (id: string) => `/graph/entity/${encodeURIComponent(id)}`,
  graphEntityNeighbors: (id: string) => `/graph/entity/${encodeURIComponent(id)}/neighbors`,
  graphEntitySources: (id: string) => `/graph/entity/${encodeURIComponent(id)}/sources`,
  graphDocRelated: (id: string) => `/graph/entity/${encodeURIComponent(id)}/related`,
  graphSearch: '/graphsearch',
  graphExtractLogs: '/graph/extract-logs',
  graphEntities: '/graph/entities',
  graphEntityUpdate: (id: string) => `/graph/entities/${encodeURIComponent(id)}`,
  graphEntityMerge: '/graph/entities/merge',
  graphTypes: '/graph/types',
  graphReExtract: (id: string) => `/graph/notes/${encodeURIComponent(id)}/re-extract`,

  // AI 对话与会话
  chatQueryStream: '/chat/agent/query/stream',
  chatResume: '/chat/agent/resume',
  chatSessionsMe: '/chat/sessions/me',
  chatSessionCreate: '/chat/session',
  chatSession: (id: string) => `/chat/session/${id}`,
  chatSessionPending: (id: string) => `/chat/session/${id}/pending`,
  chatSessionApproval: (id: string) => `/chat/session/${id}/approval`,
} as const
