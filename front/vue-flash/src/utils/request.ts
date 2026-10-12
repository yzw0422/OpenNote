import axios from 'axios'
import type { AxiosRequestConfig } from 'axios'

export const JWT_KEY = 'jwt_token'

interface ApiEnvelope<T = unknown> {
  code: number
  message: string
  data: T
}

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api',
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(JWT_KEY)
  if (token) {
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
