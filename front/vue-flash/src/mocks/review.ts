// TEMP-MOCK: 每日回顾假后端。无需启动服务即可预览复习列表、出题、判题等交互。
// 将 MOCK_REVIEW_ENABLED 改为 false 即恢复真实接口。

import type { ReviewItem, ReviewListData, ReviewQuestion } from '@/types'

export const MOCK_REVIEW_ENABLED = true

/** 内存复习记录，模拟后端持久化，保证标记完成后次数与刷新同步 */
const reviewStore: ReviewItem[] = [
  {
    review_id: 'r1',
    note_id: 'n1',
    title: 'React Hooks 核心原理',
    content_preview:
      'useState 和 useEffect 是 React 最常用的两个 Hook。useState 用于在函数组件中管理状态，useEffect 用于处理副作用……',
    tags: ['React', '前端', 'Hooks'],
    category: '前端开发',
    review_count: 3,
    last_reviewed_at: '2026-09-16T10:00:00Z',
    interval_days: 2,
  },
  {
    review_id: 'r2',
    note_id: 'n2',
    title: '数据库索引与查询优化',
    content_preview:
      'B+ 树索引是关系型数据库中最常用的索引结构。合理使用索引可以大幅提升查询性能，但过多的索引会拖慢写入速度……',
    tags: ['数据库', 'MySQL', '性能'],
    category: '后端开发',
    review_count: 1,
    last_reviewed_at: '2026-09-15T08:30:00Z',
    interval_days: 4,
  },
  {
    review_id: 'r3',
    note_id: 'n3',
    title: 'TCP 三次握手与四次挥手',
    content_preview:
      'TCP 建立连接需要三次握手，确保双方都具备收发能力。断开连接则需要四次挥手，因为 TCP 连接是全双工的……',
    tags: ['网络', 'TCP/IP', '面试'],
    category: '计算机网络',
    review_count: 5,
    last_reviewed_at: '2026-09-14T20:15:00Z',
    interval_days: 7,
  },
]

/** 每个笔记的题目变体，随机返回以模拟「重新生成」 */
const questionBank: Record<string, ReviewQuestion[]> = {
  n1: [
    {
      question: '在 React 函数组件中，下面哪个 Hook 用于处理副作用？',
      choices: ['useState', 'useEffect', 'useMemo', 'useRef'],
      answer: 'useEffect',
    },
    {
      question: 'useState 返回的数组第二个元素是什么？',
      choices: ['当前状态值', '更新状态的函数', '初始状态', '副作用清理函数'],
      answer: '更新状态的函数',
    },
  ],
  n2: [
    {
      question: '关于数据库索引，下列说法正确的是？',
      choices: [
        '索引越多查询越快，应尽量多加索引',
        'B+ 树索引会加快写入速度',
        '索引能提升查询性能，但会降低写入性能',
        '索引对范围查询没有帮助',
      ],
      answer: '索引能提升查询性能，但会降低写入性能',
    },
    {
      question: '关系型数据库中最常用的索引结构是？',
      choices: ['哈希表', 'B+ 树', '红黑树', '跳表'],
      answer: 'B+ 树',
    },
  ],
  n3: [
    {
      question: 'TCP 断开连接需要几次挥手？',
      choices: ['一次', '两次', '三次', '四次'],
      answer: '四次',
    },
    {
      question: 'TCP 建立连接需要几次握手？',
      choices: ['一次', '两次', '三次', '四次'],
      answer: '三次',
    },
  ],
}

const INTERVALS = [1, 2, 4, 7, 15, 30]

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function nextInterval(count: number): number {
  if (count < INTERVALS.length) return INTERVALS[count] ?? INTERVALS[0] ?? 1
  return INTERVALS[INTERVALS.length - 1] ?? 30
}

export async function mockReviewToday(): Promise<ReviewListData> {
  await sleep(600)
  return { reviews: reviewStore.map((item) => ({ ...item })), total_count: reviewStore.length }
}

export async function mockReviewDone(noteId: string): Promise<null> {
  await sleep(200)
  const item = reviewStore.find((r) => r.note_id === noteId)
  if (item) {
    item.review_count += 1
    item.interval_days = nextInterval(item.review_count)
    item.last_reviewed_at = new Date().toISOString()
  }
  return null
}

export async function mockReviewQuestion(noteId: string): Promise<ReviewQuestion> {
  await sleep(900)
  const variants = questionBank[noteId] ?? questionBank.n1 ?? []
  const picked = variants[Math.floor(Math.random() * variants.length)]
  if (!picked) return { question: '', choices: [], answer: '' }
  return { ...picked, choices: [...picked.choices] }
}
