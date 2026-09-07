<!-- 该组件用于显示登录页面 -->
<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import eyeVisible from '../assets/loginicon/ic_public_password_visible.svg'
import eyeInvisible from '../assets/loginicon/ic_public_password_invisible.svg'

/* ============ 响应式状态 ============ */
/** 用户输入的用户名 */
const username = ref('')
/** 用户输入的密码 */
const password = ref('')
/** 密码框是否明文显示（点击“显示/隐藏”切换） */
const showPassword = ref(false)
/** 路由实例，用于登录成功后跳转首页 */
const router = useRouter()

/* ============ 登录相关操作 ============ */
/** 点击“使用测试账号”：填入演示用账号密码，便于快速体验 */
function useTestAccount() {
  username.value = 'admin'
  password.value = '123456'
}

/** 点击“注册”：跳转到注册页面 */
function handleRegister() {
  router.push('/register')
}

/** 点击“登录”：先做非空校验，通过后跳转到应用首页 */
function handleLogin() {
  if (!username.value.trim()) {
    alert('请输入用户名')
    return
  }
  if (!password.value) {
    alert('请输入密码')
    return
  }
  router.push('/')
}
</script>

<template>
    <!-- 登录页整屏容器，背景色铺满视口 -->
    <div class="all">
        <!-- 居中的登录卡片 -->
        <div class="card">
            <h1>云筏集</h1>
            <p class="subtitle">登录</p>
            <!-- 登录表单：提交时走 handleLogin -->
            <form class="form" @submit.prevent="handleLogin">
                <!-- 用户名输入 -->
                <div class="field">
                    <label for="login-username">用户名</label>
                    <input
                        id="login-username"
                        v-model.trim="username"
                        type="text"
                        placeholder="请输入用户名"
                        maxlength="20"
                    >
                </div>
                <!-- 密码输入：明文/密文由 showPassword 切换 -->
                <div class="field">
                    <label for="login-password">密码</label>
                    <div class="pwd">
                        <input
                            id="login-password"
                            v-model="password"
                            :type="showPassword ? 'text' : 'password'"
                            placeholder="请输入密码"
                            maxlength="20"
                        >
                        <button
                            type="button"
                            class="eye"
                            :class="{ on: showPassword }"
                            :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                            @click="showPassword = !showPassword"
                        >
                            <!-- 密码隐藏时显示“可见”眼睛图标，点击后切换为“不可见”图标 -->
                            <img :src="showPassword ? eyeInvisible : eyeVisible" alt="">
                        </button>
                    </div>
                </div>
                <button type="submit" class="login-btn">登录</button>
            </form>
            <!-- 快速填入测试账号 -->
            <button type="button" class="test-btn" @click="useTestAccount">使用测试账号</button>
            <!-- 未注册用户跳转注册入口 -->
            <p class="footer">没有账号？<a href="#" @click.prevent="handleRegister">注册</a></p>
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
}
/* 居中的登录卡片：白底圆角，纵向 flex 排布 */
.card {
    width: 448px;
    border-radius: 12px;
    padding: 40px 36px 32px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    align-items: center;

    /* 品牌标题 */
    h1 {
        font-family: 'Noto Serif SC';
        font-size: 32px;
        font-weight: 600;
        color: #111;
        line-height: 44px;
        margin: 0;
    }
    /* “登录”副标题 */
    .subtitle {
        font-family: 'Noto Sans SC';
        font-size: 15px;
        line-height: 22px;
        color: #787774;
        margin: 8px 0 24px;
    }
    /* 表单容器：纵向排列，表单项间距 16px */
    .form {
        width: 100%;
        display: flex;
        flex-direction: column;
        gap: 16px;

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
        /* 主登录按钮 */
        .login-btn {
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
    /* 次级的“使用测试账号”按钮 */
    .test-btn {
        width: 100%;
        height: 40px;
        margin-top: 16px;
        background-color: #faf9f4;
        border: 0.666667px solid #eaeaea;
        border-radius: 8px;
        color: #787774;
        font-family: 'Noto Sans SC';
        font-size: 14px;
        line-height: 20px;
        cursor: pointer;
        &:hover {
            background-color: #f0f0f0;
            color: #111;
        }
    }
    /* 底部提示文案及注册链接 */
    .footer {
        font-family: 'Noto Sans SC';
        font-size: 14px;
        line-height: 20px;
        color: #787774;
        margin: 24px 0 0;
        /* “注册”链接 */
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
