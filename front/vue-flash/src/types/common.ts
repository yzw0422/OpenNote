export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

export interface UserInfo {
  id?: string
  user_id?: string
  uuid?: string
  username: string
  email: string
  telephone?: string
  avatar?: string
}

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
