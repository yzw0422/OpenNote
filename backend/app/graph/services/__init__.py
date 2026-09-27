"""
笔记保存 / 文档上传（请求线程）
        │  maybe_schedule_*            ← 只写 graph_build_tasks / graph_docs 一行
        ▼
   MySQL 任务表（pending）
        │  graph_worker 轮询 2s + 乐观认领（run_token）
        ▼
   process_task（哈希判重 / 计数 / 重试状态机）
        │  _run_extraction ... claim_check 复检
        ▼
   Neo4j 图数据 + MySQL extract_logs
        │  event_bus.publish
        ▼
   /api/graph/events（SSE） → 前端刷新
"""