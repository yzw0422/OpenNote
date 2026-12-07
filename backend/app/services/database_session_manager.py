"""基于数据库的会话管理器。

并发约定（配合 app.services.session_lock）：
- 「读-改-写」方法（get_session / add_message / clear_session / set_pending_run_id）
  在会话锁内执行：同进程内同一 session_id 串行，杜绝 check-then-insert 撞主键、
  会话被删后又被写回等竞态。
- 纯读方法（get_all_session_ids / get_user_sessions / get_pending_run_id）不加锁：
  单条语句、无写竞争，读路径不被长任务阻塞。
- 会话锁可重入：agent 编排层为「整次 run」持锁后再调用本类方法不会自死锁。
- 进程内锁只覆盖单进程；多 worker/多实例部署时，最终一致性仍由数据库主键约束兜底。
"""
from datetime import datetime

from app.core.logger_handler import logger
from app.db.db_config import AsyncSessionLocal
from app.models.chat_history import ChatMessage, ChatSession
from app.services.session_lock import get_session_lock


class DatabaseSessionManager:
    """基于数据库的会话管理器"""

    @classmethod
    async def create(cls) -> "DatabaseSessionManager":
        """
        异步创建并初始化 DatabaseSessionManager
        :return: 初始化完成的 DatabaseSessionManager 实例
        """
        instance = cls()
        logger.info("【数据库会话管理】初始化完成")
        return instance

    async def get_session(self, session_id: str, user_id: str) -> dict:
        """获取会话（不存在则创建；会话存在但不属于该用户时 403）。"""
        async with get_session_lock(session_id):
            async with AsyncSessionLocal() as db:
                # 只按 id 查：用于区分「不存在」和「存在但属于别人」
                existing_session = await db.run_sync(
                    lambda session: session.query(ChatSession).filter(
                        ChatSession.id == session_id
                    ).first()
                )

                if existing_session is None:
                    # 会话不存在，创建一个新的
                    new_session = ChatSession(
                        id=session_id,
                        user_id=user_id,
                        title="新的对话"
                    )
                    db.add(new_session)
                    await db.commit()
                    await db.refresh(new_session)
                    logger.info(f"【数据库会话管理】创建新会话: {session_id} 属于用户: {user_id}")
                    return {"history": [], "timelines": [], "metadata": {}}

                if existing_session.user_id != user_id:
                    # 会话存在但不属于当前用户
                    logger.warning(f"【数据库会话管理】会话 {session_id} 不属于用户 {user_id}")
                    from fastapi import HTTPException, status
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="当前会话不属于你"
                    )

                # 获取会话历史（按时间序；配对逻辑依赖稳定顺序，用 id 兜底同秒并列）
                messages = await db.run_sync(
                    lambda session: session.query(ChatMessage).filter(
                        ChatMessage.session_id == session_id
                    ).order_by(ChatMessage.created_at, ChatMessage.id).all()
                )
                # 转换为 (user_message, assistant_message) 格式
                history = []
                timelines = []
                i = 0
                while i < len(messages):
                    if messages[i].role == "user" and i + 1 < len(messages) and messages[i+1].role == "assistant":
                        assistant_message = messages[i+1]
                        history.append((messages[i].content, assistant_message.content))
                        metadata = assistant_message.metadata_ or {}
                        timeline = metadata.get("timeline", [])
                        timelines.append(timeline if isinstance(timeline, list) else [])
                        i += 2
                    else:
                        i += 1
                return {
                    "history": history,
                    "timelines": timelines,
                    "metadata": existing_session.metadata_ or {},
                }

    async def add_message(
        self,
        session_id: str,
        user_id: str,
        user_message: str,
        assistant_message: str,
        timeline: list[dict] | None = None,
    ):
        """添加消息并保存到数据库（会话不存在时创建，标题取首个问题摘要）。"""
        async with get_session_lock(session_id):
            async with AsyncSessionLocal() as db:
                # 只按 id 查：用于区分「不存在」和「存在但属于别人」
                existing_session = await db.run_sync(
                    lambda session: session.query(ChatSession).filter(
                        ChatSession.id == session_id
                    ).first()
                )

                if existing_session is not None:
                    # 检查会话是否属于当前用户
                    if existing_session.user_id != user_id:
                        # 会话存在但不属于当前用户，不添加消息
                        logger.warning(f"【数据库会话管理】会话 {session_id} 不属于用户 {user_id}，无法添加消息")
                        from fastapi import HTTPException, status
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="当前会话不属于你，无法添加消息"
                        )
                    session = existing_session
                else:
                    # 会话不存在，创建一个新的
                    session = ChatSession(
                        id=session_id,
                        user_id=user_id,
                        title="新的对话"
                    )
                    db.add(session)
                    await db.commit()
                    await db.refresh(session)

                # 检查是否是新会话且标题为默认值，如果是则更新为用户的第一个问题
                if session.title == "新的对话":
                    # 生成用户问题的摘要作为标题（截取前30个字符）
                    title_summary = user_message[:30].strip()
                    if len(user_message) > 30:
                        title_summary += "..."
                    session.title = title_summary

                # 添加用户消息
                db.add(ChatMessage(
                    session_id=session.id,
                    role="user",
                    content=user_message
                ))

                # 添加助手消息
                db.add(ChatMessage(
                    session_id=session.id,
                    role="assistant",
                    content=assistant_message,
                    metadata_={
                        "timeline_version": 1,
                        "timeline": timeline or [],
                    },
                ))

                # 有新消息时刷新会话更新时间，保证会话列表按最近使用排序
                session.updated_at = datetime.now()

                await db.commit()
                logger.info(f"【数据库会话管理】添加消息到会话: {session_id} 属于用户: {user_id}")

    async def get_history(self, session_id: str, user_id: str) -> list[tuple[str, str]]:
        """获取会话历史（会话锁可重入：agent 整次 run 持锁时调用不会死锁）。"""
        session_data = await self.get_session(session_id, user_id)
        return session_data.get("history", [])

    async def set_pending_timeline(
        self,
        session_id: str,
        user_id: str,
        run_id: str,
        timeline: list[dict],
    ) -> None:
        """保存等待审批 run 的事件时间线，恢复后与新事件合并。"""
        async with get_session_lock(session_id):
            async with AsyncSessionLocal() as db:
                session = await db.run_sync(
                    lambda session: session.query(ChatSession).filter(
                        ChatSession.id == session_id,
                        ChatSession.user_id == user_id,
                    ).first()
                )
                if session is None:
                    return
                metadata = dict(session.metadata_ or {})
                metadata["pending_timeline"] = {
                    "run_id": run_id,
                    "timeline": timeline,
                }
                session.metadata_ = metadata
                await db.commit()

    async def get_pending_timeline(
        self,
        session_id: str,
        user_id: str,
        run_id: str,
    ) -> list[dict]:
        """读取指定待审批 run 的时间线。"""
        session_data = await self.get_session(session_id, user_id)
        metadata = session_data.get("metadata", {})
        pending = metadata.get("pending_timeline", {}) if isinstance(metadata, dict) else {}
        if pending.get("run_id") != run_id:
            return []
        timeline = pending.get("timeline", [])
        return timeline if isinstance(timeline, list) else []

    async def clear_pending_timeline(self, session_id: str, user_id: str) -> None:
        """审批完成或终止后清理临时时间线。"""
        async with get_session_lock(session_id):
            async with AsyncSessionLocal() as db:
                session = await db.run_sync(
                    lambda session: session.query(ChatSession).filter(
                        ChatSession.id == session_id,
                        ChatSession.user_id == user_id,
                    ).first()
                )
                if session is None:
                    return
                metadata = dict(session.metadata_ or {})
                metadata.pop("pending_timeline", None)
                session.metadata_ = metadata
                await db.commit()

    async def clear_session(self, session_id: str, user_id: str) -> None:
        """清除会话（级联删除消息）。"""
        async with get_session_lock(session_id):
            async with AsyncSessionLocal() as db:
                # 查找会话，验证属于该用户
                session = await db.run_sync(
                    lambda session: session.query(ChatSession).filter(
                        ChatSession.id == session_id, ChatSession.user_id == user_id
                    ).first()
                )

                if session:
                    # 删除会话（级联删除消息）
                    await db.delete(session)
                    await db.commit()
                    logger.info(f"【数据库会话管理】会话 {session_id} 已清除，属于用户: {user_id}")

    async def get_all_session_ids(self, user_id: str | None = None) -> list[str]:
        """获取所有会话 ID，如果提供了 user_id，则只返回该用户的会话"""
        async with AsyncSessionLocal() as db:
            if user_id:
                sessions = await db.run_sync(
                    lambda session: session.query(ChatSession).filter(ChatSession.user_id == user_id).all()
                )
            else:
                sessions = await db.run_sync(
                    lambda session: session.query(ChatSession).all()
                )
            return [session.id for session in sessions]

    async def get_user_sessions(self, user_id: str) -> list[dict]:
        """获取用户所有会话详细信息，按更新时间降序排列"""
        async with AsyncSessionLocal() as db:
            sessions = await db.run_sync(
                lambda session: session.query(ChatSession)
                .filter(ChatSession.user_id == user_id)
                .order_by(ChatSession.updated_at.desc())
                .all()
            )
            return [
                {
                    "id": session.id,
                    "title": session.title,
                    "pending_run_id": session.pending_run_id,
                    "created_at": session.created_at.isoformat() if session.created_at else None,
                    "updated_at": session.updated_at.isoformat() if session.updated_at else None
                }
                for session in sessions
            ]

    async def get_pending_run_id(self, session_id: str, user_id: str) -> str | None:
        """返回该会话待审批 run_id；无会话或不属于该用户返回 None。"""
        async with AsyncSessionLocal() as db:
            session = await db.run_sync(
                lambda s: s.query(ChatSession)
                .filter(ChatSession.id == session_id, ChatSession.user_id == user_id)
                .first()
            )
            return session.pending_run_id if session else None

    async def set_pending_run_id(
        self, session_id: str, user_id: str, run_id: str | None
    ) -> None:
        """写入/清除会话的待审批 run_id（校验所有权）。"""
        async with get_session_lock(session_id):
            async with AsyncSessionLocal() as db:
                session = await db.run_sync(
                    lambda s: s.query(ChatSession)
                    .filter(ChatSession.id == session_id, ChatSession.user_id == user_id)
                    .first()
                )
                if session is None:
                    return
                session.pending_run_id = run_id
                await db.commit()


# 全局数据库会话管理器实例：None 表示尚未初始化，由 init_database_session_manager
# 在应用启动时创建（app.services.session_manager 代理在未初始化时惰性创建等价实例）。
database_session_manager: DatabaseSessionManager | None = None


async def init_database_session_manager() -> DatabaseSessionManager:
    """
    初始化数据库会话管理器
    :return: 初始化完成的 DatabaseSessionManager 实例
    """
    global database_session_manager
    database_session_manager = await DatabaseSessionManager.create()
    return database_session_manager
