<!-- 该组件用于显示会话管理页面 -->
<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '../stores/chat'
import iconAdd from '../assets/sessionicon/ic_public_add_filled.svg'
import iconMessage from '../assets/layoutasideicon/ic_public_message.svg'

const router = useRouter()
const chatStore = useChatStore()

/** 会话列表，按更新时间倒序 */
const sessions = computed(() =>
  [...chatStore.sessions].sort((a, b) => b.updatedAt - a.updatedAt),
)

/** 新建对话：创建空会话并跳转到 AI 对话页 */
function newChat() {
  const session = chatStore.createSession()
  router.push({ path: '/chat', query: { id: session.id } })
}

/** 打开会话：跳转到 AI 对话页并带上会话 id */
function openSession(id: string) {
  router.push({ path: '/chat', query: { id } })
}

/** 删除会话 */
function removeSession(id: string) {
  chatStore.removeSession(id)
}

/** 把时间戳格式化为「今天只显示时分，其余显示月日 + 时分」 */
function formatTime(ts: number) {
  const date = new Date(ts)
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

    <!-- 会话列表 -->
    <div v-if="sessions.length" class="content">
      <div
        v-for="session in sessions"
        :key="session.id"
        class="session-item"
        @click="openSession(session.id)"
      >
        <img class="session-icon" :src="iconMessage" alt="" />
        <span class="session-title">{{ session.title || '新会话' }}</span>
        <span class="session-time">{{ formatTime(session.updatedAt) }}</span>
        <button
          class="session-delete"
          type="button"
          aria-label="删除会话"
          @click.stop="removeSession(session.id)"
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
      <p>没有更多了</p>
    </div>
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

    /* 新建对话按钮 */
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

  /* 会话列表行 */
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

  /* 空状态 */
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
  }
}
</style>
