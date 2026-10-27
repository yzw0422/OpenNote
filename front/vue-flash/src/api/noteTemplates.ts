import request from '@/utils/request'
import { endpoints } from './endpoints'
import {
  MOCK_NOTE_TEMPLATES_ENABLED,
  mockTemplateCreate,
  mockTemplateDelete,
  mockTemplateList,
  mockTemplateReorder,
  mockTemplateUpdate,
} from '@/mocks/notes'
import type { NoteTemplate, NoteTemplatePayload } from '@/types'

export const noteTemplatesApi = {
  list: (): Promise<NoteTemplate[]> => {
    if (MOCK_NOTE_TEMPLATES_ENABLED) return mockTemplateList()
    return request.get<NoteTemplate[]>(endpoints.noteTemplateList)
  },

  create: (payload: NoteTemplatePayload): Promise<NoteTemplate> => {
    if (MOCK_NOTE_TEMPLATES_ENABLED) return mockTemplateCreate(payload)
    return request.post<NoteTemplate>(endpoints.noteTemplateCreate, payload)
  },

  update: (id: string, payload: NoteTemplatePayload): Promise<NoteTemplate | null> => {
    if (MOCK_NOTE_TEMPLATES_ENABLED) return mockTemplateUpdate(id, payload)
    return request.put<NoteTemplate | null>(endpoints.noteTemplateUpdate(id), payload)
  },

  remove: (id: string): Promise<null> => {
    if (MOCK_NOTE_TEMPLATES_ENABLED) return mockTemplateDelete(id)
    return request.delete<null>(endpoints.noteTemplateDelete(id))
  },

  reorder: (ids: string[]): Promise<null> => {
    if (MOCK_NOTE_TEMPLATES_ENABLED) return mockTemplateReorder(ids)
    return request.put<null>(endpoints.noteTemplateReorder, { ids })
  },
}
