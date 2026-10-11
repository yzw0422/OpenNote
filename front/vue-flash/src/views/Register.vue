<!-- 该组件用于显示注册页面 -->
<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { authendpointApi } from '../api/authEndpoints'
import { useI18n } from 'vue-i18n'
import eyeVisible from '../assets/loginicon/ic_public_password_visible.svg'
import eyeInvisible from '../assets/loginicon/ic_public_password_invisible.svg'

/* ============ 响应式状态 ============ */
/** 注册表单各字段 */
const username = ref('')
const email = ref('')
const phone = ref('')
const password = ref('')
const confirmPassword = ref('')
/** 密码是否明文显示（含确认密码，各自独立控制） */
const showPassword = ref(false)
const showConfirmPassword = ref(false)
/** 注册请求是否进行中，用于禁用按钮、防止重复提交 */
const loading = ref(false)
/** 路由实例，用于注册成功后跳转登录页 */
const router = useRouter()
const { t } = useI18n()

/* ============ 校验规则 ============ */
/** 校验邮箱：@qq.com 需为 5-11 位数字 QQ 号，其它邮箱本地名至少 2 个字符 */
function isValidEmail(value: string) {
  const email = value.trim().toLowerCase()
  if (email.endsWith('@qq.com')) {
    return /^[1-9]\d{4,10}@qq\.com$/.test(email)
  }
  return /^[\w.+-]{2,}@[\w-]+(\.[\w-]+)+$/.test(email)
}

/** 校验手机号：以 1 开头的 11 位号码 */
function isValidPhone(value: string) {
  return /^1\d{10}$/.test(value.trim())
}

/* ============ 注册相关操作 ============ */
/** 点击“登录”：跳转登录页 */
function goLogin() {
  router.push('/login')
}

/** 点击“注册”：逐项校验表单，通过后给出提示并跳转登录页 */
async function handleSubmit() {
  if (!username.value.trim()) {
    alert(t('login.enterUsername'))
    return
  }
  if (!email.value.trim()) {
    alert(t('register.enterEmail'))
    return
  }
  if (!isValidEmail(email.value)) {
    alert(t('register.invalidEmail'))
    return
  }
  if (!phone.value.trim()) {
    alert(t('register.enterPhone'))
    return
  }
  if (!isValidPhone(phone.value)) {
    alert(t('register.invalidPhone'))
    return
  }
  if (!password.value) {
    alert(t('register.enterPassword'))
    return
  }
  if (password.value.length < 6 || password.value.length > 20) {
    alert(t('register.passwordLength'))
    return
  }
  if (!confirmPassword.value) {
    alert(t('register.enterConfirmPassword'))
    return
  }
  if (password.value !== confirmPassword.value) {
    alert(t('register.passwordMismatch'))
    return
  }
  loading.value = true
  try {
    await authendpointApi.register({
      username: username.value,
      password: password.value,
      email: email.value,
      confirm_password: confirmPassword.value,
      telephone: phone.value,
    })
    alert(t('register.success'))
    router.push('/login')
  } catch (error) {
    const err = error as { response?: { data?: { detail?: string } }; message?: string }
    alert(err.response?.data?.detail || err.message || t('register.failed'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
    <!-- 注册页整屏容器，背景色铺满视口 -->
    <div class="all">
        <!-- 居中的注册卡片 -->
        <div class="card">
            <h1>{{ t('register.title') }}</h1>
            <!-- 注册表单：提交时走 handleSubmit -->
            <form class="form" novalidate @submit.prevent="handleSubmit">
                <!-- 用户名输入 -->
                <div class="field">
                    <label for="register-username">{{ t('common.username') }}</label>
                    <input
                        id="register-username"
                        v-model.trim="username"
                        type="text"
                        :placeholder="t('placeholder.username')"
                        maxlength="20"
                    >
                </div>
                <!-- 邮箱输入 -->
                <div class="field">
                    <label for="register-email">{{ t('common.email') }}</label>
                    <input
                        id="register-email"
                        v-model.trim="email"
                        type="text"
                        :placeholder="t('placeholder.email')"
                        maxlength="50"
                    >
                </div>
                <!-- 手机号输入 -->
                <div class="field">
                    <label for="register-phone">{{ t('common.phone') }}</label>
                    <input
                        id="register-phone"
                        v-model.trim="phone"
                        type="text"
                        inputmode="numeric"
                        :placeholder="t('placeholder.phone')"
                        maxlength="11"
                    >
                </div>
                <!-- 密码输入：明文/密文由 showPassword 切换 -->
                <div class="field">
                    <label for="register-password">{{ t('common.password') }}</label>
                    <div class="pwd">
                        <input
                            id="register-password"
                            v-model="password"
                            :type="showPassword ? 'text' : 'password'"
                            :placeholder="t('placeholder.password')"
                            maxlength="20"
                        >
                        <button
                            type="button"
                            class="eye"
                            :aria-label="t('login.showPassword')"
                            @click="showPassword = !showPassword"
                        >
                            <img :src="showPassword ? eyeInvisible : eyeVisible" alt="">
                        </button>
                    </div>
                </div>
                <!-- 确认密码输入：明文/密文由 showConfirmPassword 切换 -->
                <div class="field">
                    <label for="register-confirm">{{ t('common.confirmPassword') }}</label>
                    <div class="pwd">
                        <input
                            id="register-confirm"
                            v-model="confirmPassword"
                            :type="showConfirmPassword ? 'text' : 'password'"
                            :placeholder="t('placeholder.confirmPassword')"
                            maxlength="20"
                        >
                        <button
                            type="button"
                            class="eye"
                            :aria-label="t('login.hidePassword')"
                            @click="showConfirmPassword = !showConfirmPassword"
                        >
                            <img :src="showConfirmPassword ? eyeInvisible : eyeVisible" alt="">
                        </button>
                    </div>
                </div>
                <button type="submit" class="submit-btn" :disabled="loading">{{ loading ? t('register.submitting') : t('register.submit') }}</button>
            </form>
            <!-- 已有账号的用户跳转登录入口 -->
            <p class="footer">{{ t('register.existingAccount') }}<a href="#" @click.prevent="goLogin">{{ t('register.login') }}</a></p>
        </div>
    </div>
</template>

<style scoped lang="scss">
/* 整屏背景，flex 居中使卡片水平垂直居中 */
.all {
    width: 100%;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 32px 0;
    box-sizing: border-box;
}
/* 居中的注册卡片，纵向 flex 排布 */
.card {
    width: 448px;
    border-radius: 12px;
    padding: 40px 36px 32px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    align-items: center;

    /* 页面主标题 */
    h1 {
        font-family: 'Noto Serif SC';
        font-size: 32px;
        font-weight: 600;
        color: var(--text-primary);
        line-height: 44px;
        margin: 0;
    }
    /* 表单容器：纵向排列，表单项间距 14px */
    .form {
        width: 100%;
        display: flex;
        flex-direction: column;
        gap: 14px;
        margin-top: 24px;

        /* 单个表单项：标签在上，输入框在下 */
        .field {
            display: flex;
            flex-direction: column;
            gap: 6px;
            /* 字段标签 */
            label {
                font-family: 'Noto Sans SC';
                font-size: 14px;
                line-height: 20px;
                color: var(--text-primary);
            }
            /* 通用输入框样式 */
            input {
                width: 100%;
                height: 40px;
                box-sizing: border-box;
                background-color: var(--bg-card);
                border: 1px solid var(--border-color);
                border-radius: 8px;
                font-size: 15px;
                color: var(--text-primary);
                padding: 0 12px;
                outline: none;
                transition: border-color 0.2s;
                &::placeholder {
                    color: var(--text-placeholder);
                }
                /* 聚焦时边框高亮 */
                &:focus {
                    border-color: var(--accent);
                }
            }
            /* 密码框容器：相对定位以安放“显示/隐藏”按钮 */
            .pwd {
                position: relative;
                /* 明文切换按钮，悬浮在输入框右侧 */
                .eye {
                    position: absolute;
                    top: 50%;
                    right: 8px;
                    transform: translateY(-50%);
                    border: none;
                    background: transparent;
                    cursor: pointer;
                    padding: 4px;
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    img {
                        width: 18px;
                        height: 18px;
                        flex-shrink: 0;
                        object-fit: contain;
                        filter: var(--icon-secondary);
                        pointer-events: none;
                    }
                    &:hover {
                        img {
                            filter: var(--icon-text);
                        }
                    }
                }
                /* 为明文按钮右侧预留空间 */
                input {
                    padding-right: 52px;
                }
            }
        }
        /* 主注册按钮 */
        .submit-btn {
            width: 100%;
            height: 44px;
            margin-top: 8px;
            background-color: var(--accent);
            border: none;
            border-radius: 8px;
            color: var(--text-on-accent);
            font-family: 'Noto Sans SC';
            font-size: 16px;
            line-height: 24px;
            cursor: pointer;
            transition: background-color 0.2s;
            &:hover {
                background-color: var(--accent-strong);
            }
            &:disabled {
                opacity: 0.6;
                cursor: not-allowed;
            }
        }
    }
    /* 底部提示文案及登录链接 */
    .footer {
        font-family: 'Noto Sans SC';
        font-size: 14px;
        line-height: 20px;
        color: var(--text-secondary);
        margin: 24px 0 0;
        /* “登录”链接 */
        a {
            color: var(--accent);
            text-decoration: none;
            &:hover {
                color: var(--accent-strong);
                text-decoration: underline;
            }
        }
    }
}
</style>
