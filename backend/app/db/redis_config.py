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
    current_loop_id = id(asyncio.get_event_loop())

    if _pool is not None and _pool_loop_id != current_loop_id:
        try:
            await _pool.disconnect()
            _pool_loop_id = current_loop_id
        except Exception:
            pass
        _pool = None

    if _pool is None:
        _pool = redis.ConnectionPool(
            host=REDIS_HOST,
            port=REDIS_PORT,
            db=REDIS_DB,
            decode_responses=True,
        )
        _pool_loop_id = current_loop_id
    return _pool

async def connect_redis():
    """从连接池获取Redis客户端"""
    pool = await _get_pool()
    return redis.Redis(connection_pool=pool)

async def close_redis():
    """关闭Redis连接池"""
    global _pool,_pool_loop_id
    if _pool:
        try:
            await _pool.disconnect()
        except Exception:
            pass
        _pool = None
        _pool_loop_id = None

async def check_redis_connection()->bool:
    """检查Redis连接"""
    try:
        redis_client = await connect_redis()
        await redis_client.ping()
        return True

    except Exception as e:
        logger.error(e)
        return False

async def get_redis_cache_str(key:str)->str|None:
    """根据key获取redis缓存（字符串类型）"""
    try:
        redis_client = await connect_redis()
        return await redis_client.get(key)
    except Exception as e:
        logger.warning(f"获取redis缓存失败:{e}")
        return None
async def get_redis_cache_json(key:str) -> dict | None:
    """格局key获取redis缓存（字典或者类型类型）"""
    try:
        redis_client = await connect_redis()
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        logger.warning(f"获取redis的缓存失败：{e}")
        return None

async def set_redis_cache_str(key:str, value:Any,expire:int = 3600)->bool:
    """
    根据key设置redis缓存

    :param key:缓存键
    :param value 缓存值
    :param expire:过期时间
    """
    try:
        redis_client = await connect_redis()
        if isinstance(value,str):
            await redis_client.set(key,value,ex=expire)
        elif isinstance(value,(dict,list)):
            await redis_client.set(key,json.dumps(value,ensure_ascii=False),ex=expire)
        else:
            await redis_client.set(key,str(value),ex=expire)
        return True
    except Exception as e:
        logger.warning(f"设置redis缓存失败：{e}")
        return False

    
