// TEMP-MOCK: AI 对话与会话管理假后端。
// 将 MOCK_CHAT_ENABLED 改为 false 即恢复真实 /chat 接口。

import type {
  ChatPendingInfo,
  ChatSessionDetail,
  ChatSessionSummary,
  ChatSSEEvent,
} from '@/types'

export const MOCK_CHAT_ENABLED = false

interface MockMessage {
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

interface MockPendingInterrupt {
  run_id: string
  query: string
  payload: Record<string, unknown>
}

interface MockSession {
  id: string
  title: string
  pending_run_id: string | null
  created_at: string
  updated_at: string
  messages: MockMessage[]
  pending?: MockPendingInterrupt
}

export interface MockStreamHandlers {
  onEvent: (event: ChatSSEEvent) => void
}

const STORAGE_KEY = 'mock-chat-sessions'
const HOUR = 3600 * 1000
const DAY = 24 * HOUR

/** 内存缓存，避免每次事件都重新解析 localStorage */
let sessions: MockSession[] | null = null

function nowIso() {
  return new Date().toISOString()
}

function createId() {
  return typeof crypto !== 'undefined' && 'randomUUID' in crypto
    ? crypto.randomUUID()
    : `mock-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

function seedSessions(): MockSession[] {
  const now = Date.now()
  return [
    {
      id: 'mock-session-rag',
      title: 'RAG 检索增强生成是什么',
      pending_run_id: null,
      created_at: new Date(now - 2 * DAY).toISOString(),
      updated_at: new Date(now - 2 * HOUR).toISOString(),
      messages: [
        {
          role: 'user',
          content: 'RAG 检索增强生成是什么？',
          created_at: new Date(now - 2 * DAY).toISOString(),
        },
        {
          role: 'assistant',
          content:
            'RAG（Retrieval-Augmented Generation，检索增强生成）会先检索外部资料，再让大模型基于这些资料回答。\n\n它的好处是减少幻觉、知识更新成本低，并且回答可以附带引用来源。',
          created_at: new Date(now - 2 * DAY + 3000).toISOString(),
        },
      ],
    },
    {
      id: 'mock-session-transformer',
      title: 'Transformer 为什么需要位置编码',
      pending_run_id: null,
      created_at: new Date(now - 5 * DAY).toISOString(),
      updated_at: new Date(now - 1 * DAY).toISOString(),
      messages: [
        {
          role: 'user',
          content: 'Transformer 为什么需要位置编码？',
          created_at: new Date(now - 5 * DAY).toISOString(),
        },
        {
          role: 'assistant',
          content:
            '因为自注意力机制本身只计算 token 之间的相关性，不包含顺序信息。位置编码把 token 在序列中的位置注入表示，模型才能区分“我打你”和“你打我”。',
          created_at: new Date(now - 5 * DAY + 3000).toISOString(),
        },
      ],
    },
  ]
}

function load(): MockSession[] {
  if (sessions) return sessions
  const raw = localStorage.getItem(STORAGE_KEY)
  if (raw) {
    try {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed)) {
        sessions = parsed as MockSession[]
        return sessions
      }
    } catch {
      // 数据损坏时重新初始化
    }
  }
  sessions = seedSessions()
  persist()
  return sessions
}

function persist() {
  if (sessions) localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions))
}

function sortSessions() {
  sessions?.sort((a, b) => b.updated_at.localeCompare(a.updated_at))
}

function toSummary(session: MockSession): ChatSessionSummary {
  return {
    id: session.id,
    title: session.title,
    pending_run_id: session.pending_run_id,
    created_at: session.created_at,
    updated_at: session.updated_at,
  }
}

function toHistory(session: MockSession): [string, string][] {
  const history: [string, string][] = []
  const messages = session.messages
  let index = 0
  while (index < messages.length) {
    const user = messages[index]
    const assistant = messages[index + 1]
    if (user?.role === 'user' && assistant?.role === 'assistant') {
      history.push([user.content, assistant.content])
      index += 2
    } else {
      index += 1
    }
  }
  return history
}

function findSession(sessionId: string): MockSession | undefined {
  return load().find((session) => session.id === sessionId)
}

function getOrCreateSession(sessionId: string): MockSession {
  const existing = findSession(sessionId)
  if (existing) return existing

  const timestamp = nowIso()
  const session: MockSession = {
    id: sessionId,
    title: '新的对话',
    pending_run_id: null,
    created_at: timestamp,
    updated_at: timestamp,
    messages: [],
  }
  load().push(session)
  sortSessions()
  persist()
  return session
}

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('Aborted', 'AbortError'))
      return
    }
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', onAbort)
      resolve()
    }, ms)
    function onAbort() {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    }
    signal.addEventListener('abort', onAbort, { once: true })
  })
}

async function emit(
  handlers: MockStreamHandlers,
  event: ChatSSEEvent,
  delay: number,
  signal: AbortSignal,
) {
  await sleep(delay, signal)
  handlers.onEvent(event)
}

const THINKING_STEPS = [
  {
    stage: 'agentic_plan',
    content: '正在规划检索策略',
    details: { need_retrieval: true, allow_web_fallback: true },
  },
  {
    stage: 'local_retriever',
    content: '正在检索知识库与笔记',
    details: { evidence_count: 3, results: 3 },
  },
  {
    stage: 'answerability',
    content: '正在评估证据是否充分',
    details: { answerability: 'high', confidence: 0.86 },
  },
  {
    stage: 'context_ready',
    content: '已准备回答上下文',
    details: { context_chars: 860, evidence_count: 3 },
  },
] as const

function buildAnswer(query: string): string {
  return [
    `这是 Mock 模式下的流式回复，用于测试 AI 对话效果。`,
    `你问的是：「${query}」`,
    '当前会话、消息和标题都会保存在浏览器 localStorage 中，刷新页面后仍然可以恢复。',
    '你可以尝试输入「帮我创建一篇笔记」触发工具审批，或输入「模拟错误」测试失败重试。',
  ].join('\n\n')
}

function splitChunks(text: string, size = 10): string[] {
  const chunks: string[] = []
  for (let index = 0; index < text.length; index += size) {
    chunks.push(text.slice(index, index + size))
  }
  return chunks
}

async function streamAnswer(
  session: MockSession,
  answer: string,
  handlers: MockStreamHandlers,
  signal: AbortSignal,
) {
  for (const content of splitChunks(answer)) {
    await emit(handlers, { type: 'response', content, session_id: session.id }, 45, signal)
  }
  session.messages.push({ role: 'assistant', content: answer, created_at: nowIso() })
  session.updated_at = nowIso()
  persist()
  handlers.onEvent({ type: 'done', session_id: session.id })
}

function shouldInterrupt(query: string) {
  return /创建.*笔记|写.*笔记|新建笔记|create.?note/i.test(query)
}

function shouldFail(query: string) {
  return /模拟错误|触发错误|mock.?error/i.test(query)
}

export async function mockChatListSessions(): Promise<ChatSessionSummary[]> {
  await sleep(250, new AbortController().signal)
  const list = load()
  sortSessions()
  return list.map(toSummary)
}

export async function mockChatCreateSession(): Promise<{ session_id: string }> {
  await sleep(200, new AbortController().signal)
  const session = getOrCreateSession(createId())
  return { session_id: session.id }
}

export async function mockChatGetSession(sessionId: string): Promise<ChatSessionDetail> {
  await sleep(250, new AbortController().signal)
  const session = findSession(sessionId)
  if (!session) throw new Error('会话不存在')
  return {
    session_id: session.id,
    pending_run_id: session.pending_run_id,
    history: toHistory(session),
  }
}

export async function mockChatGetPending(sessionId: string): Promise<ChatPendingInfo | null> {
  await sleep(120, new AbortController().signal)
  const session = findSession(sessionId)
  if (!session?.pending) return null
  return {
    run_id: session.pending.run_id,
    payload: session.pending.payload,
    query: session.pending.query,
    active: true,
  }
}

export async function mockChatDeleteSession(sessionId: string): Promise<null> {
  await sleep(200, new AbortController().signal)
  const list = load()
  const index = list.findIndex((session) => session.id === sessionId)
  if (index >= 0) list.splice(index, 1)
  persist()
  return null
}

export async function mockChatQueryStream(
  payload: { query: string; session_id?: string },
  handlers: MockStreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const session = getOrCreateSession(payload.session_id || createId())
  const query = payload.query.trim()

  session.messages.push({ role: 'user', content: query, created_at: nowIso() })
  if (session.title === '新的对话' && query) {
    session.title = query.length > 30 ? `${query.slice(0, 30)}...` : query
  }
  session.updated_at = nowIso()
  persist()

  handlers.onEvent({ type: 'response', content: '', session_id: session.id })
  await emit(handlers, { type: 'thinking', ...THINKING_STEPS[0] }, 300, signal)

  if (shouldFail(query)) {
    await emit(
      handlers,
      { type: 'error', content: '模拟错误：这次回答故意失败了，可以点击重试。', session_id: session.id },
      300,
      signal,
    )
    handlers.onEvent({ type: 'done', session_id: session.id })
    return
  }

  if (shouldInterrupt(query)) {
    await emit(handlers, { type: 'thinking', ...THINKING_STEPS[1] }, 350, signal)
    const runId = `mock-run-${Date.now().toString(36)}`
    session.pending_run_id = runId
    session.pending = {
      run_id: runId,
      query,
      payload: {
        action_requests: [
          {
            name: 'create_note_tool',
            description: `将创建笔记：「${query.slice(0, 20)}」\n正文约 320 字，请确认是否继续。`,
          },
        ],
      },
    }
    session.updated_at = nowIso()
    persist()
    handlers.onEvent({
      type: 'interrupt',
      run_id: runId,
      payload: session.pending.payload,
      session_id: session.id,
    })
    handlers.onEvent({ type: 'done', session_id: session.id })
    return
  }

  for (const step of THINKING_STEPS.slice(1)) {
    await emit(handlers, { type: 'thinking', ...step }, 320, signal)
  }

  await streamAnswer(session, buildAnswer(query), handlers, signal)
}

export async function mockChatResumeStream(
  payload: { session_id: string; decisions: Record<string, unknown>[] },
  handlers: MockStreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  const session = findSession(payload.session_id)
  if (!session?.pending) {
    await emit(
      handlers,
      { type: 'error', content: 'RESUME_MISMATCH', session_id: payload.session_id },
      200,
      signal,
    )
    handlers.onEvent({ type: 'done', session_id: payload.session_id })
    return
  }

  const decision = String(payload.decisions[0]?.type ?? 'reject')
  const pending = session.pending
  session.pending = undefined
  session.pending_run_id = null
  session.updated_at = nowIso()
  persist()

  handlers.onEvent({ type: 'response', content: '', session_id: session.id })
  await emit(
    handlers,
    {
      type: 'thinking',
      stage: 'tool_end',
      content: decision === 'approve' ? '已批准工具调用' : '已拒绝工具调用',
      details: { tool: 'create_note_tool', decision },
    },
    300,
    signal,
  )

  const answer =
    decision === 'approve'
      ? `已批准操作。Mock 已根据「${pending.query}」创建了一篇笔记。`
      : `已拒绝操作，本次没有执行任何工具调用。`
  await streamAnswer(session, answer, handlers, signal)
}
