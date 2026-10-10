<!-- 该组件用于显示修改密码弹窗 -->
<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import iconLock from '../assets/layoutasideicon/ic_public_lock.svg'

const { t } = useI18n()

/* 关闭弹窗 / 提交修改密码，由父组件监听 */
const emit = defineEmits<{
  close: []
  submit: [{ old_password: string; new_password: string; confirm_password: string }]
}>()

/* 表单字段 */
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')

/** 校验后向上抛出提交事件，由父组件调用后端 */
function handleSubmit() {
  if (!oldPassword.value) {
    alert(t('password.oldPlaceholder'))
    return
  }
  if (newPassword.value.length < 6) {
    alert(t('register.passwordLength'))
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    alert(t('register.passwordMismatch'))
    return
  }
  emit('submit', {
    old_password: oldPassword.value,
    new_password: newPassword.value,
    confirm_password: confirmPassword.value,
  })
}
</script>

<template>
    <!-- 遮罩层：居中承载修改密码弹窗，点击遮罩关闭 -->
    <div class="mask" @click.self="emit('close')">
        <div class="dialog">
            <h2 class="title">{{ t('password.title') }}</h2>
            <!-- 修改密码表单 -->
            <form class="form" @submit.prevent="handleSubmit">
                <!-- 原密码 -->
                <div class="field">
                    <label for="old-password">{{ t('password.oldPassword') }}</label>
                    <input
                        id="old-password"
                        v-model="oldPassword"
                        type="password"
                        :placeholder="t('password.oldPlaceholder')"
                        maxlength="20"
                    >
                </div>
                <!-- 新密码 -->
                <div class="field">
                    <label for="new-password">{{ t('password.newPassword') }}</label>
                    <input
                        id="new-password"
                        v-model="newPassword"
                        type="password"
                        :placeholder="t('password.newPlaceholder')"
                        maxlength="20"
                    >
                </div>
                <!-- 确认新密码 -->
                <div class="field">
                    <label for="confirm-password">{{ t('password.confirmPassword') }}</label>
                    <input
                        id="confirm-password"
                        v-model="confirmPassword"
                        type="password"
                        :placeholder="t('password.confirmPlaceholder')"
                        maxlength="20"
                    >
                </div>
                <!-- 操作按钮 -->
                <div class="actions">
                    <button type="button" class="btn cancel" @click="emit('close')">{{ t('password.cancel') }}</button>
                    <button type="submit" class="btn submit"><img :src="iconLock" alt="">{{ t('password.submit') }}</button>
                </div>
            </form>
        </div>
    </div>
</template>

<style scoped lang="scss">
/* 遮罩层：铺满视口，半透明背景，居中弹窗 */
.mask {
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: rgba(0, 0, 0, 0.4);
}
/* 弹窗卡片 */
.dialog {
    width: 400px;
    box-sizing: border-box;
    background-color: var(--bg-card);
    border: 0.666667px solid var(--border-color);
    border-radius: 12px;
    padding: 28px 28px 24px;
    /* 标题 */
    .title {
        font-family: 'Noto Serif SC';
        font-size: 18px;
        font-weight: 500;
        line-height: 28px;
        color: var(--text-primary);
        margin: 0 0 20px;
    }
    /* 表单：纵向排列，字段间距 16px */
    .form {
        display: flex;
        flex-direction: column;
        gap: 16px;
        /* 单个表单项：标签在上，输入框在下 */
        .field {
            display: flex;
            flex-direction: column;
            gap: 6px;
            label {
                font-family: 'Noto Sans SC';
                font-size: 14px;
                line-height: 20px;
                color: #787774;
            }
            input {
                width: 100%;
                height: 40px;
                box-sizing: border-box;
                background-color: #F7F6F3;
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
                &:focus {
                    border-color: var(--accent);
                }
            }
        }
        /* 底部按钮：靠右排列 */
        .actions {
            display: flex;
            justify-content: flex-end;
            gap: 12px;
            margin-top: 8px;
            .btn {
                height: 40px;
                padding: 0 20px;
                border-radius: 8px;
                font-family: 'Noto Sans SC';
                font-size: 14px;
                line-height: 22px;
                cursor: pointer;
                transition:
                    background-color 0.2s,
                    color 0.2s;
            }
            /* 取消：次级按钮 */
            .cancel {
                background-color: var(--bg-card);
                border: 1px solid var(--border-color);
                color: var(--text-secondary);
                &:hover {
                    background-color: var(--bg-hover);
                    color: var(--text-primary);
                }
            }
            /* 修改密码：主按钮 */
            .submit {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                background-color: var(--accent);
                border: none;
                color: var(--text-on-accent);
                img {
                    width: 18px;
                    height: 18px;
                    flex-shrink: 0;
                    object-fit: contain;
                    filter: var(--icon-inverse);
                }
                &:hover {
                    background-color: var(--accent-strong);
                }
            }
        }
    }
}
</style>
