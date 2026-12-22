<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { JWT_KEY } from '../utils/request'
import { authendpointApi } from '../api/authEndpoints'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import { useChatStore } from '../stores/chat'
import type { ChatSessionSummary } from '@/types'
/* 导入相应侧边栏的图标 */
import iconEdit from '../assets/layoutasideicon/ic_public_edit.svg'
import iconMessage from '../assets/layoutasideicon/ic_public_message.svg'
import iconTime from '../assets/layoutasideicon/ic_public_time.svg'
import iconFolder from '../assets/layoutasideicon/ic_public_folder.svg'
import iconGraph from '../assets/layoutasideicon/ic_gallery_aperture.svg'
import iconDetail from '../assets/layoutasideicon/ic_public_detail.svg'
import iconSettings from '../assets/layoutasideicon/ic_public_settings.svg'
import iconQuit from '../assets/layoutasideicon/ic_public_quit.svg'
import iconContacts from '../assets/layoutasideicon/ic_public_contacts.svg'

defineOptions({ name: 'LayoutAside' })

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
const route = useRoute()
const chatStore = useChatStore()
/* 判断是否折叠 */
const collapsed = ref(false)
const sessions = computed(() => chatStore.sessions)
const deleteTarget = ref<ChatSessionSummary | null>(null)
const deleting = ref(false)

onMounted(() => {
  void chatStore.loadSessions()
})

/** 开始一段全新对话；首条消息发出时再真正创建后端会话。 */
function startNewChat() {
  chatStore.startNewSession()
  void router.push({ path: '/chat' })
}

function isActiveSession(id: string) {
  return route.path === '/chat' && chatStore.activeId === id
}

function askDelete(session: ChatSessionSummary) {
  deleteTarget.value = session
}

async function confirmDelete() {
  const target = deleteTarget.value
  if (!target || deleting.value) return
  const wasActive = isActiveSession(target.id)
  deleting.value = true
  try {
    await chatStore.removeSession(target.id)
    if (wasActive) void router.replace({ path: '/chat' })
    deleteTarget.value = null
  } catch (err) {
    alert(err instanceof Error ? err.message : '删除会话失败')
  } finally {
    deleting.value = false
  }
}

/** 侧边栏空间有限，只显示月日和时分。 */
function formatTime(value: string | null) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getMonth() + 1}/${date.getDate()} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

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
        <img src="../assets/layoutasideicon/collapse.svg" alt="" />
      </button>
    </div>
    <!-- 主菜单 -->
    <nav class="main-menus">
      <RouterLink v-for="item in mainMenus" :key="item.to" :to="item.to" class="menu-item">
        <img :src="item.icon" class="menu-icon" alt="" />
        <span>{{ t(item.labelKey) }}</span>
      </RouterLink>

      <!-- 对话记录直接跟在“知识图谱”下方，不再使用独立会话管理页 -->
      <section v-if="!collapsed" class="history-panel" aria-label="对话记录">
        <div class="history-head">
          <span>对话记录</span>
          <button type="button" aria-label="新建对话" title="新建对话" @click="startNewChat">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M12 5v14M5 12h14"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
              />
            </svg>
          </button>
        </div>

        <div v-if="chatStore.sessionsLoading && !sessions.length" class="history-skeleton">
          <span v-for="i in 3" :key="i"></span>
        </div>

        <div v-else-if="chatStore.error && !sessions.length" class="history-empty error">
          <span>{{ chatStore.error }}</span>
          <button type="button" @click="chatStore.loadSessions()">重试</button>
        </div>

        <div v-else-if="sessions.length" class="history-list">
          <div
            v-for="session in sessions"
            :key="session.id"
            class="history-item"
            :class="{ active: isActiveSession(session.id) }"
          >
            <RouterLink :to="{ path: '/chat', query: { id: session.id } }" class="history-link">
              <img :src="iconMessage" alt="" />
              <span class="history-copy">
                <span class="history-title">{{ session.title || '新对话' }}</span>
                <span class="history-meta">
                  <span v-if="session.pending_run_id" class="history-pending">待确认</span>
                  <span>{{
                    session.pending_run_id ? '等待处理' : formatTime(session.updated_at)
                  }}</span>
                </span>
              </span>
            </RouterLink>
            <button
              type="button"
              class="history-delete"
              :aria-label="`删除对话 ${session.title || '新对话'}`"
              title="删除对话"
              @click.stop="askDelete(session)"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M3 6h18M8 6V4h8v2m2 0v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6m3 4v6m4-6v6"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
            </button>
          </div>
        </div>

        <div v-else class="history-empty">
          <span>还没有对话记录</span>
        </div>
      </section>
    </nav>
    <!-- 底部菜单 -->
    <div class="bottom-menus">
      <template v-for="item in bottomMenus" :key="item.labelKey">
        <RouterLink v-if="!item.logout" :to="item.to" class="menu-item">
          <img :src="item.icon" class="menu-icon" alt="" />
          <span>{{ t(item.labelKey) }}</span>
        </RouterLink>
        <RouterLink v-else :to="item.to" class="menu-item logout" @click="handleLogout">
          <img :src="item.icon" class="menu-icon" alt="" />
          <span>{{ t(item.labelKey) }}</span>
        </RouterLink>
      </template>
    </div>
  </aside>

  <ConfirmDialog
    :open="!!deleteTarget"
    title="删除对话"
    :message="`确定删除「${deleteTarget?.title || '新对话'}」吗？删除后聊天记录无法恢复。`"
    confirm-text="删除"
    cancel-text="取消"
    danger
    @update:open="deleteTarget = null"
    @confirm="confirmDelete"
  />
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
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
  overflow: hidden;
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

.history-panel {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  margin-top: 6px;
  padding-top: 10px;
  border-top: 1px solid var(--border-color);
}

.history-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 8px 6px 14px;
  color: var(--text-muted);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  font-weight: 500;

  button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    padding: 0;
    border: none;
    border-radius: 7px;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    transition:
      color 0.2s,
      background 0.2s;

    &:hover {
      color: var(--accent-bright);
      background: var(--accent-active-bg);
    }
  }
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-height: 0;
  padding: 0 2px 2px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--border-color) transparent;
}

.history-item {
  position: relative;
  flex-shrink: 0;
  border-radius: 8px;
  transition: background 0.2s;

  &:hover {
    background: var(--bg-hover-strong);
  }

  &.active {
    background: var(--accent-active-bg);
  }

  &:hover .history-delete,
  &:focus-within .history-delete {
    opacity: 1;
  }
}

.history-link {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 8px 30px 8px 10px;
  color: var(--text-secondary);
  text-decoration: none;

  > img {
    width: 15px;
    height: 15px;
    flex-shrink: 0;
    filter: var(--icon-secondary);
  }
}

.history-item.active .history-link {
  color: var(--accent-bright);

  > img {
    filter: var(--icon-accent);
  }
}

.history-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}

.history-title {
  overflow: hidden;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 13px;
  line-height: 18px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-meta {
  display: flex;
  align-items: center;
  gap: 5px;
  height: 16px;
  margin-top: 1px;
  color: var(--text-muted);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 10px;
  line-height: 16px;
}

.history-pending {
  color: var(--accent-bright);

  &::before {
    display: inline-block;
    width: 5px;
    height: 5px;
    margin-right: 3px;
    border-radius: 50%;
    background: var(--accent-bright);
    content: '';
    vertical-align: 1px;
  }
}

.history-delete {
  position: absolute;
  top: 50%;
  right: 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 25px;
  height: 25px;
  padding: 0;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--text-muted);
  opacity: 0;
  cursor: pointer;
  transform: translateY(-50%);
  transition:
    color 0.2s,
    background 0.2s,
    opacity 0.2s;

  &:hover {
    color: var(--danger);
    background: var(--bg-card);
  }
}

.history-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 18px 10px;
  color: var(--text-muted);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  text-align: center;

  button {
    padding: 3px 10px;
    border: 1px solid var(--border-color);
    border-radius: 6px;
    background: transparent;
    color: var(--text-secondary);
    font-size: 11px;
    cursor: pointer;
  }
}

.history-skeleton {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 4px 8px;

  span {
    height: 36px;
    border-radius: 7px;
    background: var(--bg-hover);
    animation: history-pulse 1.4s ease-in-out infinite;
  }
}

@keyframes history-pulse {
  0%,
  100% {
    opacity: 0.55;
  }
  50% {
    opacity: 1;
  }
}
</style>
