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

  // AI 对话与会话
  chatQueryStream: '/chat/agent/query/stream',
  chatResume: '/chat/agent/resume',
  chatSessionsMe: '/chat/sessions/me',
  chatSessionCreate: '/chat/session',
  chatSession: (id: string) => `/chat/session/${id}`,
} as const
