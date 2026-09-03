<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { JWT_KEY } from '../utils/request'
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
  label: string
  to: string
  icon: string
  logout?: boolean
}

const mainMenus: MenuItem[] = [
  { label: '笔记', to: '/notes', icon: iconEdit },
  { label: 'AI对话', to: '/chat', icon: iconMessage },
  { label: '会话管理', to: '/sessions', icon: iconList },
  { label: '每日回顾', to: '/review', icon: iconTime },
  { label: '知识库', to: '/knowledge', icon: iconFolder },
  { label: '知识图谱', to: '/graph', icon: iconGraph },
]

const bottomMenus: MenuItem[] = [
  { label: '个人信息', to: '/profile', icon: iconContacts },
  { label: '设置', to: '/settings', icon: iconSettings },
  { label: '关于我们', to: '/about', icon: iconDetail },
  { label: '退出登录', to: '/login', icon: iconQuit, logout: true },
]

const router = useRouter()
/* 判断是否折叠 */
const collapsed = ref(false)
/* 点击退出登录按钮时，清空token并跳转到登录页面 */
const handleLogout = () => {
  localStorage.removeItem(JWT_KEY)
  router.push('/login')
}
</script>

<template>
  <aside class="aside" :class="{ collapsed }">
    <!-- 云筏集标题 -->
    <div class="title">
      <span class="title-text">云筏集</span>
      <img src="../assets/layoutasideicon/collapse.svg" class="title-icon" alt="" @click="collapsed = !collapsed">
    </div>
    <!-- 主菜单 -->
    <nav class="main-menus">
      <RouterLink v-for="item in mainMenus" :key="item.to" :to="item.to" class="menu-item">
        <img :src="item.icon" class="menu-icon" alt="">
        <span>{{ item.label }}</span>
      </RouterLink>
    </nav>
    <!-- 底部菜单 -->
    <div class="bottom-menus">
      <template v-for="item in bottomMenus" :key="item.label">
        <RouterLink v-if="!item.logout" :to="item.to" class="menu-item">
          <img :src="item.icon" class="menu-icon" alt="">
          <span>{{ item.label }}</span>
        </RouterLink>
        <RouterLink v-else :to="item.to" class="menu-item logout" @click="handleLogout">
          <img :src="item.icon" class="menu-icon" alt="">
          <span>{{ item.label }}</span>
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
  color:black;
  font-family:Noto Serif SC;
  white-space: nowrap;
  overflow: hidden;
}

.title img {
  width: 20px;
  height: 20px;
  margin-left: 120px;
  flex-shrink: 0;
  cursor: pointer;
  border-radius: 6px;
  box-sizing: border-box;
  transition: background 0.2s;
}

.title img:hover {
  background: #e0e0e0;
}

.aside.collapsed .title {
  justify-content: center;
  padding: 20px 0;
}

.aside.collapsed .title-text {
  display: none;
}

.aside.collapsed .title img {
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
  color: #757575;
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
  background: #e0e0e0;
  color: #000;
}

.menu-item:hover .menu-icon {
  filter: brightness(0) saturate(100%) invert(0%);
}

.logout:hover {
  color: #f56c6c;
}

.logout:hover .menu-icon {
  filter: brightness(0) saturate(100%) invert(58%) sepia(46%) saturate(3920%) hue-rotate(338deg) brightness(91%) contrast(96%);
}

.menu-item.router-link-active {
  background: rgba(64, 158, 255, 0.15);
  color: #409eff;
}

.menu-item.router-link-active .menu-icon {
  filter: brightness(0) saturate(100%) invert(54%) sepia(63%) saturate(3076%) hue-rotate(180deg) brightness(97%) contrast(106%);
}

</style>
