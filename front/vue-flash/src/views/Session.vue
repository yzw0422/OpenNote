<!-- 该组件用于显示会话管理页面 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import type { ChatSessionSummary } from '@/types'
import iconAdd from '../assets/sessionicon/ic_public_add_filled.svg'
import iconMessage from '../assets/layoutasideicon/ic_public_message.svg'

const router = useRouter()
const chatStore = useChatStore()

/** 会话列表，store 已按更新时间倒序 */
const sessions = computed(() => chatStore.sessions)
/** 等待确认删除的会话 */
const deleteTarget = ref<ChatSessionSummary | null>(null)
/** 删除请求进行中，避免重复提交 */
const deleting = ref(false)

onMounted(() => {
  void chatStore.loadSessions()
})

/** 新建对话：先在后端创建空会话，再进入对话页 */
async function newChat() {
  try {
    const id = await chatStore.createSession()
    router.push({ path: '/chat', query: { id } })
  } catch (err) {
    alert(err instanceof Error ? err.message : '新建会话失败')
  }
}

/** 打开会话：对话页会根据 id 拉取历史 */
function openSession(id: string) {
  router.push({ path: '/chat', query: { id } })
}

/** 打开删除确认弹窗 */
function askDelete(session: ChatSessionSummary) {
  deleteTarget.value = session
}

/** 确认删除会话 */
async function confirmDelete() {
  const target = deleteTarget.value
  if (!target || deleting.value) return
  deleting.value = true
  try {
    await chatStore.removeSession(target.id)
    deleteTarget.value = null
  } catch (err) {
    alert(err instanceof Error ? err.message : '删除会话失败')
  } finally {
    deleting.value = false
  }
}

/** 格式化后端时间：今天只显示时分，其余显示月日 + 时分 */
function formatTime(value: string | null) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  const hm = `${pad(date.getHours())}:${pad(date.getMinutes())}`
  if (date.toDateString() === now.toDateString()) return hm
  return `${date.getMonth() + 1}月${date.getDate()}日 ${hm}`
}
</script>

<template>
  <div class="set">
    <!-- 顶部：左侧标题，右侧新建对话按钮 -->
    <div class="head">
      <h1>AI助手</h1>
      <button type="button" class="new-chat" @click="newChat">
        <img :src="iconAdd" alt="" />
        新建对话
      </button>
    </div>

    <!-- 加载骨架 -->
    <div v-if="chatStore.sessionsLoading" class="content skeleton-list">
      <div v-for="i in 4" :key="i" class="skeleton"></div>
    </div>

    <!-- 加载失败 -->
    <div v-else-if="chatStore.error && !sessions.length" class="empty">
      <img class="empty-icon" :src="iconMessage" alt="" />
      <p>{{ chatStore.error }}</p>
      <button type="button" class="retry" @click="chatStore.loadSessions()">重新加载</button>
    </div>

    <!-- 会话列表 -->
    <div v-else-if="sessions.length" class="content">
      <div
        v-for="session in sessions"
        :key="session.id"
        class="session-item"
        @click="openSession(session.id)"
      >
        <img class="session-icon" :src="iconMessage" alt="" />
        <span class="session-title">{{ session.title || '新会话' }}</span>
        <span v-if="session.pending_run_id" class="session-pending">待确认</span>
        <span class="session-time">{{ formatTime(session.updated_at) }}</span>
        <button
          class="session-delete"
          type="button"
          aria-label="删除会话"
          @click.stop="askDelete(session)"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m2 0v14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V6m3 4v6m4-6v6"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else class="empty">
      <img class="empty-icon" :src="iconMessage" alt="" />
      <p>还没有会话，点击「新建对话」开始</p>
    </div>

    <!-- 删除确认 -->
    <ConfirmDialog
      :open="!!deleteTarget"
      title="删除会话"
      :message="`确定删除「${deleteTarget?.title || '新会话'}」吗？删除后聊天记录无法恢复。`"
      confirm-text="删除"
      cancel-text="取消"
      danger
      @update:open="deleteTarget = null"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped lang="scss">
.set {
  width: 672px;
  box-sizing: border-box;
  margin-left: 422px;
  margin-top: 32px;

  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;

    h1 {
      font-family: Noto Serif SC;
      font-size: 22px;
      font-weight: 500;
      color: var(--text-primary);
      margin: 0;
    }

    .new-chat {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: none;
      border-radius: 999px;
      background-color: var(--accent);
      color: var(--text-on-accent);
      font-family: Noto Sans SC;
      font-size: 14px;
      line-height: 20px;
      padding: 8px 16px;
      cursor: pointer;
      transition: background-color 0.2s;

      img {
        width: 16px;
        height: 16px;
        filter: var(--icon-inverse);
      }

      &:hover {
        background-color: var(--accent-strong);
      }
    }
  }

  .content {
    width: 100%;
    box-sizing: border-box;
    background-color: var(--bg-card);
    border-color: var(--border-color);
    border-radius: 12px;
    border-style: solid;
    border-width: 0.666667px;
    color: var(--text-primary);
    margin-top: 20px;
    overflow: hidden;
  }

  .skeleton-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 16px 20px;

    .skeleton {
      height: 40px;
      border-radius: 8px;
      background-color: var(--bg-hover);
      animation: session-pulse 1.4s ease-in-out infinite;
    }
  }

  .session-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px 20px;
    cursor: pointer;
    transition: background-color 0.2s;

    &:not(:last-child) {
      border-bottom: 1px solid var(--border-color);
    }

    &:hover {
      background-color: var(--bg-hover);
    }

    .session-icon {
      width: 18px;
      height: 18px;
      flex-shrink: 0;
      filter: var(--icon-secondary);
    }

    .session-title {
      flex: 1;
      min-width: 0;
      font-family: Noto Sans SC;
      font-size: 15px;
      line-height: 20px;
      color: var(--text-primary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .session-pending {
      flex-shrink: 0;
      padding: 2px 8px;
      border-radius: 999px;
      background-color: var(--accent-soft);
      color: var(--accent);
      font-family: Noto Sans SC;
      font-size: 12px;
      line-height: 18px;
    }

    .session-time {
      flex-shrink: 0;
      font-family: Noto Sans SC;
      font-size: 13px;
      line-height: 18px;
      color: var(--text-secondary);
    }

    .session-delete {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      width: 28px;
      height: 28px;
      padding: 0;
      border: none;
      border-radius: 8px;
      background: transparent;
      color: var(--text-muted);
      cursor: pointer;
      transition:
        color 0.2s,
        background-color 0.2s;

      &:hover {
        color: var(--danger);
        background-color: var(--bg-hover-strong);
      }
    }
  }

  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    padding: 80px 0;
    font-family: Noto Sans SC;
    font-size: 14px;
    color: var(--text-muted);

    .empty-icon {
      width: 40px;
      height: 40px;
      filter: var(--icon-secondary);
    }

    p {
      margin: 0;
    }

    .retry {
      padding: 6px 14px;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background: transparent;
      color: var(--text-secondary);
      font-family: Noto Sans SC;
      font-size: 13px;
      cursor: pointer;

      &:hover {
        color: var(--text-primary);
        background-color: var(--bg-hover);
      }
    }
  }
}

@keyframes session-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}
</style>
