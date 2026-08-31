import { onBeforeUnmount, ref } from 'vue'

export function useSse() {
  const controller = ref<AbortController | null>(null)
  const running = ref(false)

  async function connect(url: string, init: RequestInit, onMessage: (data: unknown) => void) {
    controller.value?.abort()
    controller.value = new AbortController()
    running.value = true
    try {
      const response = await fetch(url, { ...init, signal: controller.value.signal })
      if (!response.ok || !response.body) throw new Error(`SSE request failed: ${response.status}`)
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const frames = buffer.split('\n\n')
        buffer = frames.pop() ?? ''
        for (const frame of frames) {
          const line = frame.split('\n').find((item) => item.startsWith('data:'))
          if (line) onMessage(JSON.parse(line.slice(5).trim()))
        }
      }
    } finally {
      running.value = false
    }
  }

  function stop() {
    controller.value?.abort()
    controller.value = null
    running.value = false
  }

  onBeforeUnmount(stop)
  return { connect, stop, running }
}
