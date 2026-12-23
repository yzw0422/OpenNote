<!-- 知识图谱画布：按节点类型聚类，并在悬浮/选中时突出一跳关系 -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Graph } from '@antv/g6'
import type { GraphData, IElementEvent } from '@antv/g6'
import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY } from 'd3-force'
import type { SimulationLinkDatum, SimulationNodeDatum } from 'd3-force'
import type { GraphEdge, GraphNode, GraphView } from '@/types/graph'

const props = defineProps<{
  view: GraphView
  fitSignal?: number
  selectedId?: string | null
}>()

const emit = defineEmits<{
  (e: 'select', id: string): void
  (e: 'clear'): void
}>()

const container = ref<HTMLElement | null>(null)
let graph: Graph | null = null
let resizeObserver: ResizeObserver | null = null
let themeObserver: MutationObserver | null = null
let hasFitted = false
let disposed = false
let drawSeq = 0
let currentNodeIds = new Set<string>()
let currentEdgeIds = new Set<string>()
let renderedSelectedId: string | null = null
let layoutCacheKey = ''
let layoutCache = new Map<string, [number, number]>()

function palette() {
  const style = getComputedStyle(document.documentElement)
  return {
    label: style.getPropertyValue('--text-secondary').trim() || '#64748b',
    labelStrong: style.getPropertyValue('--text-primary').trim() || '#111827',
    nodeStroke: style.getPropertyValue('--bg-card').trim() || '#ffffff',
    edge: style.getPropertyValue('--text-secondary').trim() || '#94a3b8',
    accent: style.getPropertyValue('--accent-bright').trim() || '#409eff',
    card: style.getPropertyValue('--bg-card').trim() || '#ffffff',
    mention: '#4f9cf9',
    wiki: '#a78bfa',
  }
}

type EdgeKind = 'relation' | 'mention' | 'wiki'

function edgeKind(edge: GraphEdge): EdgeKind {
  if (edge.kind === 'wiki') return 'wiki'
  if (edge.kind === 'mention' || edge.relation_type === '提及') return 'mention'
  return 'relation'
}

function compactLabel(label: string, maxLength: number) {
  const characters = Array.from(label)
  return characters.length > maxLength ? `${characters.slice(0, maxLength).join('')}…` : label
}

function graphIndex() {
  const validIds = new Set(props.view.nodes.map((node) => node.id))
  const degrees = new Map<string, number>()
  const neighbors = new Map<string, Set<string>>()

  for (const node of props.view.nodes) {
    degrees.set(node.id, 0)
    neighbors.set(node.id, new Set())
  }

  for (const edge of props.view.edges) {
    if (!validIds.has(edge.source) || !validIds.has(edge.target)) continue
    degrees.set(edge.source, (degrees.get(edge.source) ?? 0) + 1)
    degrees.set(edge.target, (degrees.get(edge.target) ?? 0) + 1)
    neighbors.get(edge.source)?.add(edge.target)
    neighbors.get(edge.target)?.add(edge.source)
  }

  return { degrees, neighbors, validIds }
}

function nodeShape(node: GraphNode) {
  if (node.node_type === 'note') return 'rect'
  if (node.node_type === 'doc') return 'diamond'
  return 'circle'
}

function nodeSize(node: GraphNode, degree: number): number | [number, number] {
  if (node.node_type === 'note') return [34, 18]
  if (node.node_type === 'doc') return 30
  return Math.min(34, 23 + Math.log2(degree + 1) * 2.2)
}

interface LayoutNode extends SimulationNodeDatum {
  id: string
  node_type: GraphNode['node_type']
  group: string
}

interface LayoutEdge extends SimulationLinkDatum<LayoutNode> {
  kind: EdgeKind
}

function computeClusterLayout() {
  const width = Math.max(container.value?.clientWidth ?? 1100, 900)
  const height = Math.max(container.value?.clientHeight ?? 720, 620)
  const cacheKey = [
    `${width}x${height}`,
    ...props.view.nodes.map((node) => `${node.id}:${node.entity_type_id ?? ''}`),
    ...props.view.edges.map(
      (edge) => `${edge.id}:${edge.source}:${edge.target}:${edge.kind}:${edge.relation_type ?? ''}`,
    ),
  ].join('|')
  if (cacheKey === layoutCacheKey) return layoutCache

  const centerX = width / 2
  const centerY = height / 2
  const groups = new Map<string, LayoutNode[]>()

  const layoutNodes: LayoutNode[] = props.view.nodes.map((node) => {
    const group =
      node.node_type === 'entity' ? `entity:${node.entity_type_id || 'other'}` : node.node_type
    const layoutNode: LayoutNode = { id: node.id, node_type: node.node_type, group }
    const groupNodes = groups.get(group) ?? []
    groupNodes.push(layoutNode)
    groups.set(group, groupNodes)
    return layoutNode
  })

  const entityGroups = [...groups.keys()].filter((group) => group.startsWith('entity:'))
  const centerGroups = ['note', 'doc'].filter((group) => groups.has(group))
  const orderedGroups = [...centerGroups, ...entityGroups]
  const ringGroups = orderedGroups.filter((group) => group !== 'note')

  for (const [groupIndex, group] of orderedGroups.entries()) {
    const groupNodes = groups.get(group) ?? []
    const angleOffset = -Math.PI / 2
    const ringIndex = ringGroups.indexOf(group)
    const angle =
      angleOffset + (Math.PI * 2 * Math.max(ringIndex, 0)) / Math.max(ringGroups.length, 1)
    const ringRadius = Math.min(width, height) * (group === 'doc' ? 0.29 : 0.34)
    const groupCenterX = group === 'note' ? centerX : centerX + Math.cos(angle) * ringRadius
    const groupCenterY = group === 'note' ? centerY : centerY + Math.sin(angle) * ringRadius
    const localRadius = Math.max(24, Math.sqrt(groupNodes.length) * 22)

    for (const [nodeIndex, node] of groupNodes.entries()) {
      const localAngle =
        (Math.PI * 2 * nodeIndex) / Math.max(groupNodes.length, 1) + groupIndex * 0.37
      const distance = groupNodes.length === 1 ? 0 : localRadius * (0.55 + (nodeIndex % 3) * 0.2)
      node.x = groupCenterX + Math.cos(localAngle) * distance
      node.y = groupCenterY + Math.sin(localAngle) * distance
      node.vx = 0
      node.vy = 0
    }
  }

  const groupCenters = new Map<string, { x: number; y: number }>()
  for (const [group, groupNodes] of groups) {
    const average = groupNodes.reduce(
      (result, node) => ({
        x: result.x + (node.x ?? 0) / groupNodes.length,
        y: result.y + (node.y ?? 0) / groupNodes.length,
      }),
      { x: 0, y: 0 },
    )
    groupCenters.set(group, average)
  }

  const nodeIds = new Set(layoutNodes.map((node) => node.id))
  const layoutEdges: LayoutEdge[] = props.view.edges
    .filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target))
    .map((edge) => ({
      source: edge.source,
      target: edge.target,
      kind: edgeKind(edge),
    }))

  const simulation = forceSimulation<LayoutNode, LayoutEdge>(layoutNodes)
    .force(
      'link',
      forceLink<LayoutNode, LayoutEdge>(layoutEdges)
        .id((node) => node.id)
        .distance((edge) => (edge.kind === 'wiki' ? 175 : edge.kind === 'mention' ? 105 : 130))
        .strength((edge) => (edge.kind === 'relation' ? 0.08 : 0.035)),
    )
    .force('charge', forceManyBody<LayoutNode>().strength(-125).distanceMax(280))
    .force(
      'collide',
      forceCollide<LayoutNode>()
        .radius((node) => (node.node_type === 'entity' ? 44 : 54))
        .strength(0.95)
        .iterations(3),
    )
    .force(
      'x',
      forceX<LayoutNode>((node) => groupCenters.get(node.group)?.x ?? centerX).strength(0.22),
    )
    .force(
      'y',
      forceY<LayoutNode>((node) => groupCenters.get(node.group)?.y ?? centerY).strength(0.22),
    )
    .alphaDecay(0.035)
    .velocityDecay(0.45)
    .stop()

  for (let index = 0; index < 320; index += 1) simulation.tick()

  layoutCache = new Map(
    layoutNodes.map((node) => [
      node.id,
      [node.x ?? centerX, node.y ?? centerY] as [number, number],
    ]),
  )
  layoutCacheKey = cacheKey
  return layoutCache
}

function buildData(): GraphData {
  const colors = palette()
  const { degrees, neighbors, validIds } = graphIndex()
  const selectedId = props.selectedId ?? null
  const focusedIds = selectedId ? new Set([selectedId, ...(neighbors.get(selectedId) ?? [])]) : null
  const layoutPositions = computeClusterLayout()
  // 未选中时展示少量关系名称；选中实体后优先展示它的所有一跳关系。
  let relationLabelBudget = selectedId ? 20 : 10

  return {
    nodes: props.view.nodes.map((node) => {
      let position: [number, number] | null = null
      if (graph && currentNodeIds.has(node.id)) {
        try {
          const current = graph.getElementPosition(node.id)
          position = [current[0], current[1]]
        } catch {
          position = null
        }
      }
      position ??= layoutPositions.get(node.id) ?? null
      const isSelected = selectedId === node.id
      const isConnected = Boolean(selectedId && neighbors.get(selectedId)?.has(node.id))
      const isDimmed = Boolean(focusedIds && !focusedIds.has(node.id))
      const degree = degrees.get(node.id) ?? 0
      return {
        id: node.id,
        type: nodeShape(node),
        data: {
          label: node.label,
          node_type: node.node_type,
          entity_type_id: node.entity_type_id,
          degree,
        },
        style: {
          size: nodeSize(node, degree),
          fill:
            node.node_type === 'note'
              ? '#3b82f6'
              : node.node_type === 'doc'
                ? '#8b5cf6'
                : colors.accent,
          // 聚焦时只弱化标签和关系，实体颜色始终保持可见。
          opacity: 1,
          stroke: isSelected ? colors.accent : colors.nodeStroke,
          lineWidth: isSelected ? 3 : isConnected ? 2 : 1.5,
          shadowColor: isSelected ? colors.accent : undefined,
          shadowBlur: isSelected ? 12 : 0,
          labelText: compactLabel(node.label, node.node_type === 'entity' ? 14 : 20),
          labelPlacement: 'bottom' as const,
          labelFill: isDimmed
            ? colors.label
            : isSelected || isConnected
              ? colors.labelStrong
              : colors.label,
          labelFontSize: isSelected ? 12 : 11,
          labelFontWeight: isSelected || isConnected ? 600 : 500,
          labelBackground: true,
          labelBackgroundFill: colors.card,
          labelBackgroundOpacity: 0.82,
          labelPadding: [2, 5],
          labelRadius: 4,
          labelOffsetY: 5,
          cursor: 'pointer' as const,
          x: position?.[0],
          y: position?.[1],
        },
      }
    }),
    edges: props.view.edges
      .filter((edge) => validIds.has(edge.source) && validIds.has(edge.target))
      .map((edge) => {
        const kind = edgeKind(edge)
        const isAdjacent = Boolean(
          selectedId && (edge.source === selectedId || edge.target === selectedId),
        )
        const isDimmed = Boolean(focusedIds && !isAdjacent)
        const showRelationLabel =
          kind === 'relation' &&
          Boolean(edge.relation_type) &&
          (selectedId ? isAdjacent : true) &&
          relationLabelBudget > 0

        if (showRelationLabel) relationLabelBudget -= 1

        return {
          id: edge.id,
          source: edge.source,
          target: edge.target,
          data: {
            kind,
            relation_type: edge.relation_type,
          },
          style: {
            stroke:
              kind === 'mention' ? colors.mention : kind === 'wiki' ? colors.wiki : colors.edge,
            lineWidth: isAdjacent ? 2.6 : kind === 'mention' ? 1.1 : 1.7,
            opacity: isDimmed
              ? 0.035
              : isAdjacent
                ? 0.95
                : kind === 'mention'
                  ? 0.2
                  : kind === 'wiki'
                    ? 0.4
                    : 0.46,
            lineDash: kind === 'mention' ? [4, 5] : kind === 'wiki' ? [2, 4] : undefined,
            // 实体关系表达方向，始终显示箭头；提及和双链边保持无箭头。
            endArrow: kind === 'relation',
            // G6 默认 vee 在深色背景和细线上很难辨认，改用实心三角并远离节点边缘。
            endArrowType: 'triangle',
            endArrowSize: isAdjacent ? [12, 12] : [10, 10],
            endArrowOffset: isAdjacent ? 10 : 8,
            endArrowLineWidth: 1.5,
            endArrowFill: colors.edge,
            endArrowStroke: colors.edge,
            labelText: showRelationLabel
              ? `${compactLabel(edge.relation_type ?? '', 16)} →`
              : undefined,
            labelFill: colors.labelStrong,
            labelFontSize: 10,
            labelFontWeight: 500,
            labelPlacement: 'center',
            labelAutoRotate: false,
            labelOffsetY: -7,
            labelBackground: true,
            labelBackgroundFill: colors.card,
            labelBackgroundOpacity: 0.9,
            labelPadding: [2, 4],
            labelRadius: 3,
            cursor: 'pointer' as const,
          },
        }
      }),
  }
}

function sameSet(a: Set<string>, b: Set<string>) {
  if (a.size !== b.size) return false
  for (const value of a) {
    if (!b.has(value)) return false
  }
  return true
}

async function drawGraph(fit = false) {
  if (!graph || disposed) return
  const seq = ++drawSeq
  const data = buildData()
  const nextNodeIds = new Set(props.view.nodes.map((node) => node.id))
  const nextEdgeIds = new Set(props.view.edges.map((edge) => edge.id))
  const sameStructure =
    graph.rendered &&
    renderedSelectedId === (props.selectedId ?? null) &&
    sameSet(currentNodeIds, nextNodeIds) &&
    sameSet(currentEdgeIds, nextEdgeIds)

  if (sameStructure) {
    graph.updateNodeData(data.nodes ?? [])
    graph.updateEdgeData(data.edges ?? [])
    await graph.draw()
  } else {
    graph.setData(data)
    await graph.render()
    if (seq === drawSeq && (fit || !hasFitted) && props.view.nodes.length) {
      await graph.fitView({ when: 'overflow' }, { duration: 300 })
      hasFitted = true
    }
  }
  if (seq !== drawSeq) return
  currentNodeIds = nextNodeIds
  currentEdgeIds = nextEdgeIds
  renderedSelectedId = props.selectedId ?? null
}

onMounted(() => {
  const el = container.value
  if (!el) return
  graph = new Graph({
    container: el,
    data: { nodes: [], edges: [] },
    node: {
      style: {
        lineWidth: 1.5,
      },
      state: {
        active: {
          lineWidth: 2.5,
        },
        inactive: {
          opacity: 1,
        },
      },
    },
    edge: {
      style: {
        endArrow: false,
      },
      state: {
        active: {
          opacity: 1,
          lineWidth: 2.4,
        },
        inactive: {
          opacity: 0.035,
        },
      },
    },
    behaviors: [
      'drag-canvas',
      'zoom-canvas',
      'drag-element',
      {
        type: 'hover-activate',
        degree: 1,
        state: 'active',
        inactiveState: 'inactive',
      },
      'auto-adapt-label',
    ],
  })

  graph.on('node:click', (event: IElementEvent) => {
    const id = event.target?.id
    if (id) emit('select', String(id))
  })

  graph.on('canvas:click', () => emit('clear'))

  void drawGraph(true)

  resizeObserver = new ResizeObserver(() => {
    if (!graph || !el.clientWidth || !el.clientHeight) return
    graph.resize(el.clientWidth, el.clientHeight)
  })
  resizeObserver.observe(el)

  themeObserver = new MutationObserver(() => {
    void drawGraph(false)
  })
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['class'],
  })
})

watch(
  () => props.view,
  () => {
    void drawGraph(false)
  },
  { deep: true },
)

watch(
  () => props.selectedId,
  async (id) => {
    await drawGraph(false)
    if (id) await graph?.focusElement(id, { duration: 300 })
  },
)

watch(
  () => props.fitSignal,
  () => {
    void graph?.fitView({ when: 'overflow' }, { duration: 300 })
  },
)

onBeforeUnmount(() => {
  disposed = true
  drawSeq += 1
  resizeObserver?.disconnect()
  resizeObserver = null
  themeObserver?.disconnect()
  themeObserver = null
  graph?.destroy()
  graph = null
})
</script>

<template>
  <div ref="container" class="graph-canvas"></div>
</template>

<style scoped>
.graph-canvas {
  position: absolute;
  inset: 0;
  overflow: hidden;
  background-color: var(--bg-page);
  background-image: radial-gradient(circle, var(--border-color) 1px, transparent 1px);
  background-size: 22px 22px;
}
</style>
