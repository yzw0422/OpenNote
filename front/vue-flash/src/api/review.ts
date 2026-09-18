import request from '@/utils/request'
import { endpoints } from './endpoints'
import type { ReviewListData, ReviewQuestion } from '@/types'
import {
  MOCK_REVIEW_ENABLED,
  mockReviewDone,
  mockReviewQuestion,
  mockReviewToday,
} from '@/mocks/review'

export const reviewApi = {
  today: (): Promise<ReviewListData> => {
    if (MOCK_REVIEW_ENABLED) return mockReviewToday()
    return request.get<ReviewListData>(endpoints.reviewToday)
  },

  markDone: (noteId: string): Promise<null> => {
    if (MOCK_REVIEW_ENABLED) return mockReviewDone(noteId)
    return request.post<null>(endpoints.reviewDone(noteId))
  },

  getQuestion: (noteId: string): Promise<ReviewQuestion> => {
    if (MOCK_REVIEW_ENABLED) return mockReviewQuestion(noteId)
    return request.get<ReviewQuestion>(endpoints.reviewQuestion(noteId))
  },
}
