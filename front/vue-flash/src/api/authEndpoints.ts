import request from '@/utils/request'

const authEndpoints = {
  login: '/user/login',
  register: '/user/register',
  logout: '/user/logout',
  refreshToken: '/user/refresh_token',
} as const

export interface LoginPayload {
  username: string
  password: string
}

export interface RegisterPayload {
  username: string
  password: string
  email: string
  confirm_password: string
  telephone: string
}

export interface RefreshTokenPayload {
  token: string
}

export interface RefreshTokenResult {
  token: string
  expire_time: number
}

export const authendpointApi = {
  /** 登录 */
  login: (payload: LoginPayload) => {
    return request.post(authEndpoints.login, payload)
  },
  /** 注册 */
  register: (payload: RegisterPayload) => {
    return request.post(authEndpoints.register, payload)
  },
  /** 退出登录 */
  logout: () => {
    return request.post(authEndpoints.logout)
  },
  /** 刷新 token（旧 token 会立即失效，只能在过期前调用） */
  refreshToken: (payload: RefreshTokenPayload) => {
    return request.post<RefreshTokenResult>(authEndpoints.refreshToken, payload)
  },
}