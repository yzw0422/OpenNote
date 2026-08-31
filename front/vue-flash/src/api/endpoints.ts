export const endpoints = {
  login: '/user/login/',
  register: '/user/register/',
  logout: '/user/logout/',
  profile: '/user/detail/',
  notes: '/note/list',
  chatStream: '/chat/agent/query/stream',
  knowledge: '/knowledge/list',
  graphOverview: '/api/graph/overview',
} as const
