import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      component: () => import('@/layouts/AuthLayout.vue'),
      children: [{ path: '', name: 'login', component: () => import('@/views/auth/LoginView.vue') }],
    },
    {
      path: '/register',
      name: 'register',
      component: () => import('@/layouts/AuthLayout.vue'),
      children: [{ path: '', component: () => import('@/views/auth/RegisterView.vue') }],
    },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      redirect: '/dashboard',
      children: [
        { path: 'dashboard', name: 'dashboard', component: () => import('@/views/dashboard/DashboardView.vue') },
        { path: 'notes', name: 'notes', component: () => import('@/views/notes/NotesView.vue') },
        { path: 'chat', name: 'chat', component: () => import('@/views/chat/ChatView.vue') },
        { path: 'sessions', name: 'sessions', component: () => import('@/views/system/SystemView.vue'), props: { title: '会话管理' } },
        { path: 'review', name: 'review', component: () => import('@/views/review/ReviewView.vue') },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/knowledge/KnowledgeView.vue') },
        { path: 'graph', name: 'graph', component: () => import('@/views/graph/GraphView.vue') },
        { path: 'profile', name: 'profile', component: () => import('@/views/system/SystemView.vue'), props: { title: '个人信息' } },
        { path: 'settings', name: 'settings', component: () => import('@/views/system/SystemView.vue'), props: { title: '设置' } },
        { path: 'about', name: 'about', component: () => import('@/views/system/SystemView.vue'), props: { title: '关于我们' } },
      ],
    },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.path !== '/login' && !auth.isAuthenticated) return '/login'
  if (to.path === '/login' && auth.isAuthenticated) return '/dashboard'
  return true
})

export default router
