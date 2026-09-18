/** 后端接口路径集中管理，baseURL 已包含 /api 前缀 */
export const endpoints = {
  knowledgeList: '/knowledge/list',
  knowledgeDetail: '/knowledge/detail',
  knowledgeDeleteFilename: '/knowledge/delete/filename',
  knowledgeClean: '/knowledge/clean',
  knowledgeUploadStream: '/knowledge/add/multiple/stream',

  // 每日回顾
  reviewToday: '/review/today',
  reviewDone: (id: string) => `/review/done/${id}`,
  reviewQuestion: (id: string) => `/review/question/${id}`,
} as const
