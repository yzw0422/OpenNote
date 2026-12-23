// TEMP-MOCK: 知识库假后端。无需启动服务即可预览上传进度、文档详情、删除等交互。
// 将 MOCK_KNOWLEDGE_ENABLED 改为 false 即恢复真实接口。

import type {
  KnowledgeChunk,
  KnowledgeDocument,
  KnowledgeDocumentDetail,
  KnowledgeListData,
  KnowledgeMd5ListData,
  KnowledgeMd5Record,
  KnowledgeSSEMessage,
} from '@/types'

export const MOCK_KNOWLEDGE_ENABLED = false

export interface MockKnowledgeHandlers {
  onProgress?: (data: KnowledgeSSEMessage) => void
  onError?: (error: string) => void
}

const now = Date.now()
const HOUR = 3600 * 1000
const DAY = 24 * HOUR

const SAMPLE_IMAGE =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="220"><rect width="480" height="220" fill="#e1f3fe"/><text x="240" y="105" font-size="20" text-anchor="middle" fill="#1f6c9f">RAG 流程图</text><text x="240" y="140" font-size="13" text-anchor="middle" fill="#409eff">Retriever → Rerank → LLM</text></svg>',
  )

/** 内存文档存储，模拟后端持久化，保证列表 / 详情 / 删除与上传同步 */
const docStore = new Map<string, KnowledgeDocumentDetail>()

let idSeed = 0
function nextId(prefix: string): string {
  idSeed += 1
  return `${prefix}-${Date.now().toString(36)}-${idSeed}`
}

function pseudoMd5(seed: string): string {
  let hash = 0
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) >>> 0
  }
  const hex = hash.toString(16).padStart(8, '0')
  return (hex + hex.split('').reverse().join('')).padEnd(32, '0').slice(0, 32)
}

function buildChunks(content: string, images: string[] = []): KnowledgeChunk[] {
  const paragraphs = content
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean)
  return paragraphs.map((paragraph, index) => ({
    chunk_id: `${index}-${pseudoMd5(paragraph)}`,
    index,
    content: paragraph,
    page: Math.floor(index / 2) + 1,
    images: index === 0 ? images : [],
  }))
}

interface SeedInput {
  filename: string
  fileSize: number
  fileType: string
  ageMs: number
  content: string
  images?: string[]
}

function seedDoc(input: SeedInput): void {
  const md5 = pseudoMd5(input.filename)
  const chunks = buildChunks(input.content, input.images)
  docStore.set(input.filename, {
    id: `doc-${md5.slice(0, 8)}`,
    user_id: 'mock-user',
    md5,
    filename: input.filename,
    chunk_count: chunks.length,
    content: input.content,
    images: input.images ?? [],
    created_at: new Date(now - input.ageMs).toISOString(),
    chunks,
  })
}

const RAG_CONTENT = [
  '## 什么是 RAG',
  'RAG（Retrieval-Augmented Generation，检索增强生成）把信息检索与大模型生成结合起来。系统先根据问题检索相关资料，再让模型基于这些资料作答，从而减少幻觉、提升时效性。',
  '## 核心流程',
  '1. 文档解析与切分：把原始文件切成若干 chunk，并计算向量。\n2. 向量检索：根据问题在向量库中召回 Top-K 相关片段。\n3. 重排序：用重排模型对召回结果精排，保留最相关的片段。\n4. 生成回答：把片段作为上下文交给大模型，流式生成最终答案。',
  '## 与微调的区别',
  '微调把知识写进模型权重，成本高、更新慢；RAG 不改模型参数，更新知识只需替换文档，更适合知识频繁变化的场景。',
  '## 适用场景',
  '企业知识问答、客服助手、文档检索、学习辅助等需要引用私有知识的任务。',
].join('\n\n')

const ML_CONTENT = [
  '# 机器学习基础笔记',
  '机器学习的核心是从数据中学习规律，并用这些规律对新数据做出预测。',
  '## 监督学习',
  '给定带标签的数据，学习从输入到输出的映射，常见任务有分类与回归。',
  '## 无监督学习',
  '数据没有标签，模型自行发现结构，例如聚类、降维与异常检测。',
  '## 模型评估',
  '分类常用准确率、精确率、召回率与 F1；回归常用 MSE、MAE 与 R²。',
  '## 过拟合与正则化',
  '模型在训练集表现好、测试集差即为过拟合，可用 L1/L2 正则、Dropout、早停缓解。',
].join('\n\n')

const TRANSFORMER_CONTENT = [
  '# Transformer 架构详解',
  'Transformer 抛弃了循环结构，完全基于注意力机制建模序列，是现代大模型的基石。',
  '## 自注意力',
  '自注意力让每个位置都能关注序列中的所有位置，通过 Query、Key、Value 计算加权表示。',
  '## 多头注意力',
  '多个注意力头并行计算，从不同子空间捕捉信息，最后拼接并线性变换。',
  '## 位置编码',
  '由于没有循环结构，需要位置编码为模型注入顺序信息，常见有正弦编码与可学习编码。',
  '## 前馈网络',
  '每个位置经过两层全连接与激活函数，提供非线性变换能力。',
  '## 残差与归一化',
  '每个子层都使用残差连接与 LayerNorm，保证深层网络稳定训练。',
  '## 编码器与解码器',
  '编码器堆叠自注意力与前馈层，解码器额外加入交叉注意力以关注编码器输出。',
].join('\n\n')

const PRD_CONTENT = [
  '## 产品需求文档：学习助手',
  '### 背景',
  '用户需要一个能管理个人知识、结合 AI 问答的学习工具。',
  '### 目标',
  '支持文档上传与解析、知识库检索问答、笔记与复习计划。',
  '### 功能范围',
  '本期优先实现知识库上传、AI 对话与笔记管理三个模块。',
  '### 验收标准',
  '文档上传后可检索，问答结果需给出引用来源，笔记支持标签与分类。',
].join('\n\n')

seedDoc({
  filename: 'RAG技术综述.pdf',
  fileSize: 2_430_000,
  fileType: 'pdf',
  ageMs: 2 * HOUR,
  content: RAG_CONTENT,
  images: [SAMPLE_IMAGE],
})
seedDoc({
  filename: '机器学习基础笔记.md',
  fileSize: 18_400,
  fileType: 'md',
  ageMs: 26 * HOUR,
  content: ML_CONTENT,
})
seedDoc({
  filename: 'Transformer架构详解.pdf',
  fileSize: 5_120_000,
  fileType: 'pdf',
  ageMs: 3 * DAY,
  content: TRANSFORMER_CONTENT,
})
seedDoc({
  filename: '产品需求文档.docx',
  fileSize: 96_500,
  fileType: 'docx',
  ageMs: 5 * DAY,
  content: PRD_CONTENT,
})

function toDocument(detail: KnowledgeDocumentDetail): KnowledgeDocument {
  return {
    id: detail.id,
    user_id: detail.user_id,
    md5: detail.md5,
    filename: detail.filename,
    file_size: 0,
    file_type: detail.filename.split('.').pop() ?? 'txt',
    status: detail.chunk_count > 0 ? 'completed' : 'pending',
    chunk_count: detail.chunk_count,
    created_at: detail.created_at ?? new Date().toISOString(),
  }
}

export function mockKnowledgeList(): KnowledgeListData {
  const documents = [...docStore.values()]
    .sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''))
    .map(toDocument)
  return { documents, total_count: documents.length }
}

export function mockKnowledgeDetail(filename: string): KnowledgeDocumentDetail | null {
  return docStore.get(filename) ?? null
}

export function mockKnowledgeDelete(filename: string): null {
  docStore.delete(filename)
  return null
}

export function mockKnowledgeCleanAll(): null {
  docStore.clear()
  return null
}

/** Mock 图片：允许直接使用 data URL 或本地 URL，返回 Blob 供页面生成 blob URL */
export async function mockKnowledgeImage(url: string): Promise<Blob> {
  const response = await fetch(url)
  if (!response.ok) throw new Error(`Image load failed: ${response.status}`)
  return response.blob()
}

function toMd5Record(detail: KnowledgeDocumentDetail): KnowledgeMd5Record {
  return {
    filename: detail.filename,
    md5: detail.md5,
    original_filename: detail.filename,
    upload_time: detail.created_at ?? null,
  }
}

export function mockKnowledgeMd5List(): KnowledgeMd5ListData {
  const records = [...docStore.values()]
    .sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''))
    .map(toMd5Record)
  return { records, total_count: records.length }
}

export function mockKnowledgeMd5Detail(md5: string): KnowledgeMd5Record | null {
  const detail = [...docStore.values()].find((doc) => doc.md5 === md5)
  return detail ? toMd5Record(detail) : null
}

export function mockKnowledgeDeleteMd5(md5: string, deleteDocuments: boolean): null {
  if (deleteDocuments) {
    for (const [filename, doc] of docStore.entries()) {
      if (doc.md5 === md5) docStore.delete(filename)
    }
  }
  return null
}

export function mockKnowledgeClearMd5(deleteDocuments: boolean): null {
  if (deleteDocuments) docStore.clear()
  return null
}

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('Aborted', 'AbortError'))
      return
    }
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', onAbort)
      resolve()
    }, ms)
    function onAbort() {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    }
    signal.addEventListener('abort', onAbort)
  })
}

function mockContentFor(filename: string): string {
  return [
    `## ${filename} 解析结果`,
    `这是通过前端 Mock 模拟生成的文档内容，用于预览「${filename}」的解析与切分效果。`,
    '## 第一节',
    '真实后端会调用文档解析服务，把 PDF / Word / Markdown 等文件转换成结构化文本，并按语义切分成多个 chunk。',
    '## 第二节',
    '每个 chunk 都会计算向量并写入向量数据库，供后续的检索与问答使用。',
    '## 第三节',
    '在知识库详情中，你可以查看整篇文档的正文，也可以切换到分块视图查看每个 chunk 的内容与页码。',
  ].join('\n\n')
}

function registerUploadedDoc(filename: string, md5: string): void {
  const content = mockContentFor(filename)
  const chunks = buildChunks(content)
  docStore.set(filename, {
    id: nextId('doc'),
    user_id: 'mock-user',
    md5,
    filename,
    chunk_count: chunks.length,
    content,
    images: [],
    created_at: new Date().toISOString(),
    chunks,
  })
}

export async function mockKnowledgeUploadStream(
  body: FormData,
  handlers: MockKnowledgeHandlers,
  signal: AbortSignal,
): Promise<void> {
  const files = body.getAll('files').filter((f): f is File => f instanceof File)
  try {
    for (const file of files) {
      for (let progress = 10; progress <= 90; progress += 20) {
        handlers.onProgress?.({ event_type: 'processing', filename: file.name, progress })
        await sleep(220, signal)
      }

      // 文件名包含 fail / error / 失败 时模拟解析失败，方便预览错误态
      if (/fail|error|失败/i.test(file.name)) {
        handlers.onProgress?.({
          event_type: 'error',
          filename: file.name,
          error_message: '解析失败：文件格式不受支持',
        })
        continue
      }

      const md5 = pseudoMd5(`${file.name}-${file.size}`)
      registerUploadedDoc(file.name, md5)
      handlers.onProgress?.({
        event_type: 'completed',
        filename: file.name,
        progress: 100,
        md5,
        knowledge_id: `doc-${md5.slice(0, 8)}`,
        status: 'completed',
      })
      await sleep(150, signal)
    }

    await sleep(300, signal)
    handlers.onProgress?.({ event_type: 'finish' })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') return
    handlers.onError?.(err instanceof Error ? err.message : 'Mock upload failed')
  }
}
