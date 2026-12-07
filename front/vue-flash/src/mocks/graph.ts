import type {
  EntityNoteLink,
  EntityType,
  ExtractLog,
  GraphEntity,
  GraphSearchResult,
  GraphView,
} from '@/types/graph'

// 图谱页面联调真实 Neo4j 接口；需要离线演示时再切回 true。
export const MOCK_GRAPH_ENABLED = false

const DELAY = 220

const TYPES: EntityType[] = [
  { id: 'type-person', name: 'person', display_name: '人物', color: '#409eff', is_system: true },
  { id: 'type-tech', name: 'technology', display_name: '技术', color: '#9254de', is_system: true },
  { id: 'type-concept', name: 'concept', display_name: '概念', color: '#e6a23c', is_system: true },
  { id: 'type-org', name: 'organization', display_name: '组织', color: '#9254de', is_system: true },
]

const ENTITIES: GraphEntity[] = [
  {
    id: 'entity-rag',
    name: 'rag',
    display_name: 'RAG',
    type_id: 'type-concept',
    description: '检索增强生成，把信息检索与大模型生成结合起来。',
    aliases: ['检索增强生成', 'Retrieval Augmented Generation'],
    confidence: 0.96,
    source_note_ids: ['note-rag'],
  },
  {
    id: 'entity-vector',
    name: 'vector-search',
    display_name: '向量检索',
    type_id: 'type-tech',
    description: '把文本转成向量后，通过相似度计算找回相关内容。',
    aliases: ['语义检索', 'Vector Search'],
    confidence: 0.91,
    source_note_ids: ['note-rag'],
  },
  {
    id: 'entity-neo4j',
    name: 'neo4j',
    display_name: 'Neo4j',
    type_id: 'type-tech',
    description: '图数据库，用于存储实体、关系和向量索引。',
    aliases: [],
    confidence: 0.88,
    source_note_ids: ['note-rag', 'note-db'],
  },
  {
    id: 'entity-llm',
    name: 'llm',
    display_name: '大语言模型',
    type_id: 'type-concept',
    description: '基于 Transformer 的生成模型，负责最终回答生成。',
    aliases: ['LLM', '大模型'],
    confidence: 0.94,
    source_note_ids: ['note-rag'],
  },
  {
    id: 'entity-graph',
    name: 'knowledge-graph',
    display_name: '知识图谱',
    type_id: 'type-concept',
    description: '用节点和边表示实体及其关系。',
    aliases: ['KG', 'Knowledge Graph'],
    confidence: 0.9,
    source_note_ids: ['note-rag', 'note-db'],
  },
  {
    id: 'entity-index',
    name: 'b-tree-index',
    display_name: 'B+ 树索引',
    type_id: 'type-tech',
    description: '关系型数据库常用索引结构。',
    aliases: ['B+树'],
    confidence: 0.86,
    source_note_ids: ['note-db'],
  },
]

const VIEW: GraphView = {
  nodes: [
    { id: 'entity-rag', label: 'RAG', node_type: 'entity', entity_type_id: 'type-concept' },
    { id: 'entity-vector', label: '向量检索', node_type: 'entity', entity_type_id: 'type-tech' },
    { id: 'entity-neo4j', label: 'Neo4j', node_type: 'entity', entity_type_id: 'type-tech' },
    { id: 'entity-llm', label: '大语言模型', node_type: 'entity', entity_type_id: 'type-concept' },
    { id: 'entity-graph', label: '知识图谱', node_type: 'entity', entity_type_id: 'type-concept' },
    { id: 'entity-index', label: 'B+ 树索引', node_type: 'entity', entity_type_id: 'type-tech' },
    { id: 'note-rag', label: 'RAG 技术要点整理', node_type: 'note' },
    { id: 'note-db', label: '数据库索引与查询优化', node_type: 'note' },
    { id: 'doc-rag', label: 'RAG 论文.pdf', node_type: 'doc' },
  ],
  edges: [
    { id: 'e1', source: 'entity-rag', target: 'note-rag', kind: 'mention' },
    { id: 'e2', source: 'entity-vector', target: 'note-rag', kind: 'mention' },
    { id: 'e3', source: 'entity-llm', target: 'note-rag', kind: 'mention' },
    {
      id: 'e4',
      source: 'entity-rag',
      target: 'entity-vector',
      kind: 'relation',
      relation_type: '依赖',
    },
    {
      id: 'e5',
      source: 'entity-rag',
      target: 'entity-llm',
      kind: 'relation',
      relation_type: '使用',
    },
    {
      id: 'e6',
      source: 'entity-rag',
      target: 'entity-graph',
      kind: 'relation',
      relation_type: '关联',
    },
    {
      id: 'e7',
      source: 'entity-graph',
      target: 'entity-neo4j',
      kind: 'relation',
      relation_type: '存储于',
    },
    { id: 'e8', source: 'entity-neo4j', target: 'note-db', kind: 'mention' },
    { id: 'e9', source: 'entity-index', target: 'note-db', kind: 'mention' },
    { id: 'e10', source: 'entity-rag', target: 'doc-rag', kind: 'mention' },
  ],
}

const SOURCE_LINKS: EntityNoteLink[] = ENTITIES.flatMap((entity) =>
  entity.source_note_ids.map((noteId, index) => ({
    entity_id: entity.id,
    note_id: noteId,
    source_type: 'note' as const,
    source_name: noteId === 'note-rag' ? 'RAG 技术要点整理' : '数据库索引与查询优化',
    mention_count: index + 1,
    context: [{ snippet: `${entity.display_name} 在该笔记中被提及。` }],
  })),
)

function delay() {
  return new Promise((resolve) => setTimeout(resolve, DELAY))
}

export async function mockGraphOverview(params?: {
  types?: string
  limit?: number
}): Promise<GraphView> {
  await delay()
  if (!params?.types) return structuredClone(VIEW)
  const typeIds = new Set(params.types.split(','))
  const entityIds = new Set(
    ENTITIES.filter((entity) => entity.type_id && typeIds.has(entity.type_id)).map(
      (entity) => entity.id,
    ),
  )
  const nodes = VIEW.nodes.filter((node) => node.node_type !== 'entity' || entityIds.has(node.id))
  const nodeIds = new Set(nodes.map((node) => node.id))
  return {
    nodes,
    edges: VIEW.edges.filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target)),
  }
}

export async function mockGraphEntity(id: string): Promise<GraphEntity | null> {
  await delay()
  return ENTITIES.find((entity) => entity.id === id) ?? null
}

export async function mockGraphEntitySources(id: string): Promise<EntityNoteLink[]> {
  await delay()
  return SOURCE_LINKS.filter((link) => link.entity_id === id)
}

export async function mockGraphDocRelated(id: string): Promise<GraphView> {
  await delay()
  if (id !== 'doc-rag') return { nodes: [], edges: [] }
  return {
    nodes: VIEW.nodes.filter(
      (node) =>
        node.id === 'doc-rag' || ['entity-rag', 'entity-vector', 'entity-llm'].includes(node.id),
    ),
    edges: VIEW.edges.filter(
      (edge) =>
        (edge.source === 'doc-rag' || edge.target === 'doc-rag') &&
        (edge.source.startsWith('entity-') || edge.target.startsWith('entity-')),
    ),
  }
}

export async function mockGraphSearch(q: string): Promise<GraphSearchResult> {
  await delay()
  const keyword = q.trim().toLowerCase()
  if (!keyword) return { entities: [], notes: [] }
  return {
    entities: ENTITIES.filter(
      (entity) =>
        entity.name.toLowerCase().includes(keyword) ||
        entity.display_name.toLowerCase().includes(keyword) ||
        entity.aliases.some((alias) => alias.toLowerCase().includes(keyword)),
    )
      .slice(0, 10)
      .map((entity) => ({ id: entity.id, name: entity.display_name, type_id: entity.type_id })),
    notes: VIEW.nodes
      .filter((node) => node.node_type === 'note' && node.label.toLowerCase().includes(keyword))
      .slice(0, 10)
      .map((node) => ({ id: node.id, title: node.label })),
  }
}

export async function mockGraphTypes(): Promise<EntityType[]> {
  await delay()
  return structuredClone(TYPES)
}

export async function mockGraphExtractLogs(noteId?: string): Promise<ExtractLog[]> {
  await delay()
  const logs: ExtractLog[] = [
    {
      note_id: 'note-rag',
      source_type: 'note',
      content_hash: 'mock-rag',
      status: 'success',
      new_count: 4,
      update_count: 1,
    },
    {
      note_id: 'note-db',
      source_type: 'note',
      content_hash: 'mock-db',
      status: 'success',
      new_count: 2,
      update_count: 0,
    },
  ]
  return noteId ? logs.filter((log) => log.note_id === noteId) : logs
}

export async function mockGraphDeleteEntity(id: string): Promise<null> {
  await delay()
  const index = VIEW.nodes.findIndex((node) => node.id === id)
  if (index >= 0) VIEW.nodes.splice(index, 1)
  VIEW.edges = VIEW.edges.filter((edge) => edge.source !== id && edge.target !== id)
  return null
}

export async function mockGraphReExtract(_noteId: string): Promise<{ triggered: boolean }> {
  await delay()
  return { triggered: true }
}
