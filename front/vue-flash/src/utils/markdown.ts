import { marked } from 'marked'
import TurndownService from 'turndown'
import DOMPurify from 'dompurify'

marked.setOptions({
  gfm: true,
  breaks: true,
})

const turndown = new TurndownService({
  headingStyle: 'atx',
  codeBlockStyle: 'fenced',
  bulletListMarker: '-',
  emDelimiter: '*',
  strongDelimiter: '**',
})

/** Tiptap 任务列表 → GFM checklist */
turndown.addRule('taskListItem', {
  filter: (node) =>
    node.nodeName === 'LI' && (node as HTMLElement).getAttribute('data-type') === 'taskItem',
  replacement: (content, node) => {
    const checked = (node as HTMLElement).getAttribute('data-checked') === 'true'
    const text = content.replace(/<[^>]*>/g, '').trim()
    return `- [${checked ? 'x' : ' '}] ${text}\n`
  },
})

/** Markdown → 安全的 HTML，交给 Tiptap 渲染 */
export function markdownToHtml(markdown: string): string {
  const html = marked.parse(markdown || '') as string
  return DOMPurify.sanitize(html)
}

/** Tiptap HTML → Markdown，保持后端 content 字段仍是 Markdown */
export function htmlToMarkdown(html: string): string {
  return turndown.turndown(html || '')
}
