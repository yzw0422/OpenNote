import request from '@/utils/request'

const authEndpoints = {
  login: '/user/login',
  register: '/user/register',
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

export const authendpointApi = {
  /** 登录 */
  login: (payload: LoginPayload) => {
    return request.post(authEndpoints.login, payload)
  },
  /** 注册 */
  register: (payload: RegisterPayload) => {
    return request.post(authEndpoints.register, payload)
  }
}