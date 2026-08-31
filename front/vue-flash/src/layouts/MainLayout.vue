<script setup lang="ts">
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { mainNavigation, systemNavigation } from '@/config/navigation'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

function logout() {
  auth.clearSession()
  router.push('/login')
}
</script>

<template>
  <div class="app-layout">
    <aside class="sidebar">
      <div class="brand">云筏集</div>
      <nav class="nav-list">
        <RouterLink v-for="item in mainNavigation" :key="item.to" :to="item.to" class="nav-item">
          <img v-if="item.icon" :src="item.icon" class="nav-icon" alt="" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
      <nav class="nav-list system-nav">
        <RouterLink v-for="item in systemNavigation" :key="item.to" :to="item.to" class="nav-item">
          <img v-if="item.icon" :src="item.icon" class="nav-icon" alt="" />
          <span>{{ item.label }}</span>
        </RouterLink>
        <button class="nav-item logout" type="button" @click="logout">退出登录</button>
      </nav>
    </aside>
    <main class="content"><RouterView /></main>
  </div>
</template>

<style scoped>
.app-layout { display: flex; min-height: 100vh; }
.sidebar { width: 240px; padding: 20px 12px; display: flex; flex-direction: column; background: #fffdf6; border-right: 1px solid #eadfca; }
.brand { padding: 0 12px 20px; font-size: 22px; font-weight: 700; }
.nav-list { display: grid; gap: 4px; }
.system-nav { margin-top: auto; }
.nav-item { display: flex; align-items: center; gap: 10px; width: 100%; padding: 10px 12px; border: 0; border-radius: 8px; color: #666; background: transparent; text-decoration: none; text-align: left; cursor: pointer; }
.nav-item:hover, .nav-item.router-link-active { color: #1677ff; background: #eaf3ff; }
.nav-icon { width: 18px; height: 18px; }
.logout { color: #d14b4b; }
.content { flex: 1; min-width: 0; overflow: auto; background: #faf5e6; }
@media (max-width: 720px) { .sidebar { width: 72px; } .brand { font-size: 0; } .nav-item span { display: none; } .nav-item { justify-content: center; } }
</style>
