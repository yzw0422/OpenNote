<!-- 每日回顾页面：今日待复习笔记、AI 出题、判题与进度 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { reviewApi } from '@/api/review'
import type { ReviewItem, ReviewQuestion } from '@/types'

const { t } = useI18n()

const items = ref<ReviewItem[]>([])
const loading = ref(true)
const currentIndex = ref(0)
const quizNotes = ref<Record<string, ReviewQuestion>>({})
const selectedAnswer = ref<string | null>(null)
const showResult = ref(false)
const doneCount = ref(0)
const completed = ref(false)
const questionLoading = ref(false)

const current = computed(() => items.value[currentIndex.value])
const currentQuestion = computed(() =>
  current.value ? quizNotes.value[current.value.note_id] : undefined,
)
const showQuiz = computed(() => currentQuestion.value != null || questionLoading.value)
const isCorrect = computed(() => selectedAnswer.value === currentQuestion.value?.answer)

/** 拉取今日待复习列表 */
async function loadToday() {
  loading.value = true
  try {
    const data = await reviewApi.today()
    items.value = data.reviews ?? []
  } catch {
    alert(t('review.loadFailed'))
  } finally {
    loading.value = false
  }
}

onMounted(loadToday)

/** 开始答题：已有题目直接展示，否则请求生成 */
async function startQuiz(noteId: string) {
  if (quizNotes.value[noteId]) {
    selectedAnswer.value = null
    showResult.value = false
    return
  }
  questionLoading.value = true
  try {
    const question = await reviewApi.getQuestion(noteId)
    if (question) quizNotes.value = { ...quizNotes.value, [noteId]: question }
  } catch {
    alert(t('review.questionFailed'))
  }
  questionLoading.value = false
}

/** 选择答案并展示判题结果 */
function answer(option: string) {
  if (showResult.value) return
  selectedAnswer.value = option
  showResult.value = true
}

/** 进入下一题；markDone 为 true 时上报已回顾 */
function advance(markDone: boolean) {
  if (markDone && current.value) {
    reviewApi.markDone(current.value.note_id).catch(() => {})
    doneCount.value += 1
  }
  if (currentIndex.value >= items.value.length - 1) {
    completed.value = true
    return
  }
  selectedAnswer.value = null
  showResult.value = false
  currentIndex.value += 1
}

/** 重新生成当前题目 */
async function regenerate() {
  const note = current.value
  if (!note) return
  const noteId = note.note_id
  const next = { ...quizNotes.value }
  delete next[noteId]
  quizNotes.value = next
  selectedAnswer.value = null
  showResult.value = false
  questionLoading.value = true
  try {
    const question = await reviewApi.getQuestion(noteId)
    if (question) quizNotes.value = { ...quizNotes.value, [noteId]: question }
  } catch {
    alert(t('review.regenerateFailed'))
  }
  questionLoading.value = false
}

/** 答对才算完成，进入下一题 */
function confirmNext() {
  advance(isCorrect.value)
}

/** 直接标记完成并进入下一题 */
function doneThenNext() {
  advance(true)
}

/** 选项在不同状态下的样式类 */
function choiceClass(option: string) {
  if (!showResult.value) return ''
  if (option === currentQuestion.value?.answer) return 'correct'
  if (option === selectedAnswer.value) return 'wrong'
  return 'dim'
}
</script>

<template>
  <div class="review">
    <div class="review-head">
      <h1>{{ t('review.title') }}</h1>
      <span v-if="!loading && items.length" class="progress-text">
        {{ t('review.progress') }}: {{ doneCount }}/{{ items.length }}
      </span>
    </div>

    <!-- 加载骨架 -->
    <div v-if="loading" class="skeleton-list">
      <div v-for="i in 3" :key="i" class="skeleton"></div>
    </div>

    <!-- 全部完成 -->
    <div v-else-if="completed" class="card result-card">
      <svg class="result-icon" width="48" height="48" viewBox="0 0 24 24" fill="none">
        <path
          d="M22 10 12 5 2 10l10 5 10-5Z"
          stroke="currentColor"
          stroke-width="1.6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <path
          d="M6 12v5c0 1.66 2.69 3 6 3s6-1.34 6-3v-5"
          stroke="currentColor"
          stroke-width="1.6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <p class="result-title">{{ t('review.allDone') }}</p>
      <p class="result-sub">{{ t('review.progress') }}: {{ doneCount }}/{{ items.length }}</p>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!items.length" class="card empty">
      <svg class="empty-icon" width="48" height="48" viewBox="0 0 24 24" fill="none">
        <path
          d="M22 10 12 5 2 10l10 5 10-5Z"
          stroke="currentColor"
          stroke-width="1.6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
        <path
          d="M6 12v5c0 1.66 2.69 3 6 3s6-1.34 6-3v-5"
          stroke="currentColor"
          stroke-width="1.6"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
      <p>{{ t('review.empty') }}</p>
    </div>

    <!-- 复习卡片 -->
    <div v-else-if="current" class="card quiz-card">
      <!-- 题目入口 -->
      <template v-if="!showQuiz">
        <h3 class="note-title">{{ current.title }}</h3>
        <p class="note-meta">
          {{ t('review.today') }} · {{ t('review.reviewCount', { n: current.review_count }) }}
        </p>
        <button type="button" class="btn primary" @click="startQuiz(current.note_id)">
          {{ t('review.question') }}
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="m9 18 6-6-6-6"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
        </button>
      </template>

      <!-- 题目加载中 -->
      <template v-else-if="questionLoading">
        <div class="q-skeleton">
          <div class="line short"></div>
          <div v-for="i in 4" :key="i" class="line choice-line"></div>
        </div>
      </template>

      <!-- 答题 -->
      <template v-else>
        <h3 class="question">{{ currentQuestion?.question }}</h3>

        <div class="choices">
          <button
            v-for="(option, i) in currentQuestion?.choices ?? []"
            :key="i"
            type="button"
            class="choice"
            :class="choiceClass(option)"
            :disabled="showResult"
            @click="answer(option)"
          >
            <span class="choice-label">{{ String.fromCharCode(65 + i) }}.</span>
            <span class="choice-text">{{ option }}</span>
            <svg
              v-if="showResult && option === currentQuestion?.answer"
              class="choice-mark"
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M20 6 9 17l-5-5"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
            <svg
              v-else-if="showResult && option === selectedAnswer"
              class="choice-mark"
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M18 6 6 18M6 6l12 12"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
        </div>

        <div v-if="showResult" class="feedback" :class="isCorrect ? 'ok' : 'bad'">
          {{ isCorrect ? t('review.correct') : t('review.wrong') }}
        </div>

        <button
          v-if="showResult"
          type="button"
          class="btn ghost"
          :disabled="questionLoading"
          @click="regenerate"
        >
          <svg
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
            :class="{ spin: questionLoading }"
          >
            <path
              d="M21 12a9 9 0 1 1-2.64-6.36M21 3v5h-5"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          {{ t('review.regenerate') }}
        </button>

        <div v-if="showResult && currentIndex < items.length - 1" class="actions">
          <button type="button" class="btn success" @click="doneThenNext">
            {{ t('review.done') }}
          </button>
          <button type="button" class="btn primary" @click="confirmNext">
            {{ t('review.confirm') }}
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="m9 18 6-6-6-6"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </button>
        </div>

        <button
          v-if="showResult && currentIndex >= items.length - 1"
          type="button"
          class="btn primary block"
          @click="doneThenNext"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M22 10 12 5 2 10l10 5 10-5Z"
              stroke="currentColor"
              stroke-width="1.6"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
            <path
              d="M6 12v5c0 1.66 2.69 3 6 3s6-1.34 6-3v-5"
              stroke="currentColor"
              stroke-width="1.6"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
          </svg>
          {{ t('review.done') }}
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped lang="scss">
$success: #4f9f5a;
$success-soft: rgba(79, 159, 90, 0.14);
$danger-soft: rgba(245, 108, 108, 0.12);

.review {
  width: 672px;
  box-sizing: border-box;
  margin-left: 422px;
  margin-top: 32px;

  .review-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 24px;

    h1 {
      font-family: Noto Serif SC;
      font-size: 24px;
      font-weight: 500;
      color: var(--text-primary);
      margin: 0;
    }

    .progress-text {
      flex-shrink: 0;
      font-family: 'Noto Sans SC';
      font-size: 13px;
      color: var(--text-muted);
    }
  }

  /* 通用卡片 */
  .card {
    padding: 24px;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    background-color: var(--bg-card);
  }

  /* 加载骨架 */
  .skeleton-list {
    display: flex;
    flex-direction: column;
    gap: 16px;

    .skeleton {
      height: 128px;
      border-radius: 12px;
      background-color: var(--bg-hover);
      animation: review-pulse 1.4s ease-in-out infinite;
    }
  }

  /* 完成 / 空状态 */
  .result-card,
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 40px 24px;
    text-align: center;
  }

  .result-icon {
    color: $success;
    margin-bottom: 8px;
  }

  .empty-icon {
    color: var(--text-placeholder);
    margin-bottom: 8px;
  }

  .result-title {
    font-family: 'Noto Sans SC';
    font-size: 16px;
    color: var(--text-primary);
    margin: 0;
  }

  .result-sub,
  .empty p {
    font-family: 'Noto Sans SC';
    font-size: 13px;
    color: var(--text-muted);
    margin: 0;
  }

  /* 题目入口 */
  .quiz-card {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }

  .note-title {
    font-family: 'Noto Sans SC';
    font-size: 16px;
    font-weight: 500;
    color: var(--text-primary);
    margin: 0;
  }

  .note-meta {
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-muted);
    margin: -8px 0 0;
  }

  /* 题目加载骨架 */
  .q-skeleton {
    display: flex;
    flex-direction: column;
    gap: 12px;
    width: 100%;

    .line {
      height: 16px;
      border-radius: 6px;
      background-color: var(--bg-hover);
      animation: review-pulse 1.4s ease-in-out infinite;
    }

    .short {
      width: 75%;
    }

    .choice-line {
      height: 40px;
      border-radius: 8px;
    }
  }

  .question {
    font-family: 'Noto Sans SC';
    font-size: 15px;
    font-weight: 500;
    color: var(--text-primary);
    margin: 0;
  }

  /* 选项列表 */
  .choices {
    display: flex;
    flex-direction: column;
    gap: 8px;
    width: 100%;
  }

  .choice {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 12px 16px;
    border: 1px solid var(--border-color);
    border-radius: 8px;
    background-color: transparent;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    color: var(--text-primary);
    text-align: left;
    cursor: pointer;
    transition:
      border-color 0.2s,
      background-color 0.2s,
      color 0.2s,
      opacity 0.2s;

    &:not(:disabled):hover {
      border-color: var(--accent-bright);
    }

    &:disabled {
      cursor: default;
    }

    .choice-label {
      flex-shrink: 0;
      font-size: 12px;
      color: var(--text-muted);
    }

    .choice-text {
      flex: 1;
      min-width: 0;
    }

    .choice-mark {
      flex-shrink: 0;
    }

    &.correct {
      border-color: $success;
      background-color: $success-soft;
      color: $success;
    }

    &.wrong {
      border-color: var(--danger);
      background-color: $danger-soft;
      color: var(--danger);
    }

    &.dim {
      opacity: 0.5;
    }
  }

  /* 判题反馈 */
  .feedback {
    width: 100%;
    padding: 12px 16px;
    border-radius: 8px;
    font-family: 'Noto Sans SC';
    font-size: 14px;

    &.ok {
      background-color: $success-soft;
      color: $success;
    }

    &.bad {
      background-color: $danger-soft;
      color: var(--danger);
    }
  }

  /* 按钮 */
  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    border: none;
    border-radius: 8px;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    line-height: 20px;
    padding: 9px 18px;
    cursor: pointer;
    transition:
      background-color 0.2s,
      color 0.2s,
      border-color 0.2s,
      opacity 0.2s;

    &:disabled {
      opacity: 0.5;
      cursor: default;
    }

    &.primary {
      background-color: var(--accent);
      color: var(--text-on-accent);

      &:not(:disabled):hover {
        background-color: var(--accent-strong);
      }
    }

    &.success {
      background-color: $success;
      color: var(--text-on-accent);

      &:hover {
        background-color: #3f8349;
      }
    }

    &.ghost {
      padding: 6px 12px;
      font-size: 12px;
      border: 1px solid var(--border-color);
      background-color: transparent;
      color: var(--text-muted);

      &:not(:disabled):hover {
        color: var(--text-primary);
        background-color: var(--bg-hover);
      }
    }

    &.block {
      width: 100%;
    }
  }

  .actions {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
  }

  .spin {
    animation: review-spin 0.9s linear infinite;
  }
}

@keyframes review-spin {
  to {
    transform: rotate(360deg);
  }
}

@keyframes review-pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.5;
  }
}
</style>
