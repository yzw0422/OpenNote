import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/Login.vue'),
      props: { title: '登录' },
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/views/Register.vue'),
    },
    {
      path: '/',
      component: () => import('@/layout/index.vue'),
      redirect: '/notes',
      children: [
        { path: 'dashboard', name: 'dashboard', component: () => import('@/views/PlaceholderView.vue'), props: { title: '仪表盘' } },
        { path: 'notes', name: 'notes', component: () => import('@/views/PlaceholderView.vue'), props: { title: '笔记' } },
        { path: 'chat', name: 'chat', component: () => import('@/views/PlaceholderView.vue'), props: { title: 'AI对话' } },
        { path: 'sessions', name: 'sessions', component: () => import('@/views/PlaceholderView.vue'), props: { title: '会话管理' } },
        { path: 'review', name: 'review', component: () => import('@/views/PlaceholderView.vue'), props: { title: '每日回顾' } },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/PlaceholderView.vue'), props: { title: '知识库' } },
        { path: 'graph', name: 'graph', component: () => import('@/views/PlaceholderView.vue'), props: { title: '知识图谱' } },
        { path: 'profile', name: 'profile', component: () => import('@/views/Personal Info.vue'), props: { title: '个人信息' } },
        { path: 'settings', name: 'settings', component: () => import('@/views/PlaceholderView.vue'), props: { title: '设置' } },
        { path: 'about', name: 'about', component: () => import('@/views/Aboutus.vue'), props: { title: '关于我们' } },
      ],
    },
  ],
})

export default router
