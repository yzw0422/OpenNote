import { createRouter, createWebHistory } from 'vue-router'
import { isTokenValid } from '@/utils/request'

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
      meta: { requiresAuth: true },
      children: [
        { path: 'notes', name: 'notes', component: () => import('@/views/NoteList.vue') },
        {
          path: 'notes/new',
          name: 'note-template-picker',
          component: () => import('@/views/NoteTemplatePicker.vue'),
        },
        { path: 'notes/:id', name: 'note', component: () => import('@/views/NoteEditor.vue') },
        { path: 'chat', name: 'chat', component: () => import('@/views/AIchat.vue') },
        { path: 'sessions', name: 'sessions', component: () => import('@/views/Session.vue') },
        { path: 'review', name: 'review', component: () => import('@/views/Daily review.vue') },
        { path: 'knowledge', name: 'knowledge', component: () => import('@/views/KnowledgeBase.vue') },
        { path: 'graph', name: 'graph', component: () => import('@/views/PlaceholderView.vue'), props: { titleKey: 'menu.graph' } },
        { path: 'profile', name: 'profile', component: () => import('@/views/Personal Info.vue') },
        { path: 'settings', name: 'settings', component: () => import('@/views/Setting.vue') },
        { path: 'about', name: 'about', component: () => import('@/views/Aboutus.vue') },
      ],
    },
  ],
})

router.beforeEach((to) => {
  const loggedIn = isTokenValid()
  if (to.meta.requiresAuth && !loggedIn) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (loggedIn && (to.name === 'login' || to.name === 'register')) {
    return { name: 'notes' }
  }
  return true
})

export default router
