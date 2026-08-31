import iconEdit from '@/assets/layoutasideicon/ic_public_edit.svg'
import iconMessage from '@/assets/layoutasideicon/ic_public_message.svg'
import iconContacts from '@/assets/layoutasideicon/ic_public_contacts.svg'
import iconTime from '@/assets/layoutasideicon/ic_public_time.svg'
import iconSearch from '@/assets/layoutasideicon/ic_public_input_search.svg'
import iconGraph from '@/assets/layoutasideicon/ic_public_back.svg'
import iconProfile from '@/assets/layoutasideicon/ic_public_detail.svg'
import iconSettings from '@/assets/layoutasideicon/ic_public_settings.svg'

export interface NavigationItem {
  label: string
  to: string
  icon?: string
}

export const mainNavigation: NavigationItem[] = [
  { label: '笔记', to: '/notes', icon: iconEdit },
  { label: 'AI 对话', to: '/chat', icon: iconMessage },
  { label: '会话管理', to: '/sessions', icon: iconContacts },
  { label: '每日回顾', to: '/review', icon: iconTime },
  { label: '知识库', to: '/knowledge', icon: iconSearch },
  { label: '知识图谱', to: '/graph', icon: iconGraph },
]

export const systemNavigation: NavigationItem[] = [
  { label: '个人信息', to: '/profile', icon: iconProfile },
  { label: '设置', to: '/settings', icon: iconSettings },
  { label: '关于我们', to: '/about', icon: iconProfile },
]
