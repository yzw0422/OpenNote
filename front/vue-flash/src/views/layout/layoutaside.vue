<script setup lang="ts">
import { RouterLink, useRouter } from 'vue-router'
import { JWT_KEY } from '../../utils/request'

import iconEdit from '../../assets/layoutasideicon/ic_public_edit.svg'
import iconMessage from '../../assets/layoutasideicon/ic_public_message.svg'
import iconContacts from '../../assets/layoutasideicon/ic_public_contacts.svg'
import iconTime from '../../assets/layoutasideicon/ic_public_time.svg'
import iconSearch from '../../assets/layoutasideicon/ic_public_input_search.svg'
import iconBack from '../../assets/layoutasideicon/ic_public_back.svg'
import iconDetail from '../../assets/layoutasideicon/ic_public_detail.svg'
import iconSettings from '../../assets/layoutasideicon/ic_public_settings.svg'
import iconQuit from '../../assets/layoutasideicon/ic_public_quit.svg'

interface MenuItem {
  label: string
  to: string
  icon: string
}

const mainMenus: MenuItem[] = [
  { label: '笔记', to: '/notes', icon: iconEdit },
  { label: 'AI对话', to: '/chat', icon: iconMessage },
  { label: '会话管理', to: '/sessions', icon: iconContacts },
  { label: '每日回顾', to: '/review', icon: iconTime },
  { label: '知识库', to: '/knowledge', icon: iconSearch },
  { label: '知识图谱', to: '/graph', icon: iconBack },
]

const bottomMenus: MenuItem[] = [
  { label: '个人信息', to: '/profile', icon: iconDetail },
  { label: '设置', to: '/settings', icon: iconSettings },
  { label: '关于我们', to: '/about', icon: iconDetail },
]

const router = useRouter()

const handleLogout = () => {
  localStorage.removeItem(JWT_KEY)
  router.push('/login')
}
</script>

<template>
  <aside class="aside">
    <div class="title">云筏集</div>

    <nav class="main-menus">
      <RouterLink v-for="item in mainMenus" :key="item.to" :to="item.to" class="menu-item">
        <img :src="item.icon" class="menu-icon" alt="">
        <span>{{ item.label }}</span>
      </RouterLink>
    </nav>

    <div class="bottom-menus">
      <RouterLink v-for="item in bottomMenus" :key="item.to" :to="item.to" class="menu-item">
        <img :src="item.icon" class="menu-icon" alt="">
        <span>{{ item.label }}</span>
      </RouterLink>
      <button class="menu-item logout" @click="handleLogout">
        <img :src="iconQuit" class="menu-icon" alt="">
        <span>退出登录</span>
      </button>
    </div>
  </aside>
</template>

<style scoped>
.aside {
  width: 300px;
  height: 100vh;
  display: flex;
  flex-direction: column;
}

.title {
  padding: 20px;
  font-size: 22px;
  font-weight: 600;
  color:black
}

.main-menus {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
}

.bottom-menus {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  border: none;
  border-radius: 6px;
  font-size: 15px;
  color: #878787;
  background: transparent;
  text-decoration: none;
  text-align: left;
  cursor: pointer;
  transition: background 0.2s;
}

.menu-icon {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
}

.menu-item:hover {
  background: rgba(255, 255, 255, 0.1);
}

.menu-item.router-link-active {
  background: rgba(64, 158, 255, 0.15);
  color: #409eff;
}

.menu-item.router-link-active .menu-icon {
  filter: brightness(0) saturate(100%) invert(54%) sepia(63%) saturate(3076%) hue-rotate(180deg) brightness(97%) contrast(106%);
}

.logout {
  color: #f56c6c;
}
</style>
