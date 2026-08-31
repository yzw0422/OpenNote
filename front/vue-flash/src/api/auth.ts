import client from './client'
import { endpoints } from './endpoints'
import type { UserInfo } from '@/types/common'

export interface LoginResponse {
  token: string
  user: UserInfo
}

export const authApi = {
  login: (username: string, password: string) =>
    client.post<LoginResponse>(endpoints.login, { username, password }),
  profile: () => client.get<{ data: UserInfo }>(endpoints.profile),
  logout: () => client.post(endpoints.logout),
}
