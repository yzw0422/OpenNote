import request from '@/utils/request'
import { endpoints } from './endpoints'
import type {
  EntityNoteLink,
  EntityType,
  ExtractLog,
  GraphEntity,
  GraphSearchResult,
  GraphView,
} from '@/types/graph'
import {
  MOCK_GRAPH_ENABLED,
  mockGraphDeleteEntity,
  mockGraphDocRelated,
  mockGraphEntity,
  mockGraphEntitySources,
  mockGraphExtractLogs,
  mockGraphOverview,
  mockGraphReExtract,
  mockGraphSearch,
  mockGraphTypes,
} from '@/mocks/graph'

interface RawSearchResult {
  entities: { id: string; name: string; type?: string | null; type_id?: string | null }[]
  notes: { id: string; title: string }[]
}

function normalizeView(view: Partial<GraphView> | null | undefined): GraphView {
  return {
    nodes: Array.isArray(view?.nodes) ? view.nodes : [],
    edges: Array.isArray(view?.edges) ? view.edges : [],
  }
}

export const graphApi = {
  overview: (params?: { types?: string; limit?: number }): Promise<GraphView> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphOverview(params)
    return request
      .get<Partial<GraphView> | null>(endpoints.graphOverview, { params })
      .then(normalizeView)
  },

  entity: (id: string): Promise<GraphEntity | null> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphEntity(id)
    return request.get<GraphEntity | null>(endpoints.graphEntity(id))
  },

  sources: (id: string): Promise<EntityNoteLink[]> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphEntitySources(id)
    return request
      .post<EntityNoteLink[] | null>(endpoints.graphEntitySources(id))
      .then((links) => (Array.isArray(links) ? links : []))
  },

  docRelated: (id: string): Promise<GraphView> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphDocRelated(id)
    return request
      .post<Partial<GraphView> | null>(endpoints.graphDocRelated(id))
      .then(normalizeView)
  },

  search: async (q: string): Promise<GraphSearchResult> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphSearch(q)
    const data = await request.get<RawSearchResult>(endpoints.graphSearch, { params: { q } })
    return {
      entities: (data?.entities ?? []).map((item) => ({
        id: item.id,
        name: item.name,
        type_id: item.type_id ?? item.type ?? null,
      })),
      notes: data?.notes ?? [],
    }
  },

  types: (): Promise<EntityType[]> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphTypes()
    return request
      .get<EntityType[] | null>(endpoints.graphTypes)
      .then((items) => (Array.isArray(items) ? items : []))
  },

  extractLogs: (noteId?: string): Promise<ExtractLog[]> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphExtractLogs(noteId)
    return request
      .get<ExtractLog[] | null>(endpoints.graphExtractLogs, {
        params: noteId ? { note_id: noteId } : undefined,
      })
      .then((logs) => (Array.isArray(logs) ? logs : []))
  },

  deleteEntity: (id: string): Promise<null> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphDeleteEntity(id)
    return request.delete<null>(endpoints.graphEntityUpdate(id))
  },

  reExtract: (noteId: string): Promise<{ triggered: boolean }> => {
    if (MOCK_GRAPH_ENABLED) return mockGraphReExtract(noteId)
    return request.post<{ triggered: boolean }>(endpoints.graphReExtract(noteId))
  },
}
