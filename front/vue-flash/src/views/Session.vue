<!-- 该组件用于显示会话管理页面 -->
<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import iconAdd from '../assets/sessionicon/ic_public_add_filled.svg'
import iconMessage from '../assets/layoutasideicon/ic_public_message.svg'

const router = useRouter()

/** 会话列表项（本地演示数据） */
interface SessionItem {
  id: string
  title: string
  time: string
}

/** localStorage 存储键，用于让删除结果在刷新/切换页面后仍保留 */
const STORAGE_KEY = 'session-demo-list'

const defaultSessions: SessionItem[] = [
  { id: '1', title: '量子计算入门', time: '9月10日 14:32' },
  { id: '2', title: '学习计划安排', time: '9月9日 20:15' },
  { id: '3', title: 'Vue3 响应式原理', time: '9月8日 09:47' },
]

/** 读取本地存储；无记录时使用默认列表 */
function loadSessions(): SessionItem[] {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (!raw) return defaultSessions
  try {
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : defaultSessions
  } catch {
    return defaultSessions
  }
}

const sessions = ref<SessionItem[]>(loadSessions())

/** 新建对话：跳转到 AI 对话页 */
function newChat() {
  router.push('/chat')
}

/** 删除会话：本地移除并写回存储 */
function removeSession(id: string) {
  sessions.value = sessions.value.filter((session) => session.id !== id)
  localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions.value))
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
      <div v-for="session in sessions" :key="session.id" class="session-item">
        <img class="session-icon" :src="iconMessage" alt="" />
        <span class="session-title">{{ session.title }}</span>
        <span class="session-time">{{ session.time }}</span>
        <button
          class="session-delete"
          type="button"
          aria-label="删除会话"
          @click="removeSession(session.id)"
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
