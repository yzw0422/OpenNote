<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { JWT_KEY } from '../utils/request'
import { authendpointApi } from '../api/authEndpoints'
/* 导入相应侧边栏的图标 */
import iconEdit from '../assets/layoutasideicon/ic_public_edit.svg'
import iconMessage from '../assets/layoutasideicon/ic_public_message.svg'
import iconList from '../assets/layoutasideicon/ic_public_view_list.svg'
import iconTime from '../assets/layoutasideicon/ic_public_time.svg'
import iconFolder from '../assets/layoutasideicon/ic_public_folder.svg'
import iconGraph from '../assets/layoutasideicon/ic_gallery_aperture.svg'
import iconDetail from '../assets/layoutasideicon/ic_public_detail.svg'
import iconSettings from '../assets/layoutasideicon/ic_public_settings.svg'
import iconQuit from '../assets/layoutasideicon/ic_public_quit.svg'
import iconContacts from '../assets/layoutasideicon/ic_public_contacts.svg'
/* 定义item类型 */
interface MenuItem {
  labelKey: string
  to: string
  icon: string
  logout?: boolean
}

const mainMenus: MenuItem[] = [
  { labelKey: 'menu.notes', to: '/notes', icon: iconEdit },
  { labelKey: 'menu.chat', to: '/chat', icon: iconMessage },
  { labelKey: 'menu.sessions', to: '/sessions', icon: iconList },
  { labelKey: 'menu.review', to: '/review', icon: iconTime },
  { labelKey: 'menu.knowledge', to: '/knowledge', icon: iconFolder },
  { labelKey: 'menu.graph', to: '/graph', icon: iconGraph },
]

const bottomMenus: MenuItem[] = [
  { labelKey: 'menu.profile', to: '/profile', icon: iconContacts },
  { labelKey: 'menu.settings', to: '/settings', icon: iconSettings },
  { labelKey: 'menu.about', to: '/about', icon: iconDetail },
  { labelKey: 'menu.logout', to: '/login', icon: iconQuit, logout: true },
]

const { t } = useI18n()
const router = useRouter()
/* 判断是否折叠 */
const collapsed = ref(false)
/* 点击退出登录按钮时，通知后端拉黑token，再清空本地token并跳转登录页 */
const handleLogout = async () => {
  try {
    await authendpointApi.logout()
  } catch {
    // 后端不可用时仍完成本地退出
  } finally {
    localStorage.removeItem(JWT_KEY)
    router.push('/login')
  }
}
</script>

<template>
  <aside class="aside" :class="{ collapsed }">
    <!-- 云筏集标题 -->
    <div class="title">
      <span class="title-text">{{ t('brand') }}</span>
      <button type="button" class="title-icon" aria-label="toggle" @click="collapsed = !collapsed">
        <img src="../assets/layoutasideicon/collapse.svg" alt="">
      </button>
    </div>
    <!-- 主菜单 -->
    <nav class="main-menus">
      <RouterLink v-for="item in mainMenus" :key="item.to" :to="item.to" class="menu-item">
        <img :src="item.icon" class="menu-icon" alt="">
        <span>{{ t(item.labelKey) }}</span>
      </RouterLink>
    </nav>
    <!-- 底部菜单 -->
    <div class="bottom-menus">
      <template v-for="item in bottomMenus" :key="item.labelKey">
        <RouterLink v-if="!item.logout" :to="item.to" class="menu-item">
          <img :src="item.icon" class="menu-icon" alt="">
          <span>{{ t(item.labelKey) }}</span>
        </RouterLink>
        <RouterLink v-else :to="item.to" class="menu-item logout" @click="handleLogout">
          <img :src="item.icon" class="menu-icon" alt="">
          <span>{{ t(item.labelKey) }}</span>
        </RouterLink>
      </template>
    </div>
  </aside>
</template>

<style scoped>
.aside {
  width: 260px;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-aside);
  transition: width 0.2s;
}

.aside.collapsed {
  width: 64px;
}

.title {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 20px;
  font-size: 24px;
  font-weight: 600;
  color: var(--text-primary);
  font-family: Noto Serif SC;
  white-space: nowrap;
  overflow: hidden;
}

.title-icon {
  margin-left: auto;
  flex-shrink: 0;
  width: 20px;
  height: 20px;
  padding: 0;
  border: none;
  background: transparent;
  border-radius: 6px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background 0.2s;

  img {
    width: 20px;
    height: 20px;
    pointer-events: none;
    filter: var(--collapse-icon);
  }
}

.title-icon:hover {
  background: var(--collapse-hover-bg);
}

.aside.collapsed .title {
  justify-content: center;
  padding: 20px 0;
}

.aside.collapsed .title-text {
  display: none;
}

.aside.collapsed .title-icon {
  margin-left: 0;
}

.aside.collapsed .menu-item {
  justify-content: center;
  padding: 10px 0;
}

.aside.collapsed .menu-item span {
  display: none;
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
  border-top: 1px solid var(--border-color);
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  border: none;
  border-radius: 6px;
  font-size: 15px;
  color: var(--text-muted);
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
  filter: var(--icon-text);
}

.menu-item:hover {
  background: var(--bg-hover-strong);
  color: var(--text-primary);
}

.menu-item:hover .menu-icon {
  filter: var(--icon-text);
}

.logout:hover {
  color: var(--danger);
}

.logout:hover .menu-icon {
  filter: var(--icon-danger);
}

.menu-item.router-link-active {
  background: var(--accent-active-bg);
  color: var(--accent-bright);
}

.menu-item.router-link-active .menu-icon {
  filter: var(--icon-accent);
}
</style>
