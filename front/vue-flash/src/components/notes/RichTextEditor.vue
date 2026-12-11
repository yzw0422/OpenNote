<!-- 正文富文本编辑器：Tiptap 编辑，底层仍以 Markdown 保存 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import StarterKit from '@tiptap/starter-kit'
import Placeholder from '@tiptap/extension-placeholder'
import Link from '@tiptap/extension-link'
import Image from '@tiptap/extension-image'
import TaskList from '@tiptap/extension-task-list'
import TaskItem from '@tiptap/extension-task-item'
import CodeBlockLowlight from '@tiptap/extension-code-block-lowlight'
import { common, createLowlight } from 'lowlight'
import { htmlToMarkdown, markdownToHtml } from '@/utils/markdown'

const props = defineProps<{
  modelValue: string
  placeholder?: string
  /** 返回 AI 补全文本；为空或报错则不显示幽灵文本 */
  autocomplete?: (context: string) => Promise<string | null>
  /** 正文右下角的字数提示 */
  counter?: string
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
}>()

const lowlight = createLowlight(common)
const sourceMode = ref(false)
const sourceText = ref(props.modelValue)
const currentMarkdown = ref(props.modelValue)
const sourceTextarea = ref<HTMLTextAreaElement | null>(null)
const wrapperRef = ref<HTMLElement | null>(null)
const ghost = ref<{ text: string; left: number; top: number } | null>(null)
let ghostText = ''
let ghostFrom = 0
let autoTimer: ReturnType<typeof setTimeout> | undefined

function clearGhost() {
  ghostText = ''
  ghost.value = null
}

async function updateGhostPosition() {
  if (!ghostText || !editor.value) {
    ghost.value = null
    return
  }
  await nextTick()
  const host = wrapperRef.value
  if (!host) return
  try {
    const coords = editor.value.view.coordsAtPos(ghostFrom)
    const rect = host.getBoundingClientRect()
    ghost.value = {
      text: ghostText,
      left: coords.left - rect.left,
      top: coords.top - rect.top,
    }
  } catch {
    ghost.value = null
  }
}

function scheduleAutocomplete() {
  clearTimeout(autoTimer)
  clearGhost()
  if (!props.autocomplete || sourceMode.value) return
  autoTimer = setTimeout(async () => {
    if (sourceMode.value) return
    const instance = editor.value
    if (!instance) return
    const { from, empty } = instance.state.selection
    if (!from || !empty) return
    const start = Math.max(0, from - 200)
    const context = instance.state.doc.textBetween(start, from, '\n')
    if (!context.trim()) return
    const posAtRequest = from
    try {
      const result = await props.autocomplete?.(context)
      if (!props.autocomplete || !result?.trim()) return
      if (!editor.value || editor.value.state.selection.from !== posAtRequest) return
      ghostText = result.trim()
      ghostFrom = posAtRequest
      await updateGhostPosition()
    } catch {
      clearGhost()
    }
  }, 3000)
}

function acceptGhost() {
  if (!ghostText || !editor.value) return
  const { from } = editor.value.state.selection
  editor.value.view.dispatch(editor.value.state.tr.insertText(ghostText, from))
  clearGhost()
}

function onEditorKeydown(event: KeyboardEvent) {
  if (event.altKey && event.key.toLowerCase() === 'p' && ghostText) {
    event.preventDefault()
    acceptGhost()
    return
  }
  if (event.key === 'Escape' && ghostText) {
    event.preventDefault()
    clearGhost()
  }
}

const editor = useEditor({
  content: markdownToHtml(props.modelValue),
  extensions: [
    StarterKit.configure({
      codeBlock: false,
    }),
    Placeholder.configure({
      placeholder: props.placeholder || '',
    }),
    Link.configure({
      openOnClick: true,
      autolink: true,
      HTMLAttributes: {
        target: '_blank',
        rel: 'noopener noreferrer',
      },
    }),
    Image,
    TaskList,
    TaskItem.configure({
      nested: true,
    }),
    CodeBlockLowlight.configure({
      lowlight,
    }),
  ],
  editorProps: {
    attributes: {
      class: 'rich-prose',
    },
  },
  onUpdate: ({ editor: current }) => {
    const markdown = htmlToMarkdown(current.getHTML())
    currentMarkdown.value = markdown
    if (!sourceMode.value) emit('update:modelValue', markdown)
    scheduleAutocomplete()
  },
  onSelectionUpdate: () => {
    if (ghostText && editor.value?.state.selection.from !== ghostFrom) clearGhost()
  },
})

watch(editor, (instance, old) => {
  old?.view.dom.removeEventListener('keydown', onEditorKeydown)
  instance?.view.dom.addEventListener('keydown', onEditorKeydown)
})

watch(
  () => props.autocomplete,
  () => {
    clearTimeout(autoTimer)
    clearGhost()
    scheduleAutocomplete()
  },
)

onBeforeUnmount(() => {
  clearTimeout(autoTimer)
  editor.value?.view.dom.removeEventListener('keydown', onEditorKeydown)
})

watch(
  () => props.modelValue,
  (value) => {
    if (sourceMode.value) {
      sourceText.value = value
      return
    }
    if (!editor.value || value === currentMarkdown.value) return
    currentMarkdown.value = value
    editor.value.commands.setContent(markdownToHtml(value), false)
  },
)

function toggleSource() {
  clearTimeout(autoTimer)
  clearGhost()
  if (!sourceMode.value) {
    sourceText.value = props.modelValue
    sourceMode.value = true
    return
  }
  sourceMode.value = false
  currentMarkdown.value = sourceText.value
  editor.value?.commands.setContent(markdownToHtml(sourceText.value), false)
  scheduleAutocomplete()
}

function onSourceInput() {
  currentMarkdown.value = sourceText.value
  emit('update:modelValue', sourceText.value)
}

/** 工具栏按下时不要抢走编辑器焦点，否则选区会丢失，加粗等命令无效 */
function onToolbarMouseDown(event: MouseEvent) {
  const target = event.target as HTMLElement
  if (target.closest('select')) return
  event.preventDefault()
}

function setHeading(value: string) {
  const chain = editor.value?.chain().focus()
  if (!chain) return
  if (value === 'paragraph') chain.setParagraph().run()
  else chain.toggleHeading({ level: Number(value) as 1 | 2 | 3 }).run()
}

function onHeadingChange(event: Event) {
  setHeading((event.target as HTMLSelectElement).value)
}

function setLink() {
  const url = window.prompt('输入链接地址')
  if (url === null) return
  const chain = editor.value?.chain().focus()
  if (!chain) return
  if (!url.trim()) {
    chain.extendMarkRange('link').unsetLink().run()
    return
  }
  chain.extendMarkRange('link').setLink({ href: url.trim() }).run()
}

function unsetLink() {
  editor.value?.chain().focus().extendMarkRange('link').unsetLink().run()
}

/** 点击大纲时定位到第 index 个标题 */
function scrollToHeadingIndex(index: number) {
  if (sourceMode.value) {
    const textarea = sourceTextarea.value
    if (!textarea) return
    const matches = [...sourceText.value.matchAll(/^(#{1,6})\s+(.+)$/gm)]
    const match = matches[index]
    if (!match || match.index === undefined) return
    textarea.focus()
    textarea.setSelectionRange(match.index, match.index + match[0].length)
    const line = sourceText.value.slice(0, match.index).split('\n').length
    textarea.scrollTop = Math.max(0, (line - 3) * 22)
    return
  }
  if (!editor.value) return
  let count = -1
  let target: number | null = null
  editor.value.state.doc.descendants((node, pos) => {
    if (node.type.name !== 'heading') return true
    count += 1
    if (count === index) {
      target = pos
      return false
    }
    return true
  })
  if (target !== null) {
    editor.value
      .chain()
      .focus()
      .setTextSelection(target + 1)
      .scrollIntoView()
      .run()
  }
}

defineExpose({
  scrollToHeadingIndex,
  focus: () => editor.value?.commands.focus(),
})
</script>

<template>
  <div ref="wrapperRef" class="rich-editor">
    <div class="rich-toolbar" @mousedown="onToolbarMouseDown">
      <button type="button" title="撤销" @click="editor?.chain().focus().undo().run()">↶</button>
      <button type="button" title="重做" @click="editor?.chain().focus().redo().run()">↷</button>
      <span class="divider"></span>
      <button
        type="button"
        title="加粗"
        class="strong"
        @click="editor?.chain().focus().toggleBold().run()"
      >
        B
      </button>
      <button
        type="button"
        title="斜体"
        class="italic"
        @click="editor?.chain().focus().toggleItalic().run()"
      >
        I
      </button>
      <button
        type="button"
        title="删除线"
        class="strike"
        @click="editor?.chain().focus().toggleStrike().run()"
      >
        S
      </button>
      <button type="button" title="行内代码" @click="editor?.chain().focus().toggleCode().run()">
        &lt;/&gt;
      </button>
      <span class="divider"></span>
      <select class="heading-select" title="标题级别" @change="onHeadingChange">
        <option value="paragraph">正文</option>
        <option value="1">H1</option>
        <option value="2">H2</option>
        <option value="3">H3</option>
      </select>
      <button
        type="button"
        title="无序列表"
        @click="editor?.chain().focus().toggleBulletList().run()"
      >
        • 列表
      </button>
      <button
        type="button"
        title="有序列表"
        @click="editor?.chain().focus().toggleOrderedList().run()"
      >
        1. 列表
      </button>
      <button
        type="button"
        title="任务列表"
        @click="editor?.chain().focus().toggleTaskList().run()"
      >
        ☑ 任务
      </button>
      <span class="divider"></span>
      <button type="button" title="引用" @click="editor?.chain().focus().toggleBlockquote().run()">
        引用
      </button>
      <button type="button" title="代码块" @click="editor?.chain().focus().toggleCodeBlock().run()">
        代码块
      </button>
      <button type="button" title="链接" @click="setLink">链接</button>
      <button type="button" title="取消链接" @click="unsetLink">取消链接</button>
      <span class="divider"></span>
      <button
        type="button"
        class="source-btn"
        :class="{ active: sourceMode }"
        @click="toggleSource"
      >
        {{ sourceMode ? '富文本' : 'Markdown' }}
      </button>
    </div>

    <EditorContent v-show="!sourceMode" :editor="editor" class="rich-content" />
    <div
      v-if="ghost && !sourceMode"
      class="ghost-completion"
      :style="{ left: `${ghost.left}px`, top: `${ghost.top}px` }"
    >
      <span class="ghost-text">{{ ghost.text }}</span>
      <span class="ghost-hint">Alt+P 采纳</span>
    </div>
    <textarea
      v-show="sourceMode"
      ref="sourceTextarea"
      v-model="sourceText"
      class="source-textarea"
      :placeholder="placeholder"
      @input="onSourceInput"
    ></textarea>
    <span v-if="counter" class="editor-counter">{{ counter }}</span>
  </div>
</template>

<style scoped lang="scss">
.rich-editor {
  position: relative;
  margin-top: 16px;
  border: 1px solid var(--border-color);
  border-radius: 12px;
  background-color: var(--bg-card);
  overflow: hidden;
}

.rich-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border-color);
  background-color: var(--bg-soft);

  button,
  select {
    padding: 5px 9px;
    border: 1px solid transparent;
    border-radius: 6px;
    background: transparent;
    font-family: 'Noto Sans SC';
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;

    &:hover {
      color: var(--text-primary);
      background-color: var(--bg-hover);
    }
  }

  select {
    border-color: var(--border-color);
    background-color: var(--bg-card);
  }

  button.strong {
    font-weight: 700;
  }

  button.italic {
    font-style: italic;
  }

  button.strike {
    text-decoration: line-through;
  }

  .divider {
    width: 1px;
    height: 16px;
    margin: 0 4px;
    background-color: var(--border-color);
  }

  .source-btn.active {
    border-color: var(--accent);
    color: var(--accent);
    background-color: var(--accent-soft);
  }
}

.rich-content {
  :deep(.rich-prose) {
    min-height: 420px;
    box-sizing: border-box;
    padding: 20px 20px 40px;
    font-family: 'Noto Sans SC';
    font-size: 14px;
    line-height: 1.8;
    color: var(--text-primary);
    outline: none;

    > :first-child {
      margin-top: 0;
    }

    h1,
    h2,
    h3 {
      font-family: 'Noto Serif SC';
      font-weight: 500;
      color: var(--text-primary);
    }

    h1 {
      font-size: 26px;
    }

    h2 {
      font-size: 21px;
    }

    h3 {
      font-size: 17px;
    }

    p {
      margin: 0.6em 0;
    }

    strong,
    b {
      font-weight: 700;
    }

    ul,
    ol {
      padding-left: 1.4em;
    }

    ul[data-type='taskList'] {
      list-style: none;
      padding-left: 0;

      li {
        display: flex;
        gap: 8px;

        > label {
          flex-shrink: 0;
        }
      }
    }

    blockquote {
      margin: 0.8em 0;
      padding-left: 12px;
      border-left: 3px solid var(--border-color);
      color: var(--text-secondary);
    }

    pre {
      padding: 14px 16px;
      border-radius: 8px;
      background-color: var(--bg-soft);
      overflow-x: auto;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 13px;
    }

    code {
      padding: 1px 4px;
      border-radius: 4px;
      background-color: var(--bg-hover);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 13px;
    }

    pre code {
      padding: 0;
      background: transparent;
    }

    a {
      color: var(--accent);
      text-decoration: underline;
      cursor: pointer;
    }

    img {
      max-width: 100%;
      border-radius: 8px;
    }

    hr {
      border: none;
      border-top: 1px solid var(--border-color);
      margin: 1.2em 0;
    }

    p.is-editor-empty:first-child::before {
      content: attr(data-placeholder);
      float: left;
      height: 0;
      color: var(--text-muted);
      pointer-events: none;
    }
  }
}

.ghost-completion {
  position: absolute;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 70%;
  pointer-events: none;
  white-space: pre-wrap;

  .ghost-text {
    font-family: 'Noto Sans SC';
    font-size: 14px;
    line-height: 1.8;
    color: var(--text-muted);
    opacity: 0.55;
  }

  .ghost-hint {
    flex-shrink: 0;
    padding: 1px 6px;
    border-radius: 4px;
    background-color: var(--accent-soft);
    font-family: 'Noto Sans SC';
    font-size: 11px;
    color: var(--accent);
  }
}

.editor-counter {
  position: absolute;
  right: 12px;
  bottom: 8px;
  pointer-events: none;
  font-family: 'Noto Sans SC';
  font-size: 11px;
  color: var(--text-muted);
}

.source-textarea {
  display: block;
  width: 100%;
  min-height: 420px;
  box-sizing: border-box;
  padding: 20px 20px 40px;
  border: none;
  background: transparent;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-primary);
  resize: vertical;
  outline: none;

  &::placeholder {
    color: var(--text-muted);
  }
}
</style>
