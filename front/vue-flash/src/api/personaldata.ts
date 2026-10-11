import request from '@/utils/request'

/** 后端用户接口路径（后端无 /api 前缀，由 vite 代理 rewrite 去掉） */
const userEndpoints = {
  detail: '/user/detail',
  update: '/user/update',
  resetPassword: '/user/reset_password',
  upload: '/file/upload',
  image: '/file/image',
} as const

/** 用户资料：只声明页面用得到的字段 */
export interface UserProfile {
  username: string
  email: string
  telephone: string | null
  gender: number | null
  bio: string | null
  avatar: string | null
}

/** 更新资料请求体（email 后端不支持修改，故不含 email） */
export interface UpdateProfilePayload {
  username?: string
  telephone?: string
  gender?: number
  bio?: string
  avatar?: string
}

/** 修改密码请求体 */
export interface ResetPasswordPayload {
  old_password: string
  new_password: string
  confirm_password: string
}

export const personalDataApi = {
  /** 获取当前登录用户资料 */
  getProfile: (): Promise<UserProfile> => {
    return request.get<UserProfile>(userEndpoints.detail)
  },

  /** 更新资料；后端会使旧 token 失效并下发新 token */
  updateProfile: (payload: UpdateProfilePayload) => {
    return request.post(userEndpoints.update, payload)
  },

  /** 修改密码；后端会使旧 token 失效并下发新 token */
  resetPassword: (payload: ResetPasswordPayload) => {
    return request.post(userEndpoints.resetPassword, payload)
  },

  /** 上传头像（multipart），成功后后端会更新用户 avatar 字段 */
  uploadAvatar: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request.post(userEndpoints.upload, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  /** 通过后端鉴权代理接口获取图片二进制（需带 token，故不能直接用 <img src>） */
  getImage: (url: string): Promise<Blob> => {
    return request.post<Blob>(userEndpoints.image, null, {
      params: { url },
      responseType: 'blob',
    })
  },
}
