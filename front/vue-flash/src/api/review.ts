import request from '@/utils/request'
import { endpoints } from './endpoints'
import type { ReviewListData, ReviewQuestion } from '@/types'
import {
  MOCK_REVIEW_ENABLED,
  mockReviewDone,
  mockReviewQuestion,
  mockReviewToday,
} from '@/mocks/review'

/** 每日回顾相关接口 */
export const reviewApi = {
  /** 今日待回顾列表 */
  today: (): Promise<ReviewListData> => {
    if (MOCK_REVIEW_ENABLED) return mockReviewToday()
    return request.get<ReviewListData>(endpoints.reviewToday)
  },

  /** 标记笔记已回顾（幂等） */
  markDone: (noteId: string): Promise<unknown> => {
    if (MOCK_REVIEW_ENABLED) return mockReviewDone(noteId)
    return request.post<unknown>(endpoints.reviewDone(noteId))
  },

  /** 根据笔记生成一道回顾选择题 */
  getQuestion: (noteId: string): Promise<ReviewQuestion> => {
    if (MOCK_REVIEW_ENABLED) return mockReviewQuestion(noteId)
    return request.get<ReviewQuestion>(endpoints.reviewQuestion(noteId))
  },
}
