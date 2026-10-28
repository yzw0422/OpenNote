<!-- 该组件用于 AI 对话：本地实现欢迎态与对话态的切换 -->
<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { chatApi } from '@/api/chat'
import { useChatStore } from '../stores/chat'
import type { ChatSSEEvent } from '@/types'
import robotIcon from '../assets/AIchaticon/robot.svg' // AI 助手机器人图标
import userIcon from '../assets/layoutasideicon/ic_public_contacts.svg' // 用户头像图标

interface ThinkingItem {
  stage: string
  content: string
  details?: Record<string, unknown>
}

interface InterruptState {
  run_id: string
  payload?: Record<string, unknown>
}

const route = useRoute()
const router = useRouter()
const chatStore = useChatStore()

const inputMessage = ref('') // 输入框内容
const listEndRef = ref<HTMLElement | null>(null) // 消息列表底部锚点，用于自动滚动
const suggestions = ['今天天气怎么样？', '解释一下什么是大模型', '推荐几个学习AI的网站'] // 欢迎页快捷问题
/** 防止创建会话期间重复发送 */
const sending = ref(false)
/** 是否正在流式生成 */
const streaming = ref(false)
/** 思考过程事件 */
const thinkingEvents = ref<ThinkingItem[]>([])
/** 思考过程是否展开 */
const thinkingOpen = ref(true)
/** 最近一次错误提示 */
const errorMessage = ref('')
/** 待确认的工具调用 */
const interrupt = ref<InterruptState | null>(null)
/** 最近一次提问，用于失败重试 */
const lastQuery = ref('')
/** 当前请求控制器 */
let controller: AbortController | null = null

const STAGE_LABELS: Record<string, string> = {
  agentic_plan: '规划检索',
  query_entity_extraction: '抽取实体',
  local_retriever: '本地检索',
  answerability: '可答性评估',
  web_search: '联网搜索',
  evidence_fusion: '融合证据',
  context_ready: '上下文就绪',
  model_metrics: '模型调用',
  tool_start: '调用工具',
  tool_end: '工具完成',
}

/** 当前会话的消息列表，为空即欢迎态 */
const messages = computed(() => chatStore.messages)

/** 有消息即视为对话态，用于切换欢迎页与消息列表 */
const hasConversation = computed(() => messages.value.length > 0)

/** interrupt payload 的展示文案 */
const interruptDescription = computed(() => {
  const payload = interrupt.value?.payload
  const requests = payload?.action_requests
  if (Array.isArray(requests) && requests.length) {
    return requests
      .map((item) => {
        if (!item || typeof item !== 'object') return String(item)
        const request = item as Record<string, unknown>
        return (
          (request.description as string) ||
          (request.name as string) ||
          (request.tool as string) ||
          '工具执行需要你的确认'
        )
      })
      .join('\n')
  }
  return '该操作需要你的确认后才能继续。'
})

/** 根据 URL 上的 id 拉取对应会话历史；没有 id 则回到欢迎态 */
watch(
  () => route.query.id,
  async (id) => {
    // 新建会话后 router.replace 会再次触发 watch，此时会话已经打开，避免重复拉取
    if (typeof id === 'string' && id && id === chatStore.activeId) return

    cancelStream()
    resetTransientState()

    if (typeof id === 'string' && id) {
      const ok = await chatStore.openSession(id)
      if (!ok && route.query.id === id) router.replace({ query: {} })
      else if (ok) await restorePendingInterrupt(id)
    } else {
      chatStore.startNewSession()
    }
  },
  { immediate: true },
)

onUnmounted(cancelStream)

/** 刷新/切换会话后，从后端恢复仍在等待审批的中断卡片 */
async function restorePendingInterrupt(sessionId: string) {
  try {
    const info = await chatApi.getPending(sessionId)
    if (!info?.run_id || info.active === false) return
    if (chatStore.activeId !== sessionId || route.query.id !== sessionId) return
    interrupt.value = { run_id: info.run_id, payload: info.payload }
    errorMessage.value = ''
  } catch {
    // 获取待审批信息失败时保持普通会话展示
  }
}

/** 等待 DOM 更新后把列表滚到底部 */
async function scrollToBottom() {
  await nextTick()
  listEndRef.value?.scrollIntoView({ behavior: 'smooth' })
}

/** 重置与单次回答相关的临时状态 */
function resetTransientState() {
  thinkingEvents.value = []
  thinkingOpen.value = true
  errorMessage.value = ''
  interrupt.value = null
  lastQuery.value = ''
}

/** 取消当前流式请求 */
function cancelStream() {
  controller?.abort()
  controller = null
  streaming.value = false
}

/** 判断是否为主动取消 */
function isAbortError(error: unknown) {
  return error instanceof DOMException && error.name === 'AbortError'
}

/** 展示思考阶段名称 */
function stageLabel(stage: string) {
  return STAGE_LABELS[stage] ?? stage
}

/** 追加一条 thinking 事件，并限制最大条数 */
function pushThinking(event: Extract<ChatSSEEvent, { type: 'thinking' }>) {
  const item: ThinkingItem = {
    stage: event.stage ?? 'thinking',
    content: event.content ?? '',
    details: event.details,
  }
  const last = thinkingEvents.value[thinkingEvents.value.length - 1]
  if (last && last.stage === item.stage && last.content === item.content) return
  thinkingEvents.value.push(item)
  if (thinkingEvents.value.length > 50) thinkingEvents.value.shift()
}

/** 后端返回的 session_id 与当前不一致时同步到 URL */
function syncSessionId(sessionId?: string) {
  if (!sessionId || chatStore.activeId === sessionId) return
  chatStore.activeId = sessionId
  void router.replace({ query: { id: sessionId } })
  void chatStore.loadSessions()
}

/** 取最后一条助手消息内容，作为流式输出的起始文本 */
function currentAssistantText() {
  const last = chatStore.messages[chatStore.messages.length - 1]
  return last?.role === 'assistant' ? last.content : ''
}

/**
 * 执行一次流式请求。
 * onEvent 统一处理 response/thinking/interrupt/error/done，
 * answer 作为累积文本写入最后一条助手消息。
 */
async function runStream(
  sessionId: string,
  runner: (handlers: { onEvent: (event: ChatSSEEvent) => void }, signal: AbortSignal) => Promise<void>,
) {
  cancelStream()
  const current = new AbortController()
  controller = current
  streaming.value = true
  errorMessage.value = ''
  interrupt.value = null

  let answer = currentAssistantText()

  try {
    await runner(
      {
        onEvent(event) {
          if (current.signal.aborted) return

          if (event.type === 'thinking') {
            pushThinking(event)
            return
          }

          if (event.type === 'response') {
            syncSessionId(event.session_id)
            if (event.content) {
              answer += event.content
              chatStore.updateLastMessage(answer)
              void scrollToBottom()
            }
            return
          }

          if (event.type === 'interrupt') {
            interrupt.value = { run_id: event.run_id, payload: event.payload }
            void scrollToBottom()
            return
          }

          if (event.type === 'error') {
            if (event.content === 'PENDING_EXISTS') {
              errorMessage.value = '当前会话还有待审批的操作，请先处理审批。'
              chatStore.updateLastMessage('当前会话有待审批操作，请先处理。')
              interrupt.value = null
              void restorePendingInterrupt(sessionId)
              return
            }
            if (event.content === 'RESUME_MISMATCH') {
              errorMessage.value = '审批状态已失效，请刷新会话后重试。'
              return
            }
            errorMessage.value = event.content || '生成失败，请稍后重试'
            if (!answer) chatStore.updateLastMessage('生成失败，请稍后重试。')
            return
          }

          if (event.type === 'done') {
            syncSessionId(event.session_id)
          }
        },
      },
      current.signal,
    )
  } catch (error) {
    if (!isAbortError(error) && !current.signal.aborted) {
      errorMessage.value = error instanceof Error ? error.message : '请求失败，请稍后重试'
      if (!answer) chatStore.updateLastMessage('网络异常，请稍后重试。')
    }
  } finally {
    if (controller === current) {
      controller = null
      streaming.value = false
    }
    await scrollToBottom()
    chatStore.touchSession(sessionId, { updated_at: new Date().toISOString() })
    void chatStore.loadSessions()
  }
}

/** 发送一条消息：必要时先创建会话，再发起流式问答 */
async function send(text: string = inputMessage.value) {
  const content = text.trim()
  if (!content || sending.value || streaming.value) return

  sending.value = true
  try {
    let sessionId = chatStore.activeId
    if (!sessionId) {
      sessionId = await chatStore.createSession()
      await router.replace({ query: { id: sessionId } })
    }

    lastQuery.value = content
    thinkingEvents.value = []
    thinkingOpen.value = true
    errorMessage.value = ''
    interrupt.value = null

    chatStore.appendMessage({ role: 'user', content })
    chatStore.appendMessage({ role: 'assistant', content: '' })
    inputMessage.value = ''
    await scrollToBottom()

    await runStream(sessionId, (handlers, signal) =>
      chatApi.queryStream({ query: content, session_id: sessionId }, handlers, signal),
    )
  } catch (error) {
    alert(error instanceof Error ? error.message : '发送失败')
  } finally {
    sending.value = false
  }
}

/** 停止生成 */
function stopStreaming() {
  const last = chatStore.messages[chatStore.messages.length - 1]
  if (last?.role === 'assistant' && !last.content) {
    chatStore.updateLastMessage('已停止生成。')
  }
  cancelStream()
}

/** 失败重试：复用最后一条空的助手消息，不重复插入用户消息 */
async function retryLast() {
  const sessionId = chatStore.activeId
  if (!sessionId || !lastQuery.value || streaming.value) return
  chatStore.updateLastMessage('')
  thinkingEvents.value = []
  thinkingOpen.value = true
  errorMessage.value = ''
  interrupt.value = null
  await runStream(sessionId, (handlers, signal) =>
    chatApi.queryStream({ query: lastQuery.value, session_id: sessionId }, handlers, signal),
  )
}

/** 审批中断：批准或拒绝后继续流式输出 */
async function resumeInterrupt(decision: 'approve' | 'reject') {
  const currentInterrupt = interrupt.value
  const sessionId = chatStore.activeId
  if (!currentInterrupt || !sessionId || streaming.value) return

  interrupt.value = null
  errorMessage.value = ''
  await runStream(sessionId, (handlers, signal) =>
    chatApi.resumeStream(
      { session_id: sessionId, decisions: [{ type: decision }] },
      handlers,
      signal,
    ),
  )
  if (!interrupt.value && errorMessage.value) {
    await restorePendingInterrupt(sessionId)
  }
}

/** 点击快捷问题：直接发送 */
function useSuggestion(text: string) {
  void send(text)
}

/** Enter 发送，Shift+Enter 换行 */
function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void send()
  }
}

/** 新建会话：回到欢迎态，下一条消息会创建新的会话 */
function reset() {
  cancelStream()
  resetTransientState()
  chatStore.startNewSession()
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

    <!-- 历史加载中 -->
    <div v-if="chatStore.historyLoading" class="history-loading">
      <span class="spinner" aria-hidden="true"></span>
      正在加载会话…
    </div>

    <!-- 欢迎态：头像、标题与快捷问题 -->
    <div v-else-if="!hasConversation" class="welcome">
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
      <!-- 思考过程：流式期间实时追加，可折叠 -->
      <div v-if="thinkingEvents.length" class="thinking">
        <button
          class="thinking-head"
          type="button"
          :aria-expanded="thinkingOpen"
          @click="thinkingOpen = !thinkingOpen"
        >
          <span class="thinking-status" :class="{ active: streaming }"></span>
          <span class="thinking-title">思考过程</span>
          <span class="thinking-count">{{ thinkingEvents.length }}</span>
          <svg
            class="chevron"
            :class="{ open: thinkingOpen }"
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
          >
            <path
              d="m6 9 6 6 6-6"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
        <div v-if="thinkingOpen" class="thinking-list">
          <div v-for="(item, index) in thinkingEvents" :key="index" class="thinking-item">
            <span class="thinking-stage">{{ stageLabel(item.stage) }}</span>
            <p class="thinking-content">{{ item.content }}</p>
          </div>
        </div>
      </div>

      <div
        v-for="(message, index) in messages"
        :key="index"
        class="message"
        :class="message.role"
      >
        <span v-if="message.role === 'assistant'" class="bubble-avatar assistant-avatar">
          <img :src="robotIcon" alt="AI 助手" />
        </span>
        <p v-if="message.content" class="bubble">{{ message.content }}</p>
        <p
          v-else-if="streaming && index === messages.length - 1"
          class="bubble typing"
          aria-label="AI 正在回答"
        >
          <span></span><span></span><span></span>
        </p>
        <span v-if="message.role === 'user'" class="bubble-avatar user-avatar">
          <img :src="userIcon" alt="用户" />
        </span>
      </div>

      <!-- 工具执行审批 -->
      <div v-if="interrupt" class="interrupt-card">
        <p class="interrupt-title">工具执行需要你的确认</p>
        <p class="interrupt-desc">{{ interruptDescription }}</p>
        <div class="interrupt-actions">
          <button
            type="button"
            class="interrupt-btn reject"
            :disabled="streaming"
            @click="resumeInterrupt('reject')"
          >
            拒绝
          </button>
          <button
            type="button"
            class="interrupt-btn approve"
            :disabled="streaming"
            @click="resumeInterrupt('approve')"
          >
            批准
          </button>
        </div>
      </div>

      <!-- 滚动锚点 -->
      <div ref="listEndRef"></div>
    </div>

    <!-- 错误提示 -->
    <div v-if="errorMessage" class="chat-error">
      <span>{{ errorMessage }}</span>
      <button v-if="lastQuery && !streaming" type="button" @click="retryLast">重试</button>
    </div>

    <!-- 输入区：两种状态共用 -->
    <div class="composer">
      <textarea
        v-model="inputMessage"
        class="input"
        rows="1"
        :placeholder="streaming ? 'AI 正在回答，可点击右侧停止…' : '输入你的问题…'"
        :disabled="chatStore.historyLoading || sending"
        @keydown="onKeydown"
      ></textarea>
      <button
        v-if="streaming"
        class="send stop"
        type="button"
        aria-label="停止生成"
        @click="stopStreaming"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor" />
        </svg>
      </button>
      <button
        v-else
        class="send"
        type="button"
        aria-label="发送"
        :disabled="chatStore.historyLoading || sending"
        @click="send()"
      >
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

/* 会话历史加载中 */
.history-loading {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 14px;
  color: var(--text-muted);
}

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid var(--border-color);
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: chat-spin 0.8s linear infinite;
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

/* 思考过程面板 */
.thinking {
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-soft);
  overflow: hidden;

  .thinking-head {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 10px 14px;
    border: none;
    background: transparent;
    color: var(--text-secondary);
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 13px;
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
    }
  }

  .thinking-status {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background-color: var(--text-muted);

    &.active {
      background-color: var(--accent);
      animation: thinking-pulse 1.1s ease-in-out infinite;
    }
  }

  .thinking-title {
    font-weight: 500;
  }

  .thinking-count {
    padding: 0 7px;
    border-radius: 999px;
    background-color: var(--bg-hover);
    font-size: 11px;
    line-height: 18px;
    color: var(--text-muted);
  }

  .chevron {
    margin-left: auto;
    transition: transform 0.2s;
    transform: rotate(-90deg);

    &.open {
      transform: rotate(0);
    }
  }

  .thinking-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 0 14px 12px;
    max-height: 220px;
    overflow-y: auto;
  }

  .thinking-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 12px;
    line-height: 1.5;
  }

  .thinking-stage {
    flex-shrink: 0;
    padding: 1px 7px;
    border-radius: 6px;
    background-color: var(--accent-soft);
    color: var(--accent);
  }

  .thinking-content {
    margin: 0;
    color: var(--text-secondary);
    word-break: break-word;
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

  /* 等待首帧时的输入中动画 */
  .bubble.typing {
    display: flex;
    align-items: center;
    gap: 4px;
    min-height: 22px;

    span {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background-color: var(--text-muted);
      animation: typing-bounce 1.2s ease-in-out infinite;

      &:nth-child(2) {
        animation-delay: 0.15s;
      }

      &:nth-child(3) {
        animation-delay: 0.3s;
      }
    }
  }

  /* 工具执行审批卡片 */
  .interrupt-card {
    padding: 16px;
    border: 1px solid var(--accent);
    border-radius: 12px;
    background-color: var(--accent-soft);
    font-family: 'Noto Sans SC', sans-serif;
  }

  .interrupt-title {
    margin: 0 0 6px;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .interrupt-desc {
    margin: 0;
    font-size: 13px;
    line-height: 1.6;
    color: var(--text-secondary);
    white-space: pre-wrap;
    word-break: break-word;
  }

  .interrupt-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 12px;
  }

  .interrupt-btn {
    padding: 6px 16px;
    border-radius: 8px;
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 13px;
    cursor: pointer;
    transition:
      background-color 0.2s,
      opacity 0.2s;

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }

    &.reject {
      border: 1px solid var(--border-color);
      background: transparent;
      color: var(--text-secondary);

      &:hover:not(:disabled) {
        background-color: var(--bg-hover);
      }
    }

    &.approve {
      border: none;
      background-color: var(--accent);
      color: var(--text-on-accent);

      &:hover:not(:disabled) {
        background-color: var(--accent-strong);
      }
    }
  }
}

/* 错误提示 */
.chat-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  padding: 10px 14px;
  border: 1px solid var(--danger);
  border-radius: 10px;
  background-color: rgba(245, 108, 108, 0.1);
  color: var(--danger);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 13px;

  button {
    flex-shrink: 0;
    padding: 4px 12px;
    border: 1px solid currentColor;
    border-radius: 6px;
    background: transparent;
    color: inherit;
    font-size: 12px;
    cursor: pointer;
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

    &:disabled {
      opacity: 0.6;
      cursor: not-allowed;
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

    &:hover:not(:disabled) {
      background-color: var(--accent-strong);
    }

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }

    svg {
      display: block;
    }

    &.stop {
      background-color: var(--danger);

      &:hover {
        background-color: #d9534f;
      }
    }
  }
}

@keyframes chat-spin {
  to {
    transform: rotate(360deg);
  }
}

@keyframes thinking-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.35;
  }
}

@keyframes typing-bounce {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.5;
  }
  30% {
    transform: translateY(-4px);
    opacity: 1;
  }
}
</style>
