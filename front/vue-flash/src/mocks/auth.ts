/** 登录/注册 mock：后端未就绪时用于进入应用，切换为 false 即走真实接口 */
export const MOCK_AUTH_ENABLED = false

/** base64url 编码，生成浏览器可解析的伪 JWT */
function base64UrlEncode(value: string) {
  const bytes = new TextEncoder().encode(value)
  let binary = ''
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte)
  })
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

/** 生成带 exp 的伪 JWT，让路由守卫和 token 过期判断正常工作 */
function createMockToken(username: string) {
  const header = base64UrlEncode(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
  const payload = base64UrlEncode(
    JSON.stringify({
      user_id: 'mock-user',
      username,
      email: 'mock@example.com',
      exp: Math.floor(Date.now() / 1000) + 24 * 60 * 60,
    }),
  )
  return `${header}.${payload}.mock-signature`
}

export interface MockLoginPayload {
  username: string
  password: string
}

export interface MockRegisterPayload extends MockLoginPayload {
  email: string
  confirm_password: string
  telephone: string
}

export function mockLogin(payload: MockLoginPayload) {
  return Promise.resolve({
    message: '登录成功',
    user: { username: payload.username, email: 'mock@example.com' },
    token: createMockToken(payload.username),
  })
}

export function mockRegister(payload: MockRegisterPayload) {
  return Promise.resolve({
    status: 200,
    message: '注册成功',
    user: { username: payload.username, email: payload.email },
    token: createMockToken(payload.username),
  })
}

export function mockLogout() {
  return Promise.resolve(null)
}
