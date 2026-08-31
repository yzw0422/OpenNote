<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { authApi } from '@/api/auth'
import { useAuthStore } from '@/stores/auth'

const username = ref('')
const password = ref('')
const loading = ref(false)
const errorMessage = ref('')
const router = useRouter()
const auth = useAuthStore()

async function submit() {
  if (!username.value || !password.value) return
  loading.value = true
  errorMessage.value = ''
  try {
    const { data } = await authApi.login(username.value, password.value)
    auth.setSession(data.token, data.user)
    await router.push('/dashboard')
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登录失败，请稍后重试'
  } finally { loading.value = false }
}
</script>

<template>
  <form class="login-card" @submit.prevent="submit">
    <h1>云筏集</h1><p>登录后管理你的知识与笔记</p>
    <label>用户名<input v-model="username" autocomplete="username" /></label>
    <label>密码<input v-model="password" type="password" autocomplete="current-password" /></label>
    <p v-if="errorMessage" class="error">{{ errorMessage }}</p>
    <button :disabled="loading" type="submit">{{ loading ? '登录中…' : '登录' }}</button>
    <RouterLink to="/register">还没有账号？去注册</RouterLink>
  </form>
</template>

<style scoped>
.login-card { width: min(100%, 380px); display: grid; gap: 14px; padding: 32px; border: 1px solid #eadfca; border-radius: 14px; background: white; }
h1, p { margin: 0; } label { display: grid; gap: 6px; color: #555; } input { padding: 10px; border: 1px solid #ddd; border-radius: 6px; } button { padding: 10px; border: 0; border-radius: 6px; color: white; background: #1677ff; cursor: pointer; } button:disabled { opacity: .6; cursor: wait; } a { color: #1677ff; text-align: center; } .error { color: #d14b4b; }
</style>
