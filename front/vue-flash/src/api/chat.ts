import request from '@/utils/request'
import { JWT_KEY } from '@/utils/request'
import { endpoints } from './endpoints'
import type {
  ChatPendingInfo,
  ChatSessionDetail,
  ChatSessionSummary,
  ChatSSEEvent,
  PreRetrievalMode,
} from '@/types'
import {
  MOCK_CHAT_ENABLED,
  mockChatCreateSession,
  mockChatDeleteSession,
  mockChatGetSession,
  mockChatGetPending,
  mockChatListSessions,
  mockChatQueryStream,
  mockChatResumeStream,
} from '@/mocks/chat'

export interface ChatSessionListData {
  sessions: ChatSessionSummary[]
}

export interface CreateSessionData {
  session_id: string
}

export interface QueryStreamPayload {
  query: string
  session_id?: string
  pre_retrieval_mode: PreRetrievalMode
  web_search_enabled: boolean
}

export interface ResumeStreamPayload {
  session_id: string
  decisions: Record<string, unknown>[]
}

export interface ChatStreamHandlers {
  /** 收到一条 SSE 事件 */
  onEvent: (event: ChatSSEEvent) => void
}

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api'

/** 解析 SSE 文本块，单个事件可能由多行 data: 组成 */
function parseSseBlock(block: string): ChatSSEEvent | null {
  const data = block
    .split(/\r?\n/)
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())
    .join('\n')
  if (!data) return null
  try {
    return JSON.parse(data) as ChatSSEEvent
  } catch {
    return null
  }
}

/** 消费流式响应，按空行切分 SSE 事件 */
async function consumeStream(response: Response, handlers: ChatStreamHandlers): Promise<void> {
  if (response.status === 401) {
    localStorage.removeItem(JWT_KEY)
    window.location.href = '/login'
    throw new Error('登录已过期，请重新登录')
  }
  if (!response.ok || !response.body) {
    throw new Error(`请求失败（HTTP ${response.status}）`)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const blocks = buffer.split(/\r?\n\r?\n/)
    buffer = blocks.pop() ?? ''
    blocks.forEach((block) => {
      const event = parseSseBlock(block)
      if (event) handlers.onEvent(event)
    })
  }

  const tail = parseSseBlock(buffer)
  if (tail) handlers.onEvent(tail)
}

async function streamPost(
  url: string,
  body: unknown,
  handlers: ChatStreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const token = localStorage.getItem(JWT_KEY)
  const response = await fetch(`${BASE_URL}${url}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(body),
    signal,
  })
  await consumeStream(response, handlers)
}

export const chatApi = {
  /** 当前登录用户的会话列表 */
  listSessions: async (): Promise<ChatSessionSummary[]> => {
    if (MOCK_CHAT_ENABLED) return mockChatListSessions()
    const data = await request.get<ChatSessionListData>(endpoints.chatSessionsMe)
    return data.sessions ?? []
  },

  /** 创建空会话 */
  createSession: (): Promise<CreateSessionData> => {
    if (MOCK_CHAT_ENABLED) return mockChatCreateSession()
    return request.post<CreateSessionData>(endpoints.chatSessionCreate)
  },

  /** 会话历史 */
  getSession: async (sessionId: string): Promise<ChatSessionDetail> => {
    if (MOCK_CHAT_ENABLED) return mockChatGetSession(sessionId)
    const data = await request.get<ChatSessionDetail>(endpoints.chatSession(sessionId))
    return {
      ...data,
      history: data.history ?? [],
      pending_run_id: data.pending_run_id ?? null,
    }
  },

  /** 删除会话 */
  deleteSession: (sessionId: string): Promise<null> => {
    if (MOCK_CHAT_ENABLED) return mockChatDeleteSession(sessionId)
    return request.delete<null>(endpoints.chatSession(sessionId))
  },

  /** 读取当前有效的待审批中断；无审批返回 null */
  getPending: async (sessionId: string): Promise<ChatPendingInfo | null> => {
    if (MOCK_CHAT_ENABLED) return mockChatGetPending(sessionId)
    return request.get<ChatPendingInfo | null>(endpoints.chatSessionPending(sessionId))
  },

  /** 读取审批快照；无审批返回 null */
  getApproval: async (sessionId: string): Promise<ChatPendingInfo | null> => {
    if (MOCK_CHAT_ENABLED) return mockChatGetPending(sessionId)
    return request.get<ChatPendingInfo | null>(endpoints.chatSessionApproval(sessionId))
  },

  /** Agent 流式问答 */
  queryStream: (
    payload: QueryStreamPayload,
    handlers: ChatStreamHandlers,
    signal: AbortSignal,
  ): Promise<void> => {
    if (MOCK_CHAT_ENABLED) return mockChatQueryStream(payload, handlers, signal)
    return streamPost(endpoints.chatQueryStream, payload, handlers, signal)
  },

  /** 审批后恢复被中断的 Agent run */
  resumeStream: (
    payload: ResumeStreamPayload,
    handlers: ChatStreamHandlers,
    signal: AbortSignal,
  ): Promise<void> => {
    if (MOCK_CHAT_ENABLED) return mockChatResumeStream(payload, handlers, signal)
    return streamPost(endpoints.chatResume, payload, handlers, signal)
  },
}
