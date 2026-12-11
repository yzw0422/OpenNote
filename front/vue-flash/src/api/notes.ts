import request from '@/utils/request'
import { endpoints } from './endpoints'
import {
  MOCK_NOTE_AUTOCOMPLETE_ENABLED,
  MOCK_NOTES_ENABLED,
  mockNoteAutocomplete,
  mockNoteBatchCategory,
  mockNoteBatchDelete,
  mockNoteBatchDownload,
  mockNoteBatchPin,
  mockNoteCreate,
  mockNoteDelete,
  mockNoteDeleteCategory,
  mockNoteDownload,
  mockNoteGet,
  mockNoteList,
  mockNoteRelated,
  mockNoteSearch,
  mockNoteStats,
  mockNoteTogglePin,
  mockNoteUpdate,
} from '@/mocks/notes'
import type {
  Note,
  NoteAutocompleteData,
  NoteCreatePayload,
  NoteListData,
  NoteSearchData,
  NoteStatsData,
  NoteUpdatePayload,
  RelatedNote,
} from '@/types'

export interface NoteListParams {
  page?: number
  page_size?: number
  category?: string
  tags?: string
  sort_by?: 'updated_at' | 'created_at' | 'title'
}

export const notesApi = {
  list: (params: NoteListParams = {}): Promise<NoteListData> => {
    if (MOCK_NOTES_ENABLED) return mockNoteList(params)
    return request.get<NoteListData>(endpoints.noteList, { params })
  },

  search: async (q: string): Promise<Note[]> => {
    if (MOCK_NOTES_ENABLED) return mockNoteSearch(q)
    const data = await request.get<NoteSearchData>(endpoints.noteSearch, { params: { q } })
    return data?.notes ?? []
  },

  stats: (): Promise<NoteStatsData> => {
    if (MOCK_NOTES_ENABLED) return mockNoteStats()
    return request.get<NoteStatsData>(endpoints.noteStats)
  },

  create: (payload: NoteCreatePayload): Promise<Note> => {
    if (MOCK_NOTES_ENABLED) return mockNoteCreate(payload)
    return request.post<Note>(endpoints.noteCreate, payload)
  },

  get: (id: string): Promise<Note | null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteGet(id)
    return request.get<Note | null>(endpoints.noteDetail(id))
  },

  update: (id: string, payload: NoteUpdatePayload): Promise<Note | null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteUpdate(id, payload)
    return request.put<Note | null>(endpoints.noteDetail(id), payload)
  },

  remove: (id: string): Promise<null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteDelete(id)
    return request.delete<null>(endpoints.noteDetail(id))
  },

  togglePin: (id: string): Promise<Note | null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteTogglePin(id)
    return request.put<Note | null>(endpoints.notePin(id))
  },

  batchDelete: (ids: string[]): Promise<null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteBatchDelete(ids)
    return request.post<null>(endpoints.noteBatchDelete, { ids })
  },

  batchCategory: (ids: string[], category: string): Promise<null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteBatchCategory(ids, category)
    return request.put<null>(endpoints.noteBatchCategory, { ids, category })
  },

  batchPin: (ids: string[], isPinned: boolean): Promise<null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteBatchPin(ids, isPinned)
    return request.put<null>(endpoints.noteBatchPin, { ids, is_pinned: isPinned })
  },

  batchDownload: (ids: string[]): Promise<Blob> => {
    if (MOCK_NOTES_ENABLED) return mockNoteBatchDownload(ids)
    return request.post<Blob>(endpoints.noteBatchDownload, { ids }, { responseType: 'blob' })
  },

  deleteCategory: (category: string): Promise<{ deleted_count: number } | null> => {
    if (MOCK_NOTES_ENABLED) return mockNoteDeleteCategory(category)
    return request.delete<{ deleted_count: number } | null>(endpoints.noteDeleteCategory(category))
  },

  download: (id: string): Promise<Blob> => {
    if (MOCK_NOTES_ENABLED) return mockNoteDownload(id)
    return request.post<Blob>(endpoints.noteDownload(id), null, { responseType: 'blob' })
  },

  related: (id: string): Promise<RelatedNote[]> => {
    if (MOCK_NOTES_ENABLED) return mockNoteRelated(id)
    return request.get<RelatedNote[]>(endpoints.noteRelated(id))
  },

  autocomplete: (context: string): Promise<NoteAutocompleteData> => {
    if (MOCK_NOTE_AUTOCOMPLETE_ENABLED) return mockNoteAutocomplete(context)
    return request.post<NoteAutocompleteData>(endpoints.noteAutocomplete, { context })
  },
}
