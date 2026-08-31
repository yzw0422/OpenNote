import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import type { UserInfo } from '@/types/common'

export const JWT_KEY = 'jwt_token'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem(JWT_KEY))
  const user = ref<UserInfo | null>(null)

  const isAuthenticated = computed(() => Boolean(token.value))

  function setSession(nextToken: string, nextUser?: UserInfo) {
    token.value = nextToken
    localStorage.setItem(JWT_KEY, nextToken)
    if (nextUser) user.value = nextUser
  }

  function clearSession() {
    token.value = null
    user.value = null
    localStorage.removeItem(JWT_KEY)
  }

  return { token, user, isAuthenticated, setSession, clearSession }
})
