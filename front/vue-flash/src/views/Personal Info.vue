<!-- 该组件用于显示个人信息页面 -->
<script setup lang="ts">
import { reactive, ref } from 'vue'

/* ============ 类型定义 ============ */
/** 个人信息字段：label 为显示名称，value 为字段值 */
interface ProfileField {
  label: string
  value: string
}

/* ============ 响应式状态 ============ */
/** 是否处于编辑状态（控制输入框/单选按钮的显隐） */
const isEditing = ref(false)

/* ============ 常量配置 ============ */
/** 可编辑为输入框的字段（性别单独渲染为单选按钮） */
const editableLabels = ['用户名', '邮箱', '电话', '个人简介']
/** 各输入框的最大字符长度限制 */
const maxLengths: Record<string, number> = {
  用户名: 10,
  电话: 11,
  个人简介: 20,
}
/** localStorage 存储键名 */
const STORAGE_KEY = 'personal-info'

/* ============ 个人信息数据 ============ */
/** 响应式的个人信息数据，初始值用 '-' 表示暂无 */
const profileFields = reactive<ProfileField[]>([
  { label: '用户名', value: '-' },
  { label: '邮箱', value: '-' },
  { label: '电话', value: '-' },
  { label: '性别', value: '-' },
  { label: '个人简介', value: '-' },
])

/* ============ 工具函数 ============ */
/** 校验邮箱：@qq.com 需为 5-11 位数字 QQ 号，其它邮箱本地名至少 2 个字符 */
function isValidEmail(email: string) {
  const value = email.trim().toLowerCase()
  if (value.endsWith('@qq.com')) {
    return /^[1-9]\d{4,10}@qq\.com$/.test(value)
  }
  return /^[\w.+-]{2,}@[\w-]+(\.[\w-]+)+$/.test(value)
}

/** 根据字段名取字段的去除首尾空格后的值 */
function getFieldValue(label: string) {
  return profileFields.find((field) => field.label === label)!.value.trim()
}

/* ============ 本地存储持久化 ============ */
/** 把当前个人信息写入 localStorage */
function saveToStorage() {
  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify(profileFields.map((field) => ({ label: field.label, value: field.value }))),
  )
}

/** 从 localStorage 读取并回填个人信息 */
function loadFromStorage() {
  const raw = localStorage.getItem(STORAGE_KEY)
  if (!raw) return
  try {
    const saved = JSON.parse(raw) as { label: string; value: string }[]
    profileFields.forEach((field) => {
      const match = saved.find((item) => item.label === field.label)
      if (match) field.value = match.value
    })
  } catch {
    /* 忽略损坏的本地数据 */
  }
}

/* ============ 编辑相关操作 ============ */
/** 编辑前记录字段原始值的快照（供取消时还原），并把占位符 '-' 清空 */
let snapshot: Record<string, string> = {}

/** 点击“编辑”：记录快照并进入编辑态 */
function startEdit() {
  snapshot = {}
  profileFields.forEach((field) => {
    snapshot[field.label] = field.value
    if (field.value === '-') field.value = ''
  })
  isEditing.value = true
}

/** 点击“取消”：退出编辑态并把字段恢复为编辑前的快照 */
function cancelEdit() {
  isEditing.value = false
  profileFields.forEach((field) => {
    const original = snapshot[field.label]
    if (original !== undefined) field.value = original
  })
}

/** 点击“保存”：校验字段 → 去除空格/空值占位 → 持久化并退出编辑态 */
function saveEdit() {
  const email = getFieldValue('邮箱')
  const phone = getFieldValue('电话')

  if (email && !isValidEmail(email)) {
    alert('邮箱格式不正确')
    return
  }
  if (phone && !/^1\d{10}$/.test(phone)) {
    alert('电话格式不正确')
    return
  }

  profileFields.forEach((field) => {
    if (editableLabels.includes(field.label)) field.value = field.value.trim()
    if (field.value === '') field.value = '-'
  })
  saveToStorage()
  isEditing.value = false
}

/* ============ 初始化 ============ */
loadFromStorage()
</script>

<template>
    <div class="personal">
      <h1>个人信息
        <button v-if="!isEditing" class="edit" @click="startEdit">编辑</button>
        <span v-else class="edit-group">
            <button class="edit" @click="cancelEdit"><img src="../assets/personalinfoicon/ic_public_cancel.svg">取消</button>
            <button class="edit save" @click="saveEdit"><img src="../assets/personalinfoicon/ic_public_save.svg">保存</button>
        </span>
      </h1>
      <div class="content" :class="{ editing: isEditing }">
        <div class="photo">
            <span class="avatar"><img src="../assets/logo.svg" alt="头像"></span>
        </div>
        <div v-for="field in profileFields" :key="field.label" class="field">
            <span class="label">{{ field.label }}</span>
            <input v-if="isEditing && editableLabels.includes(field.label)" v-model="field.value" class="value-input" :maxlength="maxLengths[field.label]" :inputmode="field.label === '电话' ? 'numeric' : undefined">
            <div v-else-if="isEditing && field.label === '性别'" class="gender">
                <label><input type="radio" v-model="field.value" value="男">男</label>
                <label><input type="radio" v-model="field.value" value="女">女</label>
            </div>
            <span v-else class="value">{{ field.value }}</span>
        </div>
      </div>
      <button class="change"><img src="../assets/layoutasideicon/ic_public_lock.svg">修改密码</button>
    </div>
</template>

<style scoped lang="scss">
.personal {
    width:672px;
    height:523px;
    margin-left:422px;
    margin-top:32px;
    h1 {
        font-family: Noto Serif SC;
        font-size: 24px;
        font-weight: 500;
        .edit {
            margin-left: 460px;
            border-color:#eaeaea;
            border-radius:8px;
            border-style:solid;
            border-width:0.666667px;
            color:#787774;
            font-size:14px;
            line-height:20px;
            padding:8px 16px;
            text-align:center;
            background-color: #faf9f4;
            cursor: pointer;
            &:hover {
                background-color: #f0f0f0;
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
                background-color: #1f6c9f;
                border-color: #1f6c9f;
                color: #fff;
                img {
                    filter: brightness(0) invert(1);
                }
                &:hover {
                    background-color: #1d4ed8;
                }
            }
        }
    }
    .content {
        width:624px;
        height:400px;
        background-color: #fff;
        border-color:#eaeaea;
        border-radius:12px;
        border-style:solid;
        border-width:0.666667px;
        color:#111;
        padding:24px;
        margin-top:20px;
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
        border-top: 1px solid #eaeaea;
        .label {
            width: 80px;
            font-size: 14px;
            color: #787774;
        }
        .value {
            font-size: 15px;
            color: #111;
        }
        .value-input {
            width: 200px;
            box-sizing: border-box;
            border: 1px solid #eaeaea;
            border-radius: 8px;
            border-width:2px;
            background-color: #f7f6f3;
            font-size: 15px;
            color: #111;
            padding: 6px 12px;
            outline: none;
            &:focus {
                border-color: #1f6c9f;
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
                color: #111;
                cursor: pointer;
            }
            input[type='radio'] {
                width: 16px;
                height: 16px;
                margin: 0;
                accent-color: #1f6c9f;
                cursor: pointer;
            }
        }
    }
    .photo {
        width:100%;
        padding: 0 0 16px;
        margin-bottom: 16px;
        .avatar {
            display: block;
            width: 64px;
            height: 64px;
            border-radius: 50%;
            overflow: hidden;
            border: 1px solid #eaeaea;
            background-color: #faf9f4;
            img {
                width: 100%;
                height: 100%;
                object-fit: cover;
            }
        }
    }
    .change {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            border-color:#eaeaea;
            border-radius:8px;
            border-style:solid;
            border-width:0.666667px;
            color:#787774;
            font-size:14px;
            line-height:20px;
            padding:8px 16px;
            text-align:center;
            background-color: #faf9f4;
            cursor: pointer;
            margin-top: 25px;
            &:hover {
                background-color: #f0f0f0;
            }
            img {
                width:16px;
                height:16px;
                flex-shrink: 0;
                object-fit: contain;
                filter: brightness(0) invert(0.47);
            }
    }
}
</style>
