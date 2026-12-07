import { ref } from 'vue'
import { defineStore } from 'pinia'
import { chatApi } from '@/api/chat'
import type { ChatSessionSummary, ChatTimelineEvent } from '@/types'

/** 单条对话消息 */
export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  timeline?: ChatTimelineEvent[]
}

/** 把后端 [[用户消息, 助手消息], ...] 展开成消息列表 */
function historyToMessages(
  history: [string, string][],
  timelines: ChatTimelineEvent[][] = [],
): ChatMessage[] {
  return history.flatMap(([user, assistant], index) => [
    { role: 'user' as const, content: user },
    {
      role: 'assistant' as const,
      content: assistant,
      timeline: timelines[index] ?? [],
    },
  ])
}

export const useChatStore = defineStore('chat', () => {
  /** 当前用户的会话列表（后端返回，已按更新时间倒序） */
  const sessions = ref<ChatSessionSummary[]>([])
  /** 当前打开的会话 id，为空表示处于欢迎态 */
  const activeId = ref<string | null>(null)
  /** 当前会话的消息 */
  const messages = ref<ChatMessage[]>([])
  /** 会话列表加载状态 */
  const sessionsLoading = ref(false)
  /** 会话历史加载状态 */
  const historyLoading = ref(false)
  /** 最近一次错误文案 */
  const error = ref('')

  function sortSessions() {
    sessions.value = [...sessions.value].sort((a, b) =>
      (b.updated_at ?? '').localeCompare(a.updated_at ?? ''),
    )
  }

  function getSession(id: string) {
    return sessions.value.find((session) => session.id === id)
  }

  /** 拉取当前用户会话列表 */
  async function loadSessions(): Promise<void> {
    sessionsLoading.value = true
    error.value = ''
    try {
      sessions.value = await chatApi.listSessions()
      sortSessions()
    } catch (err) {
      error.value = err instanceof Error ? err.message : '会话列表加载失败'
    } finally {
      sessionsLoading.value = false
    }
  }

  /** 显式创建一个空会话并设为当前会话 */
  async function createSession(): Promise<string> {
    const { session_id } = await chatApi.createSession()
    activeId.value = session_id
    messages.value = []
    await loadSessions()
    return session_id
  }

  /** 打开会话并拉取历史；失败时回到欢迎态 */
  async function openSession(id: string): Promise<boolean> {
    activeId.value = id
    messages.value = []
    historyLoading.value = true
    error.value = ''
    try {
      const detail = await chatApi.getSession(id)
      if (activeId.value !== id) return true
      messages.value = historyToMessages(detail.history, detail.timelines ?? [])
      return true
    } catch (err) {
      if (activeId.value === id) {
        activeId.value = null
        messages.value = []
        error.value = err instanceof Error ? err.message : '会话历史加载失败'
      }
      return false
    } finally {
      if (activeId.value === id) historyLoading.value = false
    }
  }

  /** 回到欢迎态，下一条消息会创建新会话 */
  function startNewSession() {
    activeId.value = null
    messages.value = []
    historyLoading.value = false
    error.value = ''
  }

  function appendMessage(message: ChatMessage) {
    messages.value.push(message)
  }

  /** 更新最后一条助手消息（流式输出时使用） */
  function updateLastMessage(content: string) {
    const last = messages.value[messages.value.length - 1]
    if (last?.role === 'assistant') last.content = content
  }

  /** 保存最近一轮助手消息的完整事件时间线 */
  function setLastMessageTimeline(timeline: ChatTimelineEvent[]) {
    const last = messages.value[messages.value.length - 1]
    if (last?.role === 'assistant') last.timeline = timeline
  }

  /** 本地更新会话标题/时间，避免每次流式结束都强制刷新列表 */
  function touchSession(id: string, patch: Partial<ChatSessionSummary> = {}) {
    const session = getSession(id)
    if (!session) return
    Object.assign(session, patch)
    sortSessions()
  }

  /** 删除会话并同步当前页面状态 */
  async function removeSession(id: string): Promise<void> {
    await chatApi.deleteSession(id)
    sessions.value = sessions.value.filter((session) => session.id !== id)
    if (activeId.value === id) startNewSession()
  }

  return {
    sessions,
    activeId,
    messages,
    sessionsLoading,
    historyLoading,
    error,
    getSession,
    loadSessions,
    createSession,
    openSession,
    startNewSession,
    appendMessage,
    updateLastMessage,
    setLastMessageTimeline,
    touchSession,
    removeSession,
  }
})
