<!-- 笔记列表页面：标题、新建笔记、搜索、分类筛选与笔记列表（静态数据） -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import CategoryManageDialog from '@/components/notes/CategoryManageDialog.vue'
import iconAdd from '../assets/sessionicon/ic_public_add_filled.svg'
import iconSearch from '../assets/layoutasideicon/ic_public_input_search.svg'
import iconFolder from '../assets/layoutasideicon/ic_public_folder.svg'

const { t } = useI18n()

/** 单条笔记（静态示例数据） */
interface NoteItem {
  id: number
  title: string
  excerpt: string
  tags: string[]
  category: string
  date: string
}

/** 分类筛选项的 key，'' 代表「全部」 */
const CATEGORY_KEYS = ['work', 'study', 'life', 'project', 'other'] as const

const activeCategory = ref('')
const keyword = ref('')
/** 分类管理弹窗是否显示 */
const showCategoryManager = ref(false)

/** 分类选项：全部 + 预置分类 */
const categories = computed(() => [
  { value: '', label: t('note.all') },
  ...CATEGORY_KEYS.map((key) => ({ value: key, label: t(`note.categories.${key}`) })),
])

/** 静态笔记数据 */
const notes: NoteItem[] = [
  {
    id: 1,
    title: 'React Hooks 核心原理',
    excerpt:
      'useState 和 useEffect 是 React 最常用的两个 Hook。useState 用于在函数组件中管理状态，useEffect 用于处理副作用……',
    tags: ['React', '前端', 'Hooks'],
    category: 'study',
    date: '9月21日',
  },
  {
    id: 2,
    title: '数据库索引与查询优化',
    excerpt:
      'B+ 树索引是关系型数据库中最常用的索引结构。合理使用索引可以大幅提升查询性能，但过多的索引会拖慢写入速度……',
    tags: ['数据库', 'MySQL', '性能'],
    category: 'study',
    date: '9月20日',
  },
  {
    id: 3,
    title: 'TCP 三次握手与四次挥手',
    excerpt:
      'TCP 建立连接需要三次握手，确保双方都具备收发能力。断开连接则需要四次挥手，因为 TCP 连接是全双工的……',
    tags: ['网络', 'TCP/IP', '面试'],
    category: 'study',
    date: '9月19日',
  },
  {
    id: 4,
    title: 'RAG 技术要点整理',
    excerpt:
      'RAG（检索增强生成）把信息检索与大模型生成结合，先根据问题检索相关资料，再让模型基于这些资料作答……',
    tags: ['RAG', '大模型', '检索'],
    category: 'project',
    date: '9月18日',
  },
  {
    id: 5,
    title: 'Transformer 架构笔记',
    excerpt:
      'Transformer 抛弃了循环结构，完全基于注意力机制建模序列，是现代大模型的基石……',
    tags: ['Transformer', '注意力机制'],
    category: 'project',
    date: '9月18日',
  },
  {
    id: 6,
    title: '产品需求评审记录',
    excerpt:
      '本期优先实现知识库上传、AI 对话与笔记管理三个模块，问答结果需给出引用来源……',
    tags: ['产品', '评审', '会议'],
    category: 'work',
    date: '9月17日',
  },
  {
    id: 7,
    title: '本周工作计划',
    excerpt: '完成笔记模块联调、编写知识图谱接口文档、修复检索排序 bug、周会同步进度……',
    tags: ['计划', '待办'],
    category: 'work',
    date: '9月16日',
  },
  {
    id: 8,
    title: '季度复盘会议纪要',
    excerpt: '知识库检索准确率提升明显，前后端协作流程顺畅；需求变更频繁，需加强评审……',
    tags: ['复盘', '会议纪要'],
    category: 'work',
    date: '9月15日',
  },
  {
    id: 9,
    title: '读书笔记：《深度工作》',
    excerpt:
      '深度工作是指在无干扰状态下专注进行职业活动，使认知能力达到极限，能创造新价值且难以复制……',
    tags: ['读书', '效率'],
    category: 'other',
    date: '9月14日',
  }
]

/** 按分类与关键词过滤后的笔记 */
const filteredNotes = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return notes.filter((note) => {
    if (activeCategory.value && note.category !== activeCategory.value) return false
    if (!kw) return true
    return (
      note.title.toLowerCase().includes(kw) ||
      note.excerpt.toLowerCase().includes(kw) ||
      note.tags.some((tag) => tag.toLowerCase().includes(kw))
    )
  })
})
</script>

<template>
  <div class="notes">
    <!-- 顶部：标题 + 新建笔记按钮 -->
    <div class="notes-head">
      <h1>{{ t('note.title') }}</h1>
      <button type="button" class="new-note">
        <img :src="iconAdd" alt="" />
        {{ t('note.newNote') }}
      </button>
    </div>

    <!-- 搜索框 + 管理分类按钮 -->
    <div class="toolbar">
      <div class="search">
        <img class="search-icon" :src="iconSearch" alt="" />
        <input v-model="keyword" type="text" :placeholder="t('note.searchPlaceholder')" />
      </div>
      <button type="button" class="manage-btn" @click="showCategoryManager = true">
        <img :src="iconFolder" alt="" />
        {{ t('note.manageCategory') }}
      </button>
    </div>

    <!-- 分类选项 -->
    <div class="cats">
      <button
        v-for="cat in categories"
        :key="cat.value"
        type="button"
        class="cat"
        :class="{ active: activeCategory === cat.value }"
        @click="activeCategory = cat.value"
      >
        {{ cat.label }}
      </button>
    </div>

    <!-- 笔记列表 -->
    <div v-if="filteredNotes.length" class="note-list">
      <div v-for="note in filteredNotes" :key="note.id" class="note-item">
        <div class="note-top">
          <h3 class="note-title">{{ note.title }}</h3>
          <span class="note-date">{{ note.date }}</span>
        </div>
        <p class="note-excerpt">{{ note.excerpt }}</p>
        <div class="note-meta">
          <span v-for="tag in note.tags" :key="tag" class="tag">{{ tag }}</span>
          <span class="note-cat">
            <img :src="iconFolder" alt="" />
            {{ t(`note.categories.${note.category}`) }}
          </span>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else class="empty">{{ t('note.empty') }}</div>
  </div>

  <!-- 分类管理弹窗 -->
  <CategoryManageDialog v-model:open="showCategoryManager" />
</template>

<style scoped lang="scss">
.notes {
  width: 890px;
  box-sizing: border-box;
  margin-left: 280px;
  margin-top: 32px;

  /* 顶部标题栏 */
  .notes-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;

    h1 {
      font-family: Noto Serif SC;
      font-size: 24px;
      font-weight: 500;
      color: var(--text-primary);
      margin: 0;
    }

    .new-note {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
      border: none;
      border-radius: 8px;
      background-color: var(--accent);
      color: var(--text-on-accent);
      font-family: Noto Sans SC;
      font-size: 14px;
      line-height: 20px;
      padding: 8px 16px;
      cursor: pointer;
      transition: background-color 0.2s;

      img {
        width: 14px;
        height: 14px;
        filter: var(--icon-inverse);
      }

      &:hover {
        background-color: var(--accent-strong);
      }
    }
  }

  /* 搜索 + 管理分类 */
  .toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-top: 20px;

    .search {
      position: relative;
      flex: 1;
      min-width: 0;

      .search-icon {
        position: absolute;
        top: 50%;
        left: 12px;
        width: 16px;
        height: 16px;
        transform: translateY(-50%);
        filter: var(--icon-secondary);
        pointer-events: none;
      }

      input {
        width: 100%;
        box-sizing: border-box;
        padding: 9px 12px 9px 36px;
        border: 1px solid var(--border-color);
        border-radius: 8px;
        background-color: var(--bg-card);
        color: var(--text-primary);
        font-family: Noto Sans SC;
        font-size: 14px;
        line-height: 20px;
        outline: none;
        transition: border-color 0.2s;

        &::placeholder {
          color: var(--text-placeholder);
        }

        &:focus {
          border-color: var(--accent-bright);
        }
      }
    }

    .manage-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      flex-shrink: 0;
      border: 1px solid var(--border-color);
      border-radius: 8px;
      background-color: transparent;
      color: var(--text-secondary);
      font-family: Noto Sans SC;
      font-size: 14px;
      line-height: 20px;
      padding: 8px 14px;
      cursor: pointer;
      transition:
        background-color 0.2s,
        border-color 0.2s,
        color 0.2s;

      img {
        width: 15px;
        height: 15px;
        filter: var(--icon-secondary);
      }

      &:hover {
        color: var(--text-primary);
        background-color: var(--bg-hover);
      }
    }
  }

  /* 分类选项 */
  .cats {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;

    .cat {
      border: none;
      border-radius: 8px;
      background-color: var(--bg-soft);
      color: var(--text-secondary);
      font-family: Noto Sans SC;
      font-size: 13px;
      line-height: 18px;
      padding: 6px 12px;
      cursor: pointer;
      transition:
        background-color 0.2s,
        color 0.2s;

      &:hover {
        background-color: var(--bg-hover);
      }

      &.active {
        background-color: var(--accent-soft);
        color: var(--accent);
      }
    }
  }

  /* 笔记列表 */
  .note-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-top: 20px;
  }

  .note-item {
    padding: 16px 20px;
    border: 1px solid var(--border-color);
    border-radius: 12px;
    background-color: var(--bg-card);
    cursor: pointer;
    transition:
      border-color 0.2s,
      box-shadow 0.2s;

    &:hover {
      border-color: var(--accent-bright);
      box-shadow: 0 2px 8px rgb(0 0 0 / 4%);
    }

    .note-top {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
    }

    .note-title {
      min-width: 0;
      font-family: Noto Sans SC;
      font-size: 15px;
      font-weight: 500;
      line-height: 22px;
      color: var(--text-primary);
      margin: 0;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .note-date {
      flex-shrink: 0;
      font-family: Noto Sans SC;
      font-size: 12px;
      line-height: 22px;
      color: var(--text-muted);
    }

    .note-excerpt {
      margin: 6px 0 10px;
      font-family: Noto Sans SC;
      font-size: 13px;
      line-height: 20px;
      color: var(--text-secondary);
      display: -webkit-box;
      -webkit-line-clamp: 2;
      line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }

    .note-meta {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;

      .tag {
        border-radius: 6px;
        background-color: var(--bg-soft);
        color: var(--text-secondary);
        font-family: Noto Sans SC;
        font-size: 12px;
        line-height: 16px;
        padding: 3px 8px;
      }

      .note-cat {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-family: Noto Sans SC;
        font-size: 12px;
        line-height: 16px;
        color: var(--text-muted);

        img {
          width: 12px;
          height: 12px;
          filter: var(--icon-secondary);
        }
      }
    }
  }

  /* 空状态 */
  .empty {
    margin-top: 20px;
    padding: 48px 20px;
    text-align: center;
    font-family: Noto Sans SC;
    font-size: 14px;
    color: var(--text-muted);
  }
}
</style>
