import { onBeforeUnmount, onMounted, ref } from 'vue'
import { endpoints } from '@/api/endpoints'
import { JWT_KEY } from '@/utils/request'
import { MOCK_GRAPH_ENABLED } from '@/mocks/graph'
import type { GraphSSEEvent } from '@/types/graph'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api'
const RECONNECT_BASE_MS = 3000
const RECONNECT_MAX_MS = 30000

/** 订阅图谱抽取事件，断线后指数退避重连 */
export function useGraphEvents(onEvent: (event: GraphSSEEvent) => void) {
  const connected = ref(false)
  let controller: AbortController | null = null
  let retryTimer: ReturnType<typeof setTimeout> | null = null
  let disposed = false

  const scheduleReconnect = (delay: number) => {
    if (disposed || retryTimer) return
    retryTimer = setTimeout(() => {
      retryTimer = null
      void connect(delay)
    }, delay)
  }

  const connect = async (delay = RECONNECT_BASE_MS) => {
    if (MOCK_GRAPH_ENABLED) {
      connected.value = true
      return
    }
    controller?.abort()
    controller = new AbortController()
    try {
      const token = localStorage.getItem(JWT_KEY)
      const response = await fetch(`${BASE_URL}${endpoints.graphEvents}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        signal: controller.signal,
      })
      if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`)
      connected.value = true
      delay = RECONNECT_BASE_MS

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
            const event = JSON.parse(line.slice(6)) as GraphSSEEvent
            if (event.type !== 'ping') onEvent(event)
          } catch {
            // 忽略非法 JSON 行
          }
        }
      }
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') return
    } finally {
      connected.value = false
    }
    scheduleReconnect(Math.min(delay * 2, RECONNECT_MAX_MS))
  }

  onMounted(() => {
    void connect()
  })

  onBeforeUnmount(() => {
    disposed = true
    controller?.abort()
    if (retryTimer) clearTimeout(retryTimer)
  })

  return { connected }
}
