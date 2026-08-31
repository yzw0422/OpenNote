<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')

function submit() {
  if (!username.value || !email.value || !password.value || password.value !== confirmPassword.value) return
  router.push('/login')
}
</script>

<template>
  <form class="register-card" @submit.prevent="submit">
    <h1>创建云筏集账号</h1>
    <label>用户名<input v-model="username" autocomplete="username" /></label>
    <label>邮箱<input v-model="email" type="email" autocomplete="email" /></label>
    <label>密码<input v-model="password" type="password" autocomplete="new-password" /></label>
    <label>确认密码<input v-model="confirmPassword" type="password" autocomplete="new-password" /></label>
    <button type="submit">注册</button>
    <RouterLink to="/login">已有账号？返回登录</RouterLink>
  </form>
</template>

<style scoped>
.register-card { width: min(100%, 380px); display: grid; gap: 14px; padding: 32px; border: 1px solid #eadfca; border-radius: 14px; background: white; }
h1 { margin: 0; font-size: 22px; } label { display: grid; gap: 6px; color: #555; } input { padding: 10px; border: 1px solid #ddd; border-radius: 6px; } button { padding: 10px; border: 0; border-radius: 6px; color: white; background: #1677ff; cursor: pointer; } a { color: #1677ff; text-align: center; }
</style>
