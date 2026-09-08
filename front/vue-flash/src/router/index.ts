import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/Login.vue'),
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
        { path: 'notes', name: 'notes', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.notes' } },
        { path: 'chat', name: 'chat', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.chat' } },
        { path: 'sessions', name: 'sessions', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.sessions' } },
        { path: 'review', name: 'review', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.review' } },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.knowledge' } },
        { path: 'graph', name: 'graph', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.graph' } },
        { path: 'profile', name: 'profile', component: () => import('@/views/Personal Info.vue') },
        { path: 'settings', name: 'settings', component: () => import('@/views/Setting.vue') },
        { path: 'about', name: 'about', component: () => import('@/views/Aboutus.vue') },
      ],
    },
  ],
})

export default router
