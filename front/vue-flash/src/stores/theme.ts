import { ref } from 'vue'
import { defineStore } from 'pinia'

export type Theme = 'light' | 'dark'

/** localStorage 中主题设置的键名 */
export const THEME_STORAGE_KEY = 'app-theme'

/** 读取初始主题：本地存储优先，其次跟随系统，兜底浅色 */
export function detectInitialDark(): boolean {
  const saved = localStorage.getItem(THEME_STORAGE_KEY)
  if (saved === 'dark') return true
  if (saved === 'light') return false
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false
}

/** 把主题状态同步到 <html class="dark"> */
export function applyThemeClass(isDark: boolean) {
  document.documentElement.classList.toggle('dark', isDark)
}

/** 应用已保存的主题（供 main.ts 在挂载前调用，避免闪烁） */
export function applyStoredTheme() {
  applyThemeClass(detectInitialDark())
}

export const useThemeStore = defineStore('theme', () => {
  const isDark = ref(detectInitialDark())
  applyThemeClass(isDark.value)

  function setDark(value: boolean) {
    isDark.value = value
    localStorage.setItem(THEME_STORAGE_KEY, value ? 'dark' : 'light')
    applyThemeClass(value)
  }

  function toggle() {
    setDark(!isDark.value)
  }

  return { isDark, setDark, toggle }
})
