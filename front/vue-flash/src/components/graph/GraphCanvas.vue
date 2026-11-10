<!-- 知识图谱画布：把后端 GraphView 映射为 G6 节点和边 -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Graph } from '@antv/g6'
import type { GraphView } from '@/types/graph'

const props = defineProps<{
  view: GraphView
  typeColors: Record<string, string>
  fitSignal?: number
}>()

const emit = defineEmits<{
  (e: 'select', id: string): void
}>()

const container = ref<HTMLElement | null>(null)
let graph: Graph | null = null
let resizeObserver: ResizeObserver | null = null
let hasFitted = false
let currentNodeIds = new Set<string>()
let currentEdgeIds = new Set<string>()

function palette() {
  const style = getComputedStyle(document.documentElement)
  return {
    label: style.getPropertyValue('--text-secondary').trim() || '#64748b',
    nodeStroke: style.getPropertyValue('--bg-card').trim() || '#ffffff',
    edge: style.getPropertyValue('--text-muted').trim() || '#94a3b8',
  }
}

function buildData() {
  const colors = palette()
  const nodeIds = new Set(props.view.nodes.map((node) => node.id))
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
      return {
        id: node.id,
        type: node.node_type === 'note' ? 'rect' : node.node_type === 'doc' ? 'diamond' : 'circle',
        data: {
          label: node.label,
          node_type: node.node_type,
          entity_type_id: node.entity_type_id,
        },
        style: {
          size: node.node_type === 'note' ? 18 : node.node_type === 'doc' ? 24 : 30,
          fill:
            node.node_type === 'note'
              ? '#409eff'
              : node.node_type === 'doc'
                ? '#9254de'
                : (node.entity_type_id && props.typeColors[node.entity_type_id]) || '#64748b',
          stroke: colors.nodeStroke,
          lineWidth: 1.5,
          labelText: node.label.length > 18 ? `${node.label.slice(0, 18)}…` : node.label,
          labelPlacement: 'bottom' as const,
          labelFill: colors.label,
          labelFontSize: 11,
          x: position?.[0],
          y: position?.[1],
        },
      }
    }),
    edges: props.view.edges
      .filter((edge) => nodeIds.has(edge.source) && nodeIds.has(edge.target))
      .map((edge) => ({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        style: {
          stroke: colors.edge,
          lineWidth: 1.3,
          opacity: 0.72,
          endArrow: true,
          labelText: edge.relation_type || undefined,
          labelFontSize: 10,
          labelFill: colors.label,
        },
      })),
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
  if (!graph) return
  const data = buildData()
  const nextNodeIds = new Set(props.view.nodes.map((node) => node.id))
  const nextEdgeIds = new Set(props.view.edges.map((edge) => edge.id))
  const sameStructure =
    graph.rendered &&
    sameSet(currentNodeIds, nextNodeIds) &&
    sameSet(currentEdgeIds, nextEdgeIds)

  if (sameStructure) {
    graph.updateNodeData(data.nodes.map((node) => ({ id: node.id, style: node.style })))
    graph.updateEdgeData(data.edges.map((edge) => ({ id: edge.id, style: edge.style })))
    await graph.draw()
  } else {
    graph.setData(data)
    await graph.render()
    if ((fit || !hasFitted) && props.view.nodes.length) {
      await graph.fitView({ when: 'overflow' }, { duration: 300 })
      hasFitted = true
    }
  }
  currentNodeIds = nextNodeIds
  currentEdgeIds = nextEdgeIds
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
    },
    edge: {
      style: {
        endArrow: true,
      },
    },
    layout: {
      type: 'd3-force',
      linkDistance: 130,
      nodeStrength: -280,
      preventOverlap: true,
      collideIterations: 2,
      iterations: 300,
    },
    behaviors: ['drag-canvas', 'zoom-canvas', 'drag-element-force', 'click-select', 'auto-adapt-label'],
  })

  graph.on('node:click', (event: unknown) => {
    const id = (event as { target?: { id?: string } }).target?.id
    if (id) emit('select', String(id))
  })

  void drawGraph(true)

  resizeObserver = new ResizeObserver(() => {
    if (!graph || !el.clientWidth || !el.clientHeight) return
    graph.resize(el.clientWidth, el.clientHeight)
  })
  resizeObserver.observe(el)
})

watch(
  () => props.view,
  () => {
    void drawGraph(false)
  },
  { deep: true },
)

watch(
  () => props.fitSignal,
  () => {
    void graph?.fitView({ when: 'overflow' }, { duration: 300 })
  },
)

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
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
  background-color: var(--bg-page);
}
</style>
