<!-- 该组件用于显示注册页面 -->
<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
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
/** 路由实例，用于注册成功后跳转登录页 */
const router = useRouter()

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
function handleSubmit() {
  if (!username.value.trim()) {
    alert('请输入用户名')
    return
  }
  if (!email.value.trim()) {
    alert('请输入邮箱')
    return
  }
  if (!isValidEmail(email.value)) {
    alert('邮箱格式不正确')
    return
  }
  if (!phone.value.trim()) {
    alert('请输入手机号')
    return
  }
  if (!isValidPhone(phone.value)) {
    alert('手机号格式不正确')
    return
  }
  if (!password.value) {
    alert('请输入密码')
    return
  }
  if (password.value.length < 6 || password.value.length > 20) {
    alert('密码长度需为 6-20 位')
    return
  }
  if (!confirmPassword.value) {
    alert('请再次输入密码')
    return
  }
  if (password.value !== confirmPassword.value) {
    alert('两次输入的密码不一致')
    return
  }
  alert('注册成功，请登录')
  router.push('/login')
}
</script>

<template>
    <!-- 注册页整屏容器，背景色铺满视口 -->
    <div class="all">
        <!-- 居中的注册卡片 -->
        <div class="card">
            <h1>注册</h1>
            <p class="subtitle">注册</p>
            <!-- 注册表单：提交时走 handleSubmit -->
            <form class="form" novalidate @submit.prevent="handleSubmit">
                <!-- 用户名输入 -->
                <div class="field">
                    <label for="register-username">用户名</label>
                    <input
                        id="register-username"
                        v-model.trim="username"
                        type="text"
                        placeholder="请输入用户名"
                        maxlength="20"
                    >
                </div>
                <!-- 邮箱输入 -->
                <div class="field">
                    <label for="register-email">邮箱</label>
                    <input
                        id="register-email"
                        v-model.trim="email"
                        type="text"
                        placeholder="请输入邮箱"
                        maxlength="50"
                    >
                </div>
                <!-- 手机号输入 -->
                <div class="field">
                    <label for="register-phone">手机号</label>
                    <input
                        id="register-phone"
                        v-model.trim="phone"
                        type="text"
                        inputmode="numeric"
                        placeholder="请输入手机号"
                        maxlength="11"
                    >
                </div>
                <!-- 密码输入：明文/密文由 showPassword 切换 -->
                <div class="field">
                    <label for="register-password">密码</label>
                    <div class="pwd">
                        <input
                            id="register-password"
                            v-model="password"
                            :type="showPassword ? 'text' : 'password'"
                            placeholder="请输入密码"
                            maxlength="20"
                        >
                        <button
                            type="button"
                            class="eye"
                            aria-label="切换密码可见性"
                            @click="showPassword = !showPassword"
                        >
                            <img :src="showPassword ? eyeInvisible : eyeVisible" alt="">
                        </button>
                    </div>
                </div>
                <!-- 确认密码输入：明文/密文由 showConfirmPassword 切换 -->
                <div class="field">
                    <label for="register-confirm">确认密码</label>
                    <div class="pwd">
                        <input
                            id="register-confirm"
                            v-model="confirmPassword"
                            :type="showConfirmPassword ? 'text' : 'password'"
                            placeholder="请再次输入密码"
                            maxlength="20"
                        >
                        <button
                            type="button"
                            class="eye"
                            aria-label="切换确认密码可见性"
                            @click="showConfirmPassword = !showConfirmPassword"
                        >
                            <img :src="showConfirmPassword ? eyeInvisible : eyeVisible" alt="">
                        </button>
                    </div>
                </div>
                <button type="submit" class="submit-btn">注册</button>
            </form>
            <!-- 已有账号的用户跳转登录入口 -->
            <p class="footer">已有账号？<a href="#" @click.prevent="goLogin">登录</a></p>
        </div>
    </div>
</template>

<style scoped lang="scss">
/* 整屏背景，flex 居中使卡片水平垂直居中 */
.all {
    width: 100%;
    min-height: 100vh;
    background-color: #faf9f4;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 32px 0;
    box-sizing: border-box;
}
/* 居中的注册卡片：白底圆角，纵向 flex 排布 */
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
        color: #111;
        line-height: 44px;
        margin: 0;
    }
    /* “注册”副标题 */
    .subtitle {
        font-family: 'Noto Sans SC';
        font-size: 15px;
        line-height: 22px;
        color: #787774;
        margin: 8px 0 24px;
    }
    /* 表单容器：纵向排列，表单项间距 14px */
    .form {
        width: 100%;
        display: flex;
        flex-direction: column;
        gap: 14px;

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
                color: #111;
            }
            /* 通用输入框样式 */
            input {
                width: 100%;
                height: 40px;
                box-sizing: border-box;
                background-color: #fff;
                border: 1px solid #eaeaea;
                border-radius: 8px;
                font-size: 15px;
                color: #111;
                padding: 0 12px;
                outline: none;
                transition: border-color 0.2s;
                &::placeholder {
                    color: #b8b6b0;
                }
                /* 聚焦时边框高亮 */
                &:focus {
                    border-color: #1f6c9f;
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
                        filter: brightness(0) invert(0.47);
                        pointer-events: none;
                    }
                    &:hover {
                        img {
                            filter: brightness(0) invert(0);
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
            background-color: #1f6c9f;
            border: none;
            border-radius: 8px;
            color: #fff;
            font-family: 'Noto Sans SC';
            font-size: 16px;
            line-height: 24px;
            cursor: pointer;
            transition: background-color 0.2s;
            &:hover {
                background-color: #1d4ed8;
            }
        }
    }
    /* 底部提示文案及登录链接 */
    .footer {
        font-family: 'Noto Sans SC';
        font-size: 14px;
        line-height: 20px;
        color: #787774;
        margin: 24px 0 0;
        /* “登录”链接 */
        a {
            color: #1f6c9f;
            text-decoration: none;
            &:hover {
                color: #1d4ed8;
                text-decoration: underline;
            }
        }
    }
}
</style>
