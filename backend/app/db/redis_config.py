import asyncio
import json
from typing import Any

import redis.asyncio as redis
from redis.asyncio import ConnectionPool

from backend.app.core.logger_handler import logger
from backend.app.core.settings import settings

REDIS_HOST = settings.REDIS_HOST
REDIS_PORT = settings.REDIS_PORT
REDIS_DB = settings.REDIS_DB

_pool: ConnectionPool|None = None
_pool_loop_id : int | None = None

async def _get_pool() -> ConnectionPool:
    """获取或者创建Redis连接池，如果event loop发生变化则重建"""
    global _pool,_pool_loop_id
    
