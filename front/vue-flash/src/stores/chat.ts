import { ref } from 'vue'
import { defineStore } from 'pinia'

/** 单条对话消息 */
export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

/** 一次会话：包含标题、时间与全部消息 */
export interface ChatSession {
  id: string
  title: string
  createdAt: number
  updatedAt: number
  messages: ChatMessage[]
}

/** localStorage 中会话列表的键名 */
export const CHAT_STORAGE_KEY = 'chat-sessions'

/** 生成一个足够唯一的会话 id */
function createId() {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
}

/** 读取本地存储的会话列表，数据损坏时返回空数组 */
function loadSessions(): ChatSession[] {
  const raw = localStorage.getItem(CHAT_STORAGE_KEY)
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export const useChatStore = defineStore('chat', () => {
  /** 全部会话，最新的排在前面 */
  const sessions = ref<ChatSession[]>(loadSessions())
  /** 当前打开的会话 id，为空表示处于欢迎态 */
  const activeId = ref<string | null>(null)

  /** 把会话列表写回本地存储 */
  function persist() {
    localStorage.setItem(CHAT_STORAGE_KEY, JSON.stringify(sessions.value))
  }

  /** 根据 id 取会话 */
  function getSession(id: string) {
    return sessions.value.find((session) => session.id === id)
  }

  /** 新建空会话并设为当前会话 */
  function createSession(): ChatSession {
    const session: ChatSession = {
      id: createId(),
      title: '',
      createdAt: Date.now(),
      updatedAt: Date.now(),
      messages: [],
    }
    sessions.value.unshift(session)
    activeId.value = session.id
    persist()
    return session
  }

  /** 追加一条消息；首条用户消息作为会话标题 */
  function appendMessage(id: string, message: ChatMessage) {
    const session = getSession(id)
    if (!session) return
    session.messages.push(message)
    session.updatedAt = Date.now()
    if (!session.title && message.role === 'user') {
      session.title = message.content.slice(0, 20)
    }
    persist()
  }

  /** 删除会话；若删除的是当前会话则回到欢迎态 */
  function removeSession(id: string) {
    sessions.value = sessions.value.filter((session) => session.id !== id)
    if (activeId.value === id) activeId.value = null
    persist()
  }

  /** 清空全部会话 */
  function clearSessions() {
    sessions.value = []
    activeId.value = null
    persist()
  }

  return { sessions, activeId, getSession, createSession, appendMessage, removeSession, clearSessions }
})
