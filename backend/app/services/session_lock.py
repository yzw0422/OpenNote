"""会话级进程内互斥锁（agent 编排层与 DatabaseSessionManager 共用）。

设计要点：
1. 键只用 session_id：`ChatSession.id` 是全局主键，两个用户不可能合法共享同一个 id；
   把 user_id 编进键反而会放过「同一 id 被不同用户并发访问」这种本该串行化的场景。
2. 可重入（按 asyncio 任务识别持有者）：agent 编排层为整次 run 持锁，run 内部还会调用
   DatabaseSessionManager 的加锁方法；asyncio.Lock 本身不可重入，直接用会自死锁。
3. 引用计数 + 退出即回收：注册表不随会话数无限增长，也避免把绑定在旧事件循环上的锁
   带到新事件循环（asyncio.Lock 只在争用时校验所属 loop，问题很隐蔽）。
4. 这是进程内锁，只解决同进程并发；跨进程/多 worker 的最终一致性仍由数据库主键唯一
   约束与幂等写入兜底。
"""
from __future__ import annotations

import asyncio
from typing import Any

# 非任务上下文（理论上不会出现）下的占位持有者：此时锁不可重入。
_NO_OWNER = object()

# session_id -> SessionLock，最后一个持有者退出时回收
_locks: dict[str, "SessionLock"] = {}


class SessionLock:
    """可重入的会话级互斥锁。

    - 同一 asyncio 任务重复获取只累加深度计数，不阻塞自己；
    - 不同任务之间互斥，与 asyncio.Lock 语义一致；
    - 支持 `async with`（推荐用法），也保留 acquire/release。
    """

    __slots__ = ("_session_id", "_lock", "_owner", "_depth", "_refs")

    def __init__(self, session_id: str) -> None:
        self._session_id = session_id
        self._lock = asyncio.Lock()
        self._owner: Any = None
        self._depth = 0
        self._refs = 0

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def locked(self) -> bool:
        """底层互斥量是否被占用（重入期间同样为 True）。"""
        return self._lock.locked()

    async def acquire(self) -> None:
        """获取锁（同一任务可重入）。"""
        task = asyncio.current_task()
        if task is not None and self._owner is task:
            self._depth += 1
            return
        await self._lock.acquire()
        self._owner = task if task is not None else _NO_OWNER
        self._depth = 1

    def release(self) -> None:
        """释放一层锁；深度归零才真正放给其他任务。"""
        if self._depth <= 0:
            raise RuntimeError(f"SessionLock({self._session_id}) 未持有，无法释放")
        self._depth -= 1
        if self._depth == 0:
            self._owner = None
            self._lock.release()

    async def __aenter__(self) -> "SessionLock":
        # 先登记引用（含等待期），保证等待过程中锁对象不会被注册表回收
        _retain(self)
        try:
            await self.acquire()
        except BaseException:
            _drop_ref(self)
            raise
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        try:
            self.release()
        finally:
            _drop_ref(self)


def get_session_lock(session_id: str) -> SessionLock:
    """取该会话的锁对象（不存在则创建）。调用方应立刻 `async with` 使用。"""
    lock = _locks.get(session_id)
    if lock is None:
        lock = SessionLock(session_id)
        _locks[session_id] = lock
    return lock


def reset_session_locks() -> None:
    """测试用：清空锁注册表。仅可在没有任务持锁时调用。"""
    _locks.clear()


def active_session_lock_count() -> int:
    """测试用：当前注册表中的锁数量。"""
    return len(_locks)


def _retain(lock: SessionLock) -> None:
    lock._refs += 1


def _drop_ref(lock: SessionLock) -> None:
    lock._refs -= 1
    if lock._refs <= 0 and _locks.get(lock._session_id) is lock:
        del _locks[lock._session_id]
