<!-- 该组件用于 AI 对话：本地实现欢迎态与对话态的切换 -->
<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { chatApi } from '@/api/chat'
import ChatEvidenceImages from '@/components/chat/ChatEvidenceImages.vue'
import { useChatStore } from '../stores/chat'
import type { ChatMessage } from '../stores/chat'
import { markdownToHtml } from '@/utils/markdown'
import type { ChatSSEEvent, ChatTimelineEvent, PreRetrievalMode } from '@/types'
import openNoteLogo from '../assets/AIchaticon/opennote-ai-logo.png'
import userIcon from '../assets/layoutasideicon/ic_public_contacts.svg' // 用户头像图标

interface ThinkingItem {
  stage: string
  content: string
  details?: Record<string, unknown>
}

interface ActivityEvent {
  id: number
  kind: 'thinking' | 'response'
  stage?: string
  content: string
  details?: Record<string, unknown>
}

interface ToolCardItem {
  key: string
  tool: string
  status: 'running' | 'success' | 'error'
  input?: unknown
  output?: unknown
  error?: string
}

type TimelineEntry =
  | { kind: 'thought'; key: string; items: ThinkingItem[] }
  | { kind: 'tool'; key: string; tool: ToolCardItem }
  | { kind: 'response'; key: string; content: string }

interface InterruptState {
  run_id: string
  payload?: Record<string, unknown>
}

const route = useRoute()
const router = useRouter()
const chatStore = useChatStore()

const inputMessage = ref('') // 输入框内容
const listEndRef = ref<HTMLElement | null>(null) // 消息列表底部锚点，用于自动滚动
const welcomeCases = [
  {
    tag: '笔记复盘',
    title: '串起项目进展',
    prompt: '梳理“项目复盘”相关笔记，汇总进展、风险与下一步待办。',
  },
  {
    tag: '图文取证',
    title: '从图表里找答案',
    prompt: '找出知识库中含关键图表的页面，概括数据并带我看原图。',
  },
  {
    tag: '知识关联',
    title: '发现记录之间的连接',
    prompt: '把提到同一主题的笔记和文档串起来，说明它们如何关联。',
  },
  {
    tag: '每日回顾',
    title: '把今天的笔记复习完',
    prompt: '根据今日回顾任务生成 3 道复习题，并标出对应的原笔记。',
  },
] // 欢迎页 OpenNote 专属案例
const PRE_RETRIEVAL_STORAGE_KEY = 'opennote.pre_retrieval_mode'
const WEB_SEARCH_STORAGE_KEY = 'opennote.web_search_enabled'

function loadPreRetrievalMode(): PreRetrievalMode {
  try {
    return localStorage.getItem(PRE_RETRIEVAL_STORAGE_KEY) === 'pre_retrieval'
      ? 'pre_retrieval'
      : 'on_demand'
  } catch {
    return 'on_demand'
  }
}

/** 默认按需检索；用户选择写入本地偏好，后续请求显式携带该模式 */
const preRetrievalMode = ref<PreRetrievalMode>(loadPreRetrievalMode())

function loadWebSearchEnabled(): boolean {
  try {
    return localStorage.getItem(WEB_SEARCH_STORAGE_KEY) === 'true'
  } catch {
    return false
  }
}

/** 联网兜底默认关闭，只有用户明确开启后才允许 RAG 把查询发往外部搜索 */
const webSearchEnabled = ref(loadWebSearchEnabled())
/** 防止创建会话期间重复发送 */
const sending = ref(false)
/** 是否正在流式生成 */
const streaming = ref(false)
/** 单轮 Agent 事件，严格按 SSE 到达顺序保存思考和回答片段 */
const activityEvents = ref<ActivityEvent[]>([])
let activitySequence = 0
/** 思考过程是否展开 */
const thinkingOpen = ref(true)
/** 已手动收起的工具卡，按 tool_call_id 独立管理 */
const collapsedToolCards = ref<Set<string>>(new Set())
/** 当前正在使用时间线展示的助手消息下标 */
const liveTimelineMessageIndex = ref<number | null>(null)
/** 最近一次错误提示 */
const errorMessage = ref('')
/** 待确认的工具调用 */
const interrupt = ref<InterruptState | null>(null)
/** 最近一次提问，用于失败重试 */
const lastQuery = ref('')
/** 当前请求控制器 */
let controller: AbortController | null = null

watch(preRetrievalMode, (mode) => {
  try {
    localStorage.setItem(PRE_RETRIEVAL_STORAGE_KEY, mode)
  } catch {
    // 浏览器禁用存储时仍保持本次页面内选择
  }
})

watch(webSearchEnabled, (enabled) => {
  try {
    localStorage.setItem(WEB_SEARCH_STORAGE_KEY, String(enabled))
  } catch {
    // 浏览器禁用存储时仅保留本次页面内选择
  }
})

const STAGE_LABELS: Record<string, string> = {
  agentic_plan: '规划检索',
  agent_thinking: '分析问题',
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

const isToolStage = (stage: string) =>
  stage === 'tool_start' || stage === 'tool_end' || stage === 'tool_error'

/** 将原始事件整理成保持到达顺序的时间线；连续回答片段合并为同一段 Markdown */
function buildTimelineEntries(events: ActivityEvent[]): TimelineEntry[] {
  const entries: TimelineEntry[] = []
  const toolsByRunId = new Map<string, ToolCardItem>()
  const toolsByName = new Map<string, ToolCardItem>()
  const toolsByKey = new Map<string, ToolCardItem>()

  events.forEach((event) => {
    if (event.kind === 'response') {
      const last = entries[entries.length - 1]
      if (last?.kind === 'response') {
        last.content += event.content
      } else if (event.content) {
        entries.push({ kind: 'response', key: `response-${event.id}`, content: event.content })
      }
      return
    }

    const stage = event.stage ?? 'thinking'
    if (!isToolStage(stage)) {
      const last = entries[entries.length - 1]
      const thought: ThinkingItem = {
        stage,
        content: event.content,
        details: event.details,
      }
      if (last?.kind === 'thought') {
        const previous = last.items[last.items.length - 1]
        if (!previous || previous.stage !== thought.stage || previous.content !== thought.content) {
          last.items.push(thought)
        }
      } else {
        entries.push({
          kind: 'thought',
          key: `thought-${event.id}`,
          items: [thought],
        })
      }
      return
    }

    const details = event.details ?? {}
    const tool =
      typeof details.tool === 'string' && details.tool
        ? details.tool
        : event.content || 'unknown_tool'
    const toolCallId =
      typeof details.tool_call_id === 'string' && details.tool_call_id
        ? details.tool_call_id
        : typeof details.tool_run_id === 'string' && details.tool_run_id
          ? details.tool_run_id
          : undefined
    const key = toolCallId ? `${tool}:${toolCallId}` : `${tool}:${event.id}`

    if (stage === 'tool_start') {
      const toolCard: ToolCardItem = {
        key,
        tool,
        status: 'running',
        input: details.tool_input,
      }
      entries.push({ kind: 'tool', key: `tool-entry-${event.id}`, tool: toolCard })
      toolsByKey.set(key, toolCard)
      toolsByName.set(tool, toolCard)
      if (toolCallId) toolsByRunId.set(key, toolCard)
      return
    }

    const toolCard =
      (toolCallId ? toolsByRunId.get(key) : undefined) ??
      toolsByKey.get(key) ??
      toolsByName.get(tool)
    if (!toolCard) {
      const completedCard: ToolCardItem = {
        key,
        tool,
        status: stage === 'tool_error' ? 'error' : 'success',
      }
      if (stage === 'tool_error') {
        completedCard.error =
          typeof details.error === 'string' ? details.error : event.content || '工具执行失败'
      } else {
        completedCard.output = details.tool_output
      }
      entries.push({
        kind: 'tool',
        key: `tool-entry-${event.id}`,
        tool: completedCard,
      })
      return
    }

    if (stage === 'tool_error') {
      toolCard.status = 'error'
      toolCard.error =
        typeof details.error === 'string' ? details.error : event.content || '工具执行失败'
    } else {
      toolCard.status = 'success'
      toolCard.output = details.tool_output
    }
    toolsByName.delete(tool)
  })

  return entries
}

function activityEventsFromTimeline(timeline?: ChatTimelineEvent[]): ActivityEvent[] {
  return (timeline ?? []).map((event, index) => ({
    id: event.seq ?? index + 1,
    kind: event.type,
    stage: event.stage,
    content: event.content ?? '',
    details: event.details,
  }))
}

const timelineEntries = computed(() => buildTimelineEntries(activityEvents.value))

function messageTimelineEntries(message: ChatMessage, index: number): TimelineEntry[] {
  if (index === liveTimelineMessageIndex.value) return timelineEntries.value
  return buildTimelineEntries(activityEventsFromTimeline(message.timeline))
}

/**
 * 请求尚未产生事件，或最新事件仍是思考/工具阶段时，才视为 AI 正在思考。
 * 回答 token 开始输出后动画停下；后续再次调用工具时会自动恢复。
 */
const isThinkingActive = computed(() => {
  if (!streaming.value) return false
  const latest = activityEvents.value[activityEvents.value.length - 1]
  return !latest || latest.kind === 'thinking'
})

function isMessageThinking(messageIndex: number) {
  return messageIndex === liveTimelineMessageIndex.value && isThinkingActive.value
}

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
  activityEvents.value = []
  activitySequence = 0
  thinkingOpen.value = true
  collapsedToolCards.value = new Set()
  liveTimelineMessageIndex.value = null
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

function toolStatusLabel(status: ToolCardItem['status']) {
  if (status === 'running') return '运行中'
  if (status === 'error') return '失败'
  return '已完成'
}

function isToolCardOpen(key: string) {
  return !collapsedToolCards.value.has(key)
}

function toggleToolCard(key: string) {
  const next = new Set(collapsedToolCards.value)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  collapsedToolCards.value = next
}

function formatToolPayload(value: unknown) {
  if (value === undefined || value === null || value === '') return '未提供'
  if (typeof value === 'string') return value.length > 2000 ? `${value.slice(0, 2000)}…` : value
  try {
    const text = JSON.stringify(value, null, 2)
    return text.length > 2000 ? `${text.slice(0, 2000)}…` : text
  } catch {
    return String(value)
  }
}

/** 追加一条 thinking 事件，并限制最大条数 */
function pushThinking(event: Extract<ChatSSEEvent, { type: 'thinking' }>) {
  const item: ActivityEvent = {
    id: ++activitySequence,
    kind: 'thinking',
    stage: event.stage ?? 'thinking',
    content: event.content ?? '',
    details: event.details,
  }
  const last = activityEvents.value[activityEvents.value.length - 1]
  if (last && last.stage === item.stage && last.content === item.content) return
  activityEvents.value.push(item)
  if (activityEvents.value.length > 120) activityEvents.value.shift()
}

/** 记录一段模型输出；连续输出块会在时间线中合并 */
function pushResponse(content: string) {
  if (!content) return
  activityEvents.value.push({
    id: ++activitySequence,
    kind: 'response',
    content,
  })
}

function currentTimelineSnapshot(): ChatTimelineEvent[] {
  const timeline: ChatTimelineEvent[] = []
  activityEvents.value.forEach((event) => {
    if (event.kind === 'response') {
      const last = timeline[timeline.length - 1]
      if (last?.type === 'response') {
        last.content = `${last.content ?? ''}${event.content}`
      } else {
        timeline.push({ type: 'response', content: event.content })
      }
      return
    }
    timeline.push({
      type: 'thinking',
      stage: event.stage,
      content: event.content,
      details: event.details,
    })
  })
  return timeline.map((event, index) => ({ ...event, seq: index + 1 }))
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
  runner: (
    handlers: { onEvent: (event: ChatSSEEvent) => void },
    signal: AbortSignal,
  ) => Promise<void>,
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
              pushResponse(event.content)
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
              pushResponse('当前会话有待审批操作，请先处理。')
              interrupt.value = null
              void restorePendingInterrupt(sessionId)
              return
            }
            if (event.content === 'RESUME_MISMATCH') {
              errorMessage.value = '审批状态已失效，请刷新会话后重试。'
              return
            }
            errorMessage.value = event.content || '生成失败，请稍后重试'
            if (!answer) {
              chatStore.updateLastMessage('生成失败，请稍后重试。')
              pushResponse('生成失败，请稍后重试。')
            }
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
      if (!answer) {
        chatStore.updateLastMessage('网络异常，请稍后重试。')
        pushResponse('网络异常，请稍后重试。')
      }
    }
  } finally {
    if (controller === current) {
      controller = null
      streaming.value = false
    }
    chatStore.setLastMessageTimeline(currentTimelineSnapshot())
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
    activityEvents.value = []
    activitySequence = 0
    thinkingOpen.value = true
    collapsedToolCards.value = new Set()
    errorMessage.value = ''
    interrupt.value = null

    chatStore.appendMessage({ role: 'user', content })
    chatStore.appendMessage({ role: 'assistant', content: '' })
    liveTimelineMessageIndex.value = chatStore.messages.length - 1
    inputMessage.value = ''
    await scrollToBottom()

    await runStream(sessionId, (handlers, signal) =>
      chatApi.queryStream(
        {
          query: content,
          session_id: sessionId,
          pre_retrieval_mode: preRetrievalMode.value,
          web_search_enabled: webSearchEnabled.value,
        },
        handlers,
        signal,
      ),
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
    pushResponse('已停止生成。')
  }
  cancelStream()
}

/** 失败重试：复用最后一条空的助手消息，不重复插入用户消息 */
async function retryLast() {
  const sessionId = chatStore.activeId
  if (!sessionId || !lastQuery.value || streaming.value) return
  chatStore.updateLastMessage('')
  chatStore.setLastMessageTimeline([])
  activityEvents.value = []
  activitySequence = 0
  thinkingOpen.value = true
  collapsedToolCards.value = new Set()
  liveTimelineMessageIndex.value = chatStore.messages.length - 1
  errorMessage.value = ''
  interrupt.value = null
  await runStream(sessionId, (handlers, signal) =>
    chatApi.queryStream(
      {
        query: lastQuery.value,
        session_id: sessionId,
        pre_retrieval_mode: preRetrievalMode.value,
        web_search_enabled: webSearchEnabled.value,
      },
      handlers,
      signal,
    ),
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

    <!-- 欢迎态：OpenNote 品牌介绍与可点击案例 -->
    <div v-else-if="!hasConversation" class="welcome">
      <div class="welcome-intro">
        <span class="avatar">
          <img :src="openNoteLogo" alt="OpenNote" />
        </span>
        <span class="eyebrow">OpenNote · 你的知识问答搭档</span>
      </div>
      <h1 class="title">
        <span>让每一篇记录，</span>
        <strong>都能接着回答你。</strong>
      </h1>
      <p class="subtitle">从笔记、知识库和关系图谱中寻找依据，把答案、原图和出处一起带回来。</p>
      <div class="case-heading">
        <span>从一个 OpenNote 案例开始</span>
        <span class="case-heading-hint">点击即可提问</span>
      </div>
      <div class="welcome-cases">
        <button
          v-for="(item, index) in welcomeCases"
          :key="item.tag"
          class="welcome-case"
          type="button"
          @click="useSuggestion(item.prompt)"
        >
          <span class="case-index">{{ String(index + 1).padStart(2, '0') }}</span>
          <span class="case-copy">
            <span class="case-meta">{{ item.tag }}</span>
            <strong>{{ item.title }}</strong>
            <span class="case-prompt">{{ item.prompt }}</span>
          </span>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M7 17 17 7M8 7h9v9"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
      </div>
    </div>

    <!-- 对话态：消息列表，用户气泡右对齐、助手气泡左对齐 -->
    <div v-else class="messages">
      <template v-for="(message, index) in messages" :key="index">
        <!-- 当前 Agent 轮次：思考、工具和回答片段按事件顺序组成时间线 -->
        <div
          v-if="
            message.role === 'assistant' &&
            (index === liveTimelineMessageIndex || Boolean(message.timeline?.length))
          "
          class="message assistant"
        >
          <span class="bubble-avatar assistant-avatar">
            <img :src="openNoteLogo" alt="OpenNote" />
          </span>
          <div class="agent-timeline">
            <template v-for="entry in messageTimelineEntries(message, index)" :key="entry.key">
              <div v-if="entry.kind === 'thought'" class="thinking">
                <button
                  class="thinking-head"
                  :class="{ active: isMessageThinking(index) }"
                  type="button"
                  :aria-expanded="thinkingOpen"
                  @click="thinkingOpen = !thinkingOpen"
                >
                  <span
                    class="thinking-status"
                    :class="{ active: isMessageThinking(index) }"
                    aria-hidden="true"
                  ></span>
                  <span class="thinking-title">
                    {{ isMessageThinking(index) ? '正在思考' : '思考过程' }}
                  </span>
                  <span
                    v-if="isMessageThinking(index)"
                    class="thinking-ellipsis"
                    aria-hidden="true"
                  >
                    <i></i><i></i><i></i>
                  </span>
                  <span class="thinking-count">{{ entry.items.length }}</span>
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
                  <div
                    v-for="(item, itemIndex) in entry.items"
                    :key="itemIndex"
                    class="thinking-item"
                    :class="{
                      current: isMessageThinking(index) && itemIndex === entry.items.length - 1,
                    }"
                  >
                    <span class="thinking-stage">{{ stageLabel(item.stage) }}</span>
                    <div class="thinking-main">
                      <p class="thinking-content">{{ item.content }}</p>
                      <ChatEvidenceImages :details="item.details" />
                    </div>
                  </div>
                </div>
              </div>

              <article v-else-if="entry.kind === 'tool'" class="tool-card">
                <button
                  type="button"
                  class="tool-card-head"
                  :aria-expanded="isToolCardOpen(entry.tool.key)"
                  @click="toggleToolCard(entry.tool.key)"
                >
                  <span class="tool-name">
                    <span class="tool-icon" aria-hidden="true">⌘</span>
                    {{ entry.tool.tool }}
                  </span>
                  <span class="tool-head-right">
                    <span class="tool-status" :class="entry.tool.status">
                      {{ toolStatusLabel(entry.tool.status) }}
                    </span>
                    <svg
                      class="tool-chevron"
                      :class="{ open: isToolCardOpen(entry.tool.key) }"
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
                  </span>
                </button>
                <div v-if="isToolCardOpen(entry.tool.key)" class="tool-card-body">
                  <div v-if="entry.tool.input !== undefined" class="tool-section">
                    <span class="tool-section-label">输入</span>
                    <pre>{{ formatToolPayload(entry.tool.input) }}</pre>
                  </div>
                  <div v-if="entry.tool.output !== undefined" class="tool-section">
                    <span class="tool-section-label">输出</span>
                    <pre>{{ formatToolPayload(entry.tool.output) }}</pre>
                  </div>
                  <div v-if="entry.tool.error" class="tool-section error">
                    <span class="tool-section-label">错误</span>
                    <pre>{{ entry.tool.error }}</pre>
                  </div>
                </div>
              </article>

              <div
                v-else
                class="bubble markdown-body timeline-response"
                v-html="markdownToHtml(entry.content)"
              ></div>
            </template>
            <p
              v-if="
                streaming &&
                index === liveTimelineMessageIndex &&
                !messageTimelineEntries(message, index).length
              "
              class="bubble typing"
              aria-label="AI 正在回答"
            >
              <span></span><span></span><span></span>
            </p>
          </div>
        </div>

        <!-- 已完成的历史轮次使用普通消息气泡 -->
        <div v-else class="message" :class="message.role">
          <span v-if="message.role === 'assistant'" class="bubble-avatar assistant-avatar">
            <img :src="openNoteLogo" alt="OpenNote" />
          </span>
          <div
            v-if="message.content && message.role === 'assistant'"
            class="bubble markdown-body"
            v-html="markdownToHtml(message.content)"
          ></div>
          <p v-else-if="message.content" class="bubble">{{ message.content }}</p>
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
      </template>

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
      <div class="composer-options">
        <div class="retrieval-mode-switch" role="group" aria-label="前置检索模式">
          <span class="retrieval-mode-label">检索模式</span>
          <button
            type="button"
            :class="{ active: preRetrievalMode === 'on_demand' }"
            :aria-pressed="preRetrievalMode === 'on_demand'"
            :disabled="streaming || sending"
            title="不预先运行检索，由 AI 在需要时调用检索工具（默认）"
            @click="preRetrievalMode = 'on_demand'"
          >
            按需
          </button>
          <button
            type="button"
            :class="{ active: preRetrievalMode === 'pre_retrieval' }"
            :aria-pressed="preRetrievalMode === 'pre_retrieval'"
            :disabled="streaming || sending"
            title="每次回答前先运行 Agentic RAG 检索"
            @click="preRetrievalMode = 'pre_retrieval'"
          >
            前置
          </button>
        </div>
        <button
          class="web-search-toggle"
          type="button"
          :class="{ active: webSearchEnabled }"
          :aria-pressed="webSearchEnabled"
          :disabled="streaming || sending"
          title="允许在本地证据不足时把查询发送到外部搜索；默认关闭"
          @click="webSearchEnabled = !webSearchEnabled"
        >
          联网兜底 · {{ webSearchEnabled ? '开' : '关' }}
        </button>
      </div>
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
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 32px 0 24px;
}

.welcome-intro {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

/* 欢迎态头像 */
.avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 70px;
  height: 60px;
  padding: 3px;
  border: 1px solid color-mix(in srgb, var(--accent) 22%, var(--border-color));
  border-radius: 17px;
  background: #fff;
  box-sizing: border-box;
  box-shadow: 0 10px 28px color-mix(in srgb, var(--accent) 12%, transparent);

  img {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: contain;
  }
}

.eyebrow {
  color: var(--text-secondary);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  font-weight: 500;
  letter-spacing: 0.08em;
}

/* 欢迎态标题 */
.title {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-width: 640px;
  margin: 16px 0 0;
  font-family: 'Noto Serif SC', serif;
  font-size: 34px;
  font-weight: 600;
  line-height: 1.3;
  letter-spacing: -0.025em;
  color: var(--text-primary);

  strong {
    color: var(--accent);
    font-weight: inherit;
  }
}

.subtitle {
  max-width: 620px;
  margin: 12px 0 0;
  color: var(--text-secondary);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 14px;
  line-height: 1.75;
}

.case-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: min(760px, 100%);
  margin: 26px 0 10px;
  color: var(--text-secondary);
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.03em;
}

.case-heading-hint {
  color: var(--text-muted);
  font-size: 11px;
  font-weight: 400;
  letter-spacing: 0;
}

/* OpenNote 专属案例入口 */
.welcome-cases {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  width: min(760px, 100%);
  text-align: left;

  .welcome-case {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: start;
    gap: 12px;
    min-height: 104px;
    padding: 15px 16px;
    border: 1px solid var(--border-color);
    border-radius: 16px;
    background: var(--bg-card);
    color: var(--text-primary);
    font-family: 'Noto Sans SC', sans-serif;
    text-align: left;
    cursor: pointer;
    transition:
      border-color 0.2s,
      box-shadow 0.2s,
      transform 0.2s;

    &:hover {
      border-color: color-mix(in srgb, var(--accent) 45%, var(--border-color));
      box-shadow: 0 12px 30px color-mix(in srgb, var(--accent) 8%, transparent);
      transform: translateY(-2px);
    }

    &:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    > svg {
      margin-top: 2px;
      color: var(--text-muted);
      transition:
        color 0.2s,
        transform 0.2s;
    }

    &:hover > svg {
      color: var(--accent);
      transform: translate(2px, -2px);
    }
  }
}

/* 案例文案 */
.case-index {
  color: color-mix(in srgb, var(--accent) 70%, var(--text-muted));
  font-family: 'Noto Serif SC', serif;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  line-height: 20px;
}

.case-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.case-meta {
  color: var(--accent);
  font-size: 10px;
  font-weight: 600;
  line-height: 18px;
  letter-spacing: 0.08em;
}

.case-copy strong {
  color: var(--text-primary);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
}

.case-prompt {
  margin-top: 4px;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.6;
}

/* 移动端收敛为单列案例，避免压缩标题与输入区。 */
@media (max-width: 640px) {
  .title {
    font-size: 28px;
  }

  .welcome-cases {
    grid-template-columns: 1fr;
  }

  .welcome-case {
    min-height: 92px;
  }

  .case-heading-hint {
    display: none;
  }
}

/* 思考过程面板 */
.thinking {
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-soft);
  overflow: hidden;

  .thinking-head {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    overflow: hidden;
    width: 100%;
    padding: 10px 14px;
    border: none;
    background: transparent;
    color: var(--text-secondary);
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 13px;
    cursor: pointer;

    &::before {
      position: absolute;
      inset: 0;
      background: linear-gradient(
        105deg,
        transparent 20%,
        color-mix(in srgb, var(--accent) 12%, transparent) 48%,
        transparent 76%
      );
      content: '';
      opacity: 0;
      pointer-events: none;
      transform: translateX(-100%);
    }

    > * {
      position: relative;
      z-index: 1;
    }

    &:hover {
      color: var(--text-primary);
    }

    &.active {
      color: var(--accent);

      &::before {
        opacity: 1;
        animation: thinking-sweep 1.9s ease-in-out infinite;
      }
    }
  }

  .thinking-status {
    box-sizing: border-box;
    width: 10px;
    height: 10px;
    flex-shrink: 0;
    border: 2px solid transparent;
    border-radius: 50%;
    background-color: var(--text-muted);

    &.active {
      border-color: var(--accent-soft);
      border-top-color: var(--accent);
      border-right-color: var(--accent);
      background-color: transparent;
      animation: chat-spin 0.82s linear infinite;
    }
  }

  .thinking-title {
    font-weight: 500;
  }

  .thinking-ellipsis {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    margin-left: -2px;

    i {
      width: 3px;
      height: 3px;
      border-radius: 50%;
      background-color: var(--accent);
      animation: thinking-dot 1.1s ease-in-out infinite;

      &:nth-child(2) {
        animation-delay: 0.16s;
      }

      &:nth-child(3) {
        animation-delay: 0.32s;
      }
    }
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

    &.current {
      .thinking-stage {
        animation: thinking-stage-breathe 1.35s ease-in-out infinite;
      }

      .thinking-content {
        color: var(--text-primary);
      }
    }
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

  .thinking-main {
    flex: 1;
    min-width: 0;
  }
}

.tool-card {
  overflow: hidden;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  background-color: var(--bg-card);
}

.tool-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 9px 12px;
  border: none;
  background-color: var(--bg-soft);
  text-align: left;
  cursor: pointer;

  &:hover {
    background-color: var(--bg-hover);
  }
}

.tool-name {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-primary);
  word-break: break-all;
}

.tool-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 19px;
  height: 19px;
  border-radius: 5px;
  background-color: var(--accent-soft);
  color: var(--accent);
  font-size: 11px;
}

.tool-head-right {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-shrink: 0;
}

.tool-chevron {
  color: var(--text-muted);
  transition: transform 0.2s;
  transform: rotate(-90deg);

  &.open {
    transform: rotate(0);
  }
}

.tool-status {
  flex-shrink: 0;
  padding: 1px 7px;
  border-radius: 999px;
  font-family: 'Noto Sans SC', sans-serif;
  font-size: 11px;
  line-height: 18px;

  &.running {
    background-color: var(--accent-soft);
    color: var(--accent);
  }

  &.success {
    background-color: rgba(34, 197, 94, 0.14);
    color: #16a34a;
  }

  &.error {
    background-color: rgba(245, 108, 108, 0.14);
    color: var(--danger);
  }
}

.tool-section {
  padding: 9px 12px 0;

  &:last-child {
    padding-bottom: 10px;
  }

  &.error pre {
    color: var(--danger);
  }

  .tool-section-label {
    display: block;
    margin-bottom: 4px;
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 11px;
    color: var(--text-muted);
  }

  pre {
    max-height: 180px;
    margin: 0;
    overflow: auto;
    padding: 8px 10px;
    border-radius: 7px;
    background-color: var(--bg-soft);
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 11px;
    line-height: 1.55;
    color: var(--text-secondary);
    white-space: pre-wrap;
    word-break: break-word;
  }
}

.tool-card-body {
  border-top: 1px solid var(--border-color);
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

      .agent-timeline {
        display: flex;
        flex: 1;
        flex-direction: column;
        gap: 10px;
        min-width: 0;
        max-width: 75%;

        .bubble {
          max-width: 100%;
        }
      }

      .markdown-body {
        white-space: normal;

        :deep(> :first-child) {
          margin-top: 0;
        }

        :deep(> :last-child) {
          margin-bottom: 0;
        }

        :deep(p) {
          margin: 0 0 0.75em;
          line-height: 1.7;
        }

        :deep(h1),
        :deep(h2),
        :deep(h3),
        :deep(h4) {
          margin: 1em 0 0.5em;
          line-height: 1.35;
          color: var(--text-primary);
        }

        :deep(h1) {
          font-size: 1.35em;
        }

        :deep(h2) {
          font-size: 1.2em;
        }

        :deep(h3),
        :deep(h4) {
          font-size: 1.05em;
        }

        :deep(ul),
        :deep(ol) {
          margin: 0.5em 0 0.8em;
          padding-left: 1.5em;
        }

        :deep(li) {
          margin: 0.25em 0;
          line-height: 1.65;
        }

        :deep(li > p) {
          margin: 0.25em 0;
        }

        :deep(blockquote) {
          margin: 0.8em 0;
          padding: 0.35em 0.8em;
          border-left: 3px solid var(--accent);
          background-color: var(--bg-soft);
          color: var(--text-secondary);
        }

        :deep(a) {
          color: var(--accent);
          text-decoration: none;
          overflow-wrap: anywhere;

          &:hover {
            text-decoration: underline;
          }
        }

        :deep(code) {
          padding: 0.12em 0.35em;
          border-radius: 4px;
          background-color: var(--bg-soft);
          font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
          font-size: 0.88em;
        }

        :deep(pre) {
          margin: 0.8em 0;
          overflow-x: auto;
          padding: 12px 14px;
          border: 1px solid var(--border-color);
          border-radius: 8px;
          background-color: var(--bg-soft);
          line-height: 1.55;

          code {
            padding: 0;
            background: transparent;
            font-size: 0.86em;
          }
        }

        :deep(table) {
          display: block;
          width: max-content;
          max-width: 100%;
          margin: 0.8em 0;
          overflow-x: auto;
          border-collapse: collapse;
          font-size: 0.92em;
        }

        :deep(th),
        :deep(td) {
          padding: 7px 10px;
          border: 1px solid var(--border-color);
          text-align: left;
          vertical-align: top;
        }

        :deep(th) {
          background-color: var(--bg-soft);
          font-weight: 600;
        }

        :deep(hr) {
          margin: 1em 0;
          border: 0;
          border-top: 1px solid var(--border-color);
        }

        :deep(img) {
          max-width: 100%;
          height: auto;
          border-radius: 8px;
        }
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
      border: 1px solid color-mix(in srgb, var(--accent) 18%, var(--border-color));
      background: #fff;

      img {
        width: 28px;
        height: 24px;
        filter: none;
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
  height: 108px;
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
    height: 100%;
    box-sizing: border-box;
    padding: 16px 64px 48px 18px;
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

  .composer-options {
    position: absolute;
    z-index: 1;
    bottom: 11px;
    left: 16px;
    right: 60px;
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }

  .retrieval-mode-switch {
    display: flex;
    align-items: center;
    gap: 2px;
    flex-shrink: 0;
    padding: 3px;
    border: 1px solid var(--border-color);
    border-radius: 10px;
    background: var(--bg-soft);

    button {
      padding: 3px 8px;
      border: 0;
      border-radius: 7px;
      background: transparent;
      color: var(--text-muted);
      font-family: 'Noto Sans SC', sans-serif;
      font-size: 11px;
      line-height: 18px;
      cursor: pointer;
      transition:
        color 0.18s,
        background 0.18s,
        box-shadow 0.18s;

      &:hover:not(:disabled) {
        color: var(--text-primary);
      }

      &.active {
        background: var(--bg-card);
        color: var(--accent);
        box-shadow: 0 1px 4px rgb(15 23 42 / 10%);
      }

      &:disabled {
        opacity: 0.55;
        cursor: not-allowed;
      }
    }
  }

  .web-search-toggle {
    flex-shrink: 1;
    min-width: 0;
    padding: 4px 8px;
    overflow: hidden;
    border: 1px solid var(--border-color);
    border-radius: 9px;
    background: var(--bg-soft);
    color: var(--text-muted);
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 10px;
    line-height: 18px;
    text-overflow: ellipsis;
    white-space: nowrap;
    cursor: pointer;
    transition:
      color 0.18s,
      border-color 0.18s,
      background 0.18s;

    &:hover:not(:disabled) {
      color: var(--text-primary);
    }

    &.active {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent);
    }

    &:disabled {
      opacity: 0.55;
      cursor: not-allowed;
    }
  }

  .retrieval-mode-label {
    padding: 0 5px 0 7px;
    color: var(--text-muted);
    font-family: 'Noto Sans SC', sans-serif;
    font-size: 10px;
    line-height: 18px;
    white-space: nowrap;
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

@keyframes thinking-sweep {
  0% {
    transform: translateX(-100%);
  }
  55%,
  100% {
    transform: translateX(100%);
  }
}

@keyframes thinking-dot {
  0%,
  60%,
  100% {
    opacity: 0.28;
    transform: translateY(0);
  }
  30% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

@keyframes thinking-stage-breathe {
  0%,
  100% {
    box-shadow: 0 0 0 0 color-mix(in srgb, var(--accent) 0%, transparent);
  }
  50% {
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 14%, transparent);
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

@media (prefers-reduced-motion: reduce) {
  .thinking {
    .thinking-head::before {
      animation: none !important;
    }

    .thinking-status.active {
      border-color: var(--accent);
      background-color: var(--accent);
      animation: none !important;
    }

    .thinking-ellipsis i,
    .thinking-item.current .thinking-stage {
      animation: none !important;
    }
  }
}
</style>
