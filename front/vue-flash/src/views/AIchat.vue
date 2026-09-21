<!-- 该组件用于 AI 对话：本地实现欢迎态与对话态的切换 -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useChatStore, type ChatMessage } from '../stores/chat'
import robotIcon from '../assets/AIchaticon/robot.svg' // AI 助手机器人图标
import userIcon from '../assets/layoutasideicon/ic_public_contacts.svg' // 用户头像图标

const route = useRoute()
const router = useRouter()
const chatStore = useChatStore()

const inputMessage = ref('') // 输入框内容
const listEndRef = ref<HTMLElement | null>(null) // 消息列表底部锚点，用于自动滚动
const suggestions = ['今天天气怎么样？', '解释一下什么是大模型', '推荐几个学习AI的网站'] // 欢迎页快捷问题

/** 当前打开的会话（欢迎态时为 null） */
const activeSession = computed(() =>
  chatStore.activeId ? chatStore.getSession(chatStore.activeId) ?? null : null,
)
/** 当前会话的消息列表，为空即欢迎态 */
const messages = computed<ChatMessage[]>(() => activeSession.value?.messages ?? [])

/** 有消息即视为对话态，用于切换欢迎页与消息列表 */
const hasConversation = computed(() => messages.value.length > 0)

/** 根据 URL 上的 id 切换当前会话，便于从会话管理页直接打开 */
watch(
  () => route.query.id,
  (id) => {
    chatStore.activeId = typeof id === 'string' && chatStore.getSession(id) ? id : null
  },
  { immediate: true },
)

/** 等待 DOM 更新后把列表滚到底部 */
async function scrollToBottom() {
  await nextTick()
  listEndRef.value?.scrollIntoView({ behavior: 'smooth' })
}

/** 生成本地演示回复；接入后端时替换为真实接口调用 */
function buildLocalReply(text: string) {
  return `已收到你的消息：「${text}」（本地演示回复）`
}

/**
 * 发送消息：没有当前会话时先新建，
 * 再依次写入用户消息与本地助手回复，并持久化到本地存储
 */
async function send(text: string = inputMessage.value) {
  const content = text.trim()
  if (!content) return

  let session = activeSession.value
  if (!session) {
    session = chatStore.createSession()
    router.replace({ query: { id: session.id } })
  }

  chatStore.appendMessage(session.id, { role: 'user', content })
  inputMessage.value = ''
  await scrollToBottom()

  chatStore.appendMessage(session.id, { role: 'assistant', content: buildLocalReply(content) })
  await scrollToBottom()
}

/** 点击快捷问题：直接发送 */
function useSuggestion(text: string) {
  send(text)
}

/** Enter 发送，Shift+Enter 换行 */
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    send()
  }
}

/** 新建会话：回到欢迎态，下一条消息会创建新的会话 */
function reset() {
  chatStore.activeId = null
  inputMessage.value = ''
  if (route.query.id) router.replace({ query: {} })
}
</script>

<template>
  <div class="chat">
    <!-- 对话态顶部：新建会话，回到欢迎页 -->
    <div v-if="hasConversation" class="toolbar">
      <button class="new-session" type="button" @click="reset">新会话</button>
    </div>

    <!-- 欢迎态：头像、标题与快捷问题 -->
    <div v-if="!hasConversation" class="welcome">
      <span class="avatar"><img src="../assets/AIchaticon/ic_gallery_discover.svg" alt="AI 助手" /></span>
      <h1 class="title">你好！我是你的AI助手，有什么可以帮你的？</h1>
      <div class="suggestions">
        <button
          v-for="suggestion in suggestions"
          :key="suggestion"
          class="suggestion"
          type="button"
          @click="useSuggestion(suggestion)"
        >
          {{ suggestion }}
        </button>
      </div>
    </div>

    <!-- 对话态：消息列表，用户气泡右对齐、助手气泡左对齐 -->
    <div v-else class="messages">
      <div
        v-for="(message, index) in messages"
        :key="index"
        class="message"
        :class="message.role"
      >
        <span v-if="message.role === 'assistant'" class="bubble-avatar assistant-avatar">
          <img :src="robotIcon" alt="AI 助手" />
        </span>
        <p class="bubble">{{ message.content }}</p>
        <span v-if="message.role === 'user'" class="bubble-avatar user-avatar">
          <img :src="userIcon" alt="用户" />
        </span>
      </div>
      <!-- 滚动锚点 -->
      <div ref="listEndRef"></div>
    </div>

    <!-- 输入区：两种状态共用 -->
    <div class="composer">
      <textarea
        v-model="inputMessage"
        class="input"
        rows="1"
        placeholder="输入你的问题…"
        @keydown="onKeydown"
      ></textarea>
      <button class="send" type="button" aria-label="发送" @click="send()">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 19V5M5 12l7-7 7 7"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </button>
    </div>
  </div>
</template>

<style scoped lang="scss">
/* 整体布局：纵向撑满视口，输入区固定在底部 */
.chat {
  display: flex;
  flex-direction: column;
  width: 100%;
  min-height: 100vh;
  max-width: 900px;
  margin: 0 auto;
  padding: 0 24px;
  box-sizing: border-box;
}

/* 对话态顶部工具栏 */
.toolbar {
  display: flex;
  justify-content: flex-end;
  padding-top: 16px;

  /* 新建会话按钮 */
  .new-session {
    border: 1px solid var(--border-color);
    border-radius: 999px;
    background-color: var(--bg-card);
    color: var(--text-secondary);
    font-size: 13px;
    line-height: 18px;
    padding: 6px 14px;
    cursor: pointer;
    transition:
      color 0.2s,
      border-color 0.2s;

    &:hover {
      color: var(--accent);
      border-color: var(--accent);
    }
  }
}

/* 欢迎态容器：居中展示 */
.welcome {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 24px;
  text-align: center;
  padding: 40px 0;
}

/* 欢迎态头像 */
.avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 65px;
  height: 65px;
  margin-top: 88px;
  border-radius: 20px;
  background-color: var(--accent-soft);
  box-sizing: border-box;

  img {
    width: 35px;
    height: 35px;
    object-fit: contain;
  }
}

/* 欢迎态标题 */
.title {
  max-width: 640px;
  margin: 0;
  font-family: 'Noto Serif SC', serif;
  font-size: 28px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--text-primary);
}

/* 快捷问题：胶囊按钮 */
.suggestions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;

  .suggestion {
    border: 1px solid var(--border-color);
    border-radius: 999px;
    background-color: var(--bg-card);
    color: var(--text-secondary);
    font-size: 14px;
    line-height: 20px;
    padding: 9px 18px;
    cursor: pointer;
    transition:
      color 0.2s,
      border-color 0.2s,
      background-color 0.2s;

    &:hover {
      color: var(--accent);
      border-color: var(--accent);
      background-color: var(--accent-active-bg);
    }
  }
}

/* 对话态消息列表 */
.messages {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 24px 0;

  .message {
    display: flex;
    align-items: flex-start;
    gap: 12px;

    /* 用户消息：右对齐、强调色气泡 */
    &.user {
      justify-content: flex-end;

      .bubble {
        background-color: var(--accent);
        color: var(--text-on-accent);
        border-radius: 18px 18px 4px 18px;
      }
    }

    /* 助手消息：左对齐、卡片色气泡 */
    &.assistant {
      .bubble {
        background-color: var(--bg-card);
        border: 1px solid var(--border-color);
        color: var(--text-primary);
        border-radius: 18px 18px 18px 4px;
      }
    }
  }

  /* 助手消息头像 */
  .bubble-avatar {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    flex-shrink: 0;
    border-radius: 10px;

    img {
      width: 18px;
      height: 18px;
      object-fit: contain;
    }

    /* AI 助手头像：强调色 */
    &.assistant-avatar {
      background-color: var(--accent-soft);

      img {
        filter: var(--icon-accent);
      }
    }

    /* 用户头像：柔和底色 + 次级色图标 */
    &.user-avatar {
      background-color: var(--bg-soft);

      img {
        filter: var(--icon-secondary);
      }
    }
  }

  /* 消息气泡通用样式 */
  .bubble {
    max-width: 70%;
    margin: 0;
    padding: 10px 16px;
    font-size: 15px;
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-word;
  }
}

/* 输入区容器 */
.composer {
  position: relative;
  height: 90px;
  margin: 0 0 24px;
  border: 1px solid var(--border-color);
  border-radius: 24px;
  background-color: var(--bg-card);
  box-sizing: border-box;
  overflow: hidden;
  transition: border-color 0.2s;

  &:focus-within {
    border-color: var(--accent);
  }

  /* 输入框 */
  .input {
    display: block;
    width: 100%;
    height: 90%;
    box-sizing: border-box;
    padding: 16px 64px 16px 18px;
    border: none;
    outline: none;
    resize: none;
    background: transparent;
    font-family: inherit;
    font-size: 15px;
    line-height: 1.5;
    color: var(--text-primary);
    text-align: left;

    &::placeholder {
      color: var(--text-placeholder);
    }
  }

  /* 发送按钮 */
  .send {
    position: absolute;
    right: 12px;
    bottom: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    border: none;
    border-radius: 50%;
    background-color: var(--accent);
    color: var(--text-on-accent);
    cursor: pointer;
    transition: background-color 0.2s;

    &:hover {
      background-color: var(--accent-strong);
    }

    svg {
      display: block;
    }
  }
}
</style>
