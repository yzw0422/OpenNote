import { JWT_KEY } from './request'
import { endpoints } from '@/api/endpoints'
import { MOCK_KNOWLEDGE_ENABLED, mockKnowledgeUploadStream } from '@/mocks/knowledge'
import type { KnowledgeSSEMessage } from '@/types'

export interface KnowledgeUploadHandlers {
  /** 收到一条 SSE 进度事件 */
  onProgress: (data: KnowledgeSSEMessage) => void
  /** 请求或解析出错 */
  onError: (error: string) => void
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { message?: string; detail?: string }
    return payload.message || payload.detail || `HTTP ${response.status}`
  } catch {
    return `HTTP ${response.status}`
  }
}

/**
 * 上传多个文件到知识库并消费 SSE 进度流。
 * - Mock 模式：走本地假后端，模拟逐文件解析进度。
 * - 真实模式：POST FormData 到后端，按行解析 `data: {...}` 事件。
 */
export async function uploadKnowledgeFiles(
  files: File[],
  handlers: KnowledgeUploadHandlers,
  signal: AbortSignal,
): Promise<void> {
  const formData = new FormData()
  files.forEach((file) => formData.append('files', file))

  if (MOCK_KNOWLEDGE_ENABLED) {
    await mockKnowledgeUploadStream(formData, handlers, signal)
    return
  }

  const base = import.meta.env.VITE_API_BASE_URL ?? '/api'
  const token = localStorage.getItem(JWT_KEY)

  const response = await fetch(`${base}${endpoints.knowledgeUploadStream}`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
    signal,
  })

  if (!response.ok || !response.body) {
    handlers.onError(response.ok ? '服务器未返回上传响应' : await readErrorMessage(response))
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue
      try {
        handlers.onProgress(JSON.parse(line.slice(6)) as KnowledgeSSEMessage)
      } catch {
        // 跳过非法 JSON 行
      }
    }
  }
}
