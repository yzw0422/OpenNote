// TEMP-MOCK: 每日回顾假后端。无需启动服务即可预览待复习列表、AI 出题、判题与完成流程。
// 将 MOCK_REVIEW_ENABLED 改为 false 即恢复真实接口。

import type { ReviewItem, ReviewListData, ReviewQuestion } from '@/types'

export const MOCK_REVIEW_ENABLED = false

const HOUR = 3600 * 1000
const DAY = 24 * HOUR
const now = Date.now()

const seedItems: ReviewItem[] = [
  {
    review_id: 'review-1',
    note_id: 'note-rag',
    title: 'RAG 检索增强生成学习笔记',
    content_preview:
      'RAG 把信息检索与大模型生成结合起来，先检索相关资料，再让模型基于资料作答，从而减少幻觉。',
    tags: ['RAG', '大模型'],
    category: 'AI 技术',
    review_count: 0,
    last_review_at: new Date(now - 2 * DAY).toISOString(),
    interval_days: 2,
  },
  {
    review_id: 'review-2',
    note_id: 'note-transformer',
    title: 'Transformer 架构要点',
    content_preview:
      'Transformer 完全基于注意力机制建模序列，自注意力通过 Query、Key、Value 计算加权表示。',
    tags: ['Transformer', '深度学习'],
    category: 'AI 技术',
    review_count: 1,
    last_review_at: new Date(now - 4 * DAY).toISOString(),
    interval_days: 4,
  },
  {
    review_id: 'review-3',
    note_id: 'note-overfit',
    title: '过拟合与正则化',
    content_preview:
      '模型在训练集表现好、测试集差即为过拟合，可用 L1/L2 正则、Dropout、早停缓解。',
    tags: ['机器学习', '模型评估'],
    category: '机器学习',
    review_count: 2,
    last_review_at: new Date(now - 7 * DAY).toISOString(),
    interval_days: 7,
  },
  {
    review_id: 'review-4',
    note_id: 'note-vector',
    title: '向量检索与重排序',
    content_preview:
      '向量检索根据问题在向量库中召回 Top-K 片段，再用重排模型精排，保留最相关的结果。',
    tags: ['向量检索', 'RAG'],
    category: 'AI 技术',
    review_count: 0,
    last_review_at: null,
    interval_days: 1,
  },
]

/** 已完成的笔记，调用 markDone 后不再出现在今日列表中 */
const doneNoteIds = new Set<string>()

const QUESTION_BANK: Record<string, ReviewQuestion[]> = {
  'note-rag': [
    {
      question: 'RAG 的主要作用是什么？',
      choices: [
        '通过检索外部资料增强生成，减少模型幻觉',
        '把知识写入模型权重，替代微调',
        '压缩模型参数，降低推理成本',
        '对模型输出做语法纠错',
      ],
      answer: '通过检索外部资料增强生成，减少模型幻觉',
    },
    {
      question: 'RAG 流程中，重排序（Rerank）发生在哪个阶段？',
      choices: [
        '文档上传之前',
        '召回候选片段之后、生成回答之前',
        '生成回答之后',
        '模型训练阶段',
      ],
      answer: '召回候选片段之后、生成回答之前',
    },
  ],
  'note-transformer': [
    {
      question: 'Transformer 中 Q、K、V 分别代表什么？',
      choices: ['Query、Key、Value', 'Quality、Knowledge、Vector', 'Query、Kernel、Voice', 'Quantize、Keep、Verify'],
      answer: 'Query、Key、Value',
    },
    {
      question: '为什么 Transformer 需要位置编码？',
      choices: [
        '因为自注意力本身不包含序列顺序信息',
        '为了减少模型参数量',
        '为了加速矩阵乘法',
        '为了防止过拟合',
      ],
      answer: '因为自注意力本身不包含序列顺序信息',
    },
  ],
  'note-overfit': [
    {
      question: '以下哪种现象说明模型可能过拟合？',
      choices: [
        '训练集表现很好但测试集效果明显变差',
        '训练集和测试集效果都很差',
        '训练损失持续下降且测试效果同步提升',
        '模型参数数量很少',
      ],
      answer: '训练集表现很好但测试集效果明显变差',
    },
    {
      question: '下列哪项不能用于缓解过拟合？',
      choices: ['L2 正则化', 'Dropout', '早停', '增大学习率并训练更多轮次'],
      answer: '增大学习率并训练更多轮次',
    },
  ],
  'note-vector': [
    {
      question: '向量检索通常返回什么？',
      choices: [
        '与问题语义最相似的 Top-K 片段',
        '完整的原始文档',
        '模型的全部参数',
        '数据库的所有表结构',
      ],
      answer: '与问题语义最相似的 Top-K 片段',
    },
    {
      question: '召回之后使用 Rerank 的目的是什么？',
      choices: [
        '对候选片段精排，保留最相关的片段',
        '把文本转换成向量',
        '切分原始文档',
        '删除向量数据库中的旧数据',
      ],
      answer: '对候选片段精排，保留最相关的片段',
    },
  ],
}

const FALLBACK_QUESTION: ReviewQuestion = {
  question: '关于「{title}」的内容，下列说法正确的是？',
  choices: [
    '参考答案见原文，建议结合笔记再复习一遍',
    '该笔记与当前复习内容无关',
    '该笔记没有任何标签',
    '该笔记无法被回顾',
  ],
  answer: '参考答案见原文，建议结合笔记再复习一遍',
}

/** 每篇笔记的出题游标，支持「重新出题」时切换到下一道 */
const questionCursor = new Map<string, number>()

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

export async function mockReviewToday(): Promise<ReviewListData> {
  await sleep(350)
  const reviews = seedItems.filter((item) => !doneNoteIds.has(item.note_id))
  return { reviews: reviews.map((item) => ({ ...item })), total_count: reviews.length }
}

export async function mockReviewDone(noteId: string): Promise<null> {
  await sleep(200)
  doneNoteIds.add(noteId)
  return null
}

export async function mockReviewQuestion(noteId: string): Promise<ReviewQuestion> {
  await sleep(500)
  const item = seedItems.find((entry) => entry.note_id === noteId)
  const bank = QUESTION_BANK[noteId] ?? [FALLBACK_QUESTION]
  const cursor = questionCursor.get(noteId) ?? 0
  questionCursor.set(noteId, cursor + 1)
  const question = bank[cursor % bank.length] ?? FALLBACK_QUESTION
  return {
    ...question,
    question: question.question.replace('{title}', item?.title ?? '这篇笔记'),
    choices: [...question.choices],
  }
}
