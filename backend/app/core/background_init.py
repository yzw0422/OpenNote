"""应用后台初始化：AI 模型 → Neo4j Schema/图谱 worker → NoteService → 知识库 → 云端重排序。

初始化顺序即依赖顺序；Neo4j 相关步骤失败仅告警不阻塞启动（图谱功能降级）。
"""

import asyncio
import time

from logger_handler import logger

class _BackgroundInitManager:
    """
    后台初始化管理器
    在 FastAPI 启动后通过 start() 在后台异步初始化所有重型资源，
    避免模块级导入阻塞 uvicorn 启动。
    每个组件初始化完成后设置对应的 Event。
    """
    def __init__(self):
        self._started = False
        self._start_time = 0.0

        #各组件的初始化状态事件
        self.model_ready = asyncio.Event()
        self.note_service_ready = asyncio.Event()
        self.reranker_ready = asyncio.Event()

        #图谱构建 worker
        self.graph_worker_stop = asyncio.Event()
        self.graph_worker_task : asyncio.Task | None = None


        #初始化后的实例
        self.chat_model = None
        self.embed_model = None
        self.vision_model = None
        self.note_service = None
        self.reorder_service = None
init_manager = _BackgroundInitManager()
