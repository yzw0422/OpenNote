/** 笔记分类的公共排序与本地存储逻辑，保证列表、分类管理和编辑器顺序一致 */
export const KNOWN_CATEGORIES = ['work', 'study', 'life', 'project', 'other']
export const CATEGORY_ORDER_KEY = 'note-category-order'
export const EXTRA_CATEGORY_KEY = 'note-extra-categories'

export function loadStringList(key: string): string[] {
  try {
    const raw = localStorage.getItem(key)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? (parsed as string[]) : []
  } catch {
    return []
  }
}

/** 按用户拖拽保存的顺序排序，未记录顺序的保持原有顺序并排在后面 */
export function sortCategoryKeys(keys: string[], order: string[]): string[] {
  const orderMap = new Map(order.map((key, index) => [key, index]))
  return [...keys].sort((a, b) => {
    const ai = orderMap.get(a)
    const bi = orderMap.get(b)
    if (ai !== undefined && bi !== undefined) return ai - bi
    if (ai !== undefined) return -1
    if (bi !== undefined) return 1
    return 0
  })
}

/** 合并预设分类、统计分类和本地新建分类，并按保存的顺序排列 */
export function collectCategoryKeys(
  statKeys: string[],
  extraKeys: string[],
  order: string[],
): string[] {
  const keys = new Set<string>(KNOWN_CATEGORIES)
  statKeys.forEach((key) => {
    if (key) keys.add(key)
  })
  extraKeys.forEach((key) => {
    if (key) keys.add(key)
  })
  return sortCategoryKeys([...keys], order)
}
