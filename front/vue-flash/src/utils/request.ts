import axios from 'axios'
import type { AxiosRequestConfig } from 'axios'
import { MOCK_AUTH_ENABLED } from '@/mocks/auth'

export const JWT_KEY = 'jwt_token'

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api'
const REFRESH_THRESHOLD = 5 * 60 * 1000

interface ApiEnvelope<T = unknown> {
  code: number
  message: string
  data: T
}

function getTokenExpireAt(token: string): number | null {
  try {
    const segment = token.split('.')[1]
    if (!segment) return null
    const base64 = segment.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, '=')
    const payload = JSON.parse(atob(padded)) as { exp?: number }
    return typeof payload.exp === 'number' ? payload.exp * 1000 : null
  } catch {
    return null
  }
}

export function isTokenValid(token: string | null = localStorage.getItem(JWT_KEY)): boolean {
  if (!token) return false

  // 关闭登录 mock 后，浏览器里遗留的伪 token 不能再当成有效登录态
  if (!MOCK_AUTH_ENABLED && token.endsWith('.mock-signature')) {
    localStorage.removeItem(JWT_KEY)
    return false
  }

  const expireAt = getTokenExpireAt(token)
  return expireAt === null || expireAt > Date.now()
}

let refreshPromise: Promise<string | null> | null = null

function requestNewToken(token: string): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = axios
      .post<{ token?: string }>(
        `${BASE_URL}/user/refresh_token`,
        { token },
        { headers: { Authorization: `Bearer ${token}` }, timeout: 30000 },
      )
      .then((response) => {
        const next = response.data?.token
        if (!next) return null
        localStorage.setItem(JWT_KEY, next)
        return next
      })
      .catch(() => null)
      .finally(() => {
        refreshPromise = null
      })
  }
  return refreshPromise
}

const http = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

http.interceptors.request.use(async (config) => {
  let token = localStorage.getItem(JWT_KEY)
  if (token) {
    const expireAt = getTokenExpireAt(token)
    if (expireAt && expireAt > Date.now() && expireAt - Date.now() <= REFRESH_THRESHOLD) {
      token = (await requestNewToken(token)) ?? token
    }
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    const res = response.data as ApiEnvelope
    // 仅当响应是统一信封（含 code）时才解包；/user/detail 等裸对象原样返回
    if (res && typeof res === 'object' && 'code' in res) {
      if (res.code !== 200) {
        return Promise.reject(new Error(res.message))
      }
      response.data = res.data
    }
    return response
  },
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem(JWT_KEY)
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

const request = {
  get: <T>(url: string, config?: AxiosRequestConfig) =>
    http.get(url, config).then((response) => response.data as T),
  post: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    http.post(url, data, config).then((response) => response.data as T),
  put: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) =>
    http.put(url, data, config).then((response) => response.data as T),
  delete: <T>(url: string, config?: AxiosRequestConfig) =>
    http.delete(url, config).then((response) => response.data as T),
}

export default request
