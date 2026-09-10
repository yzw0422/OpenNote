<!-- 该组件用于显示个人信息页面 -->
<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import defaultAvatar from '../assets/logo.svg'
import iconCamera from '../assets/personalinfoicon/ic_public_camera.svg'
import ChangePassword from './Change password.vue'

const { t } = useI18n()

/* ============ 修改密码弹窗状态 ============ */
/** 是否显示修改密码弹窗 */
const showPasswordDialog = ref(false)

/* ============ 类型定义 ============ */
/** 个人信息字段：key 为稳定标识，label 由 i18n 渲染 */
type FieldKey = 'username' | 'email' | 'phone' | 'gender' | 'bio'

interface ProfileField {
  key: FieldKey
  value: string
}

/* ============ 响应式状态 ============ */
/** 是否处于编辑状态（控制输入框/单选按钮的显隐） */
const isEditing = ref(false)

/* ============ 常量配置 ============ */
/** 可编辑为输入框的字段（性别单独渲染为单选按钮） */
const editableKeys: FieldKey[] = ['username', 'email', 'phone', 'bio']
/** 各输入框的最大字符长度限制 */
const maxLengths: Record<string, number> = {
  username: 10,
  phone: 11,
  bio: 20,
}
/** 旧版本用中文字段名作为 key 时的映射，便于迁移 localStorage 数据 */
const legacyLabelToKey: Record<string, FieldKey> = {
  用户名: 'username',
  邮箱: 'email',
  电话: 'phone',
  性别: 'gender',
  个人简介: 'bio',
}
/** localStorage 存储键名 */
const STORAGE_KEY = 'personal-info'
/** localStorage 中头像的存储键名 */
const AVATAR_KEY = 'personal-avatar'

/* ============ 个人信息数据 ============ */
/** 响应式的个人信息数据，初始值用 '-' 表示暂无 */
const profileFields = reactive<ProfileField[]>([
  { key: 'username', value: '-' },
  { key: 'email', value: '-' },
  { key: 'phone', value: '-' },
  { key: 'gender', value: '-' },
  { key: 'bio', value: '-' },
])

/** 字段 key 对应的翻译 key（common 命名空间） */
const fieldLabelKeys: Record<FieldKey, string> = {
  username: 'common.username',
  email: 'common.email',
  phone: 'common.phone',
  gender: 'common.gender',
  bio: 'common.bio',
}

/* ============ 头像状态 ============ */
/** 头像图片（压缩后的 base64 data URL），为空时显示默认 logo */
const avatarDataUrl = ref('')
/** 隐藏的文件选择框 DOM 引用 */
const avatarInput = ref<HTMLInputElement | null>(null)

/* ============ 工具函数 ============ */
/** 根据字段 key 取字段的去除首尾空格后的值 */
function getFieldValue(key: FieldKey) {
  return profileFields.find((field) => field.key === key)!.value.trim()
}

/** 渲染字段值（性别以 code 存储，需翻译；其余字段为空时显示 '-'） */
function displayValue(field: ProfileField) {
  if (field.key === 'gender') {
    if (field.value === 'male') return t('common.male')
    if (field.value === 'female') return t('common.female')
  }
  return field.value || '-'
}

/* ============ 本地存储持久化 ============ */
/** 把当前个人信息写入 localStorage */
function saveToStorage() {
  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify(profileFields.map((field) => ({ key: field.key, value: field.value }))),
  )
}

/** 从 localStorage 读取并回填个人信息（兼容旧版以中文为 key 的数据） */
function loadFromStorage() {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (!raw) return
  try {
    const saved = JSON.parse(raw) as { key?: string; label?: string; value: string }[]
    profileFields.forEach((field) => {
      const match = saved.find(
        (item) => item.key === field.key || legacyLabelToKey[item.label ?? ''] === field.key,
      )
      if (match) field.value = match.value
    })
  } catch {
    /* 忽略损坏的本地数据 */
  }
}

/* ============ 头像上传 ============ */
/** 从 localStorage 读取并回填头像 */
function loadAvatar() {
  avatarDataUrl.value = localStorage.getItem(AVATAR_KEY) || ''
}

/** 把选中文件读取为 data URL（Promise 化 FileReader） */
function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result as string)
    reader.onerror = () => reject(new Error('图片读取失败'))
    reader.readAsDataURL(file)
  })
}

/** 居中裁剪成正方形并缩放，再压缩成 JPEG 的 data URL，避免超出 localStorage 容量 */
function cropAndCompress(dataUrl: string, maxSize: number): Promise<string> {
  return new Promise((resolve, reject) => {
    const image = new Image()
    image.onload = () => {
      const side = Math.min(image.naturalWidth, image.naturalHeight)
      const sx = (image.naturalWidth - side) / 2
      const sy = (image.naturalHeight - side) / 2
      const size = Math.min(maxSize, side)
      const canvas = document.createElement('canvas')
      canvas.width = size
      canvas.height = size
      const ctx = canvas.getContext('2d')
      if (!ctx) {
        reject(new Error('浏览器不支持 canvas'))
        return
      }
      ctx.drawImage(image, sx, sy, side, side, 0, 0, size, size)
      resolve(canvas.toDataURL('image/jpeg', 0.85))
    }
    image.onerror = () => reject(new Error('图片加载失败'))
    image.src = dataUrl
  })
}

/** 用户选择文件后：校验 → 裁剪压缩 → 预览并持久化 */
async function onPickAvatar(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    alert(t('profile.notImage'))
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    alert(t('profile.imageTooLarge'))
    return
  }
  try {
    const raw = await readFileAsDataUrl(file)
    avatarDataUrl.value = await cropAndCompress(raw, 256)
    localStorage.setItem(AVATAR_KEY, avatarDataUrl.value)
  } catch {
    alert(t('profile.uploadFailed'))
  }
}

/* ============ 编辑相关操作 ============ */
/** 编辑前记录字段原始值的快照（供取消时还原），并把占位符 '-' 清空 */
let snapshot: Record<string, string> = {}

/** 点击“编辑”：记录快照并进入编辑态 */
/* 查找 profileFields 各个信息，如果有 '-'，那就清空 value。 */
function startEdit() {
  snapshot = {}
  profileFields.forEach((field) => {
    snapshot[field.key] = field.value
    if (field.value === '-') field.value = ''
  })
  isEditing.value = true
}

/** 点击“取消”：退出编辑态并把字段恢复为编辑前的快照 */
function cancelEdit() {
  isEditing.value = false
  profileFields.forEach((field) => {
    const original = snapshot[field.key]
    if (original !== undefined) field.value = original
  })
}

/** 点击“保存”：校验字段 → 去除空格/空值占位 → 持久化并退出编辑态 */
function saveEdit() {
  const email = getFieldValue('email')
  const phone = getFieldValue('phone')

  if (email && !/^[\w.+-]+@[\w-]+(\.[\w-]+)+$/.test(email)) {
    alert(t('profile.emailInvalid'))
    return
  }
  if (phone && !/^1\d{10}$/.test(phone)) {
    alert(t('profile.phoneInvalid'))
    return
  }

  profileFields.forEach((field) => {
    if (editableKeys.includes(field.key)) field.value = field.value.trim()
    if (field.value === '') field.value = '-'
  })
  saveToStorage()
  isEditing.value = false
}

/* ============ 初始化 ============ */
loadFromStorage()
loadAvatar()
</script>

<template>
    <div class="personal">
      <h1>{{ t('profile.title') }}
        <button v-if="!isEditing" class="edit" @click="startEdit">{{ t('profile.edit') }}</button>
        <span v-else class="edit-group">
            <button class="edit" @click="cancelEdit"><img src="../assets/personalinfoicon/ic_public_cancel.svg">{{ t('profile.cancel') }}</button>
            <button class="edit save" @click="saveEdit"><img src="../assets/personalinfoicon/ic_public_save.svg">{{ t('profile.save') }}</button>
        </span>
      </h1>
      <div class="content" :class="{ editing: isEditing }">
        <div class="photo">
            <span class="avatar" :class="{ editable: isEditing }" :title="t('profile.changeAvatar')" @click="isEditing && avatarInput?.click()">
                <img :src="avatarDataUrl || defaultAvatar" :alt="t('profile.avatarAlt')">
                <img class="camera" :src="iconCamera" :alt="t('profile.changeAvatar')">
            </span>
            <input ref="avatarInput" type="file" accept="image/*" class="avatar-input" @change="onPickAvatar">
        </div>
        <div v-for="field in profileFields" :key="field.key" class="field">
            <span class="label">{{ t(fieldLabelKeys[field.key]) }}</span>
            <input
                v-if="isEditing && editableKeys.includes(field.key)"
                v-model="field.value"
                class="value-input"
                :maxlength="maxLengths[field.key]"
                :inputmode="field.key === 'phone' ? 'numeric' : undefined"
            >
            <div v-else-if="isEditing && field.key === 'gender'" class="gender">
                <label><input type="radio" v-model="field.value" value="male">{{ t('common.male') }}</label>
                <label><input type="radio" v-model="field.value" value="female">{{ t('common.female') }}</label>
            </div>
            <span v-else class="value">{{ displayValue(field) }}</span>
        </div>
      </div>
      <button class="change" @click="showPasswordDialog = true"><img src="../assets/layoutasideicon/ic_public_lock.svg">{{ t('profile.changePassword') }}</button>
      <!-- 修改密码弹窗 -->
      <ChangePassword v-if="showPasswordDialog" @close="showPasswordDialog = false" />
    </div>
</template>

<style scoped lang="scss">
.personal {
    width: 672px;
    box-sizing: border-box;
    margin-left: 422px;
    margin-top: 32px;
    h1 {
        font-family: Noto Serif SC;
        font-size: 24px;
        font-weight: 500;
        color: var(--text-primary);
        margin: 0;
        .edit {
            margin-left: 460px;
            border-color: var(--border-color);
            border-radius: 8px;
            border-style: solid;
            border-width: 0.666667px;
            color: var(--text-secondary);
            font-size: 14px;
            line-height: 20px;
            padding: 8px 16px;
            text-align: center;
            background-color: var(--bg-card);
            cursor: pointer;
            &:hover {
                background-color: var(--bg-hover);
            }
        }
        .edit-group {
            margin-left: 346px;
            display: inline-flex;
            align-items: center;
            gap: 8px;
            .edit {
                margin-left: 0;
                display: inline-flex;
                align-items: center;
                gap: 6px;
                img {
                    width: 16px;
                    height: 16px;
                    flex-shrink: 0;
                    object-fit: contain;
                }
            }
            .save {
                background-color: var(--accent);
                border-color: var(--accent);
                color: var(--text-on-accent);
                img {
                    filter: var(--icon-inverse);
                }
                &:hover {
                    background-color: var(--accent-strong);
                }
            }
        }
    }
    .content {
        width: 624px;
        height: 400px;
        background-color: var(--bg-card);
        border-color: var(--border-color);
        border-radius: 12px;
        border-style: solid;
        border-width: 0.666667px;
        color: var(--text-primary);
        padding: 24px;
        margin-top: 20px;
        box-sizing: border-box;
        overflow: hidden;
        &.editing {
            height: 440px;
        }
    }
    .field {
        margin: 0 -24px;
        padding: 16px 24px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        border-top: 1px solid var(--border-color);
        .label {
            width: 80px;
            font-size: 14px;
            color: var(--text-secondary);
        }
        .value {
            font-size: 15px;
            color: var(--text-primary);
        }
        .value-input {
            width: 200px;
            box-sizing: border-box;
            border: 2px solid var(--border-color);
            border-radius: 8px;
            background-color: var(--bg-soft);
            font-size: 15px;
            color: var(--text-primary);
            padding: 6px 12px;
            outline: none;
            &:focus {
                border-color: var(--accent);
            }
        }
        .gender {
            display: flex;
            align-items: center;
            gap: 24px;
            label {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                font-size: 15px;
                color: var(--text-primary);
                cursor: pointer;
            }
            input[type='radio'] {
                width: 16px;
                height: 16px;
                margin: 0;
                accent-color: var(--accent);
                cursor: pointer;
            }
        }
    }
    .photo {
        width: 100%;
        padding: 0 0 16px;
        margin-bottom: 16px;
        .avatar {
            position: relative;
            display: block;
            width: 64px;
            height: 64px;
            border-radius: 50%;
            overflow: hidden;
            border: 1px solid var(--border-color);
            background-color: var(--bg-soft);
            &.editable {
                cursor: pointer;
            }
            img {
                width: 100%;
                height: 100%;
                object-fit: cover;
            }
            .camera {
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                width: 24px;
                height: 24px;
                filter: var(--icon-inverse);
                opacity: 0;
                transition: opacity 0.2s;
                pointer-events: none;
            }
            &::after {
                content: '';
                position: absolute;
                inset: 0;
                border-radius: 50%;
                background-color: rgba(0, 0, 0, 0);
                transition: background-color 0.2s;
            }
            &.editable:hover::after {
                background-color: rgba(0, 0, 0, 0.35);
            }
            &.editable:hover .camera {
                opacity: 1;
            }
        }
        .avatar-input {
            display: none;
        }
    }
    .change {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        border-color: var(--border-color);
        border-radius: 8px;
        border-style: solid;
        border-width: 0.666667px;
        color: var(--text-secondary);
        font-size: 14px;
        line-height: 20px;
        padding: 8px 16px;
        text-align: center;
        background-color: var(--bg-card);
        cursor: pointer;
        margin-top: 25px;
        &:hover {
            background-color: var(--bg-hover);
        }
        img {
            width: 16px;
            height: 16px;
            flex-shrink: 0;
            object-fit: contain;
            filter: var(--icon-secondary);
        }
    }
}
</style>
