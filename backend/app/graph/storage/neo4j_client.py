"""Neo4j 连接层：驱动惰性单例 + 图 Schema 幂等初始化。

- get_neo4j_driver()：按 settings.neo4j_* 创建 AsyncDriver 单例（线程安全）。
- ensure_graph_schema()：幂等创建约束与索引；向量索引维度由 embed 模型探针自动测定，
  已存在索引维度不一致时报错提示清库重建，避免写入期才发现维度漂移。
"""


import asyncio
import threading

from app.core.settings import settings
from app.core.logger_handler import logger

_driver = None  # AsyncDriver 单例，线程安全
_driver_loop_id : int|None = None # 当前线程循环ID，用于判断是否已初始化
_driver_lock = threading.Lock() # 驱动初始化锁，确保线程安全

#向量索引维度在进程内只需探测一次
_probed_dims : int|None = None

#中文全文检索用cjk二元分词;若建索引节点发现该analyzer不可用，降级 standard analyzer

_FULLTEXT_ANALYZER = ("cjk", "standard")

_PROBE_TEXT = "Neo4j 向量索引维度探测 probe"


class GraphUnavailableError(RuntimeError):
    """Neo4j 未配置或驱动不可用：图谱功能统一降级信号（API 层转 503，主流程跳过图谱步骤）。"""


def neo4j_configured()->bool:
    """是否配置了 Neo4j（未配置时图谱功能降级：API 返回 503，主流程跳过图谱步骤）。"""
    return bool(settings.NEO4J_URI)

def get_neo4j_driver():
    """
    返回 AsyncDriver 类型的 Neo4j 驱动单例（线程安全）；未配置 NEO4J_URI 时抛出异常。
    AsyncDriver 的连接池绑定创建时的事件循环；检测到循环切换（测试环境每个用例一个新loop）时，重新创建驱动。
    """

    global _driver, _driver_loop_id
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    if _driver is not None and current_loop is not None and _driver_loop_id is not None and id(current_loop) != _driver_loop_id:
        logger.warning("Neo4j 驱动已初始化，但当前事件循环与初始化时不同，将重新创建驱动。")
        _driver = None

    if _driver is None:
        with _driver_lock:
            if _driver is None:
                if not neo4j_configured():
                    raise GraphUnavailableError("Neo4j 未配置，无法创建驱动。")
                from neo4j import AsyncGraphDatabase

                _driver = AsyncGraphDatabase.driver(
                    settings.NEO4J_URI,
                    auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
                )
                _driver_loop_id = id(current_loop) if current_loop is not None else None
                logger.info("Neo4j 驱动初始化完成。")
    return _driver

async def close_neo4j_driver():
    """关闭并清空 Neo4j 驱动单例（应用shutdown时调用）。"""
    global _driver, _probed_dims
    with _driver_lock:
        if _driver is not None:
            await _driver.close()
            _driver = None
            _probed_dims = None
            logger.info("Neo4j 驱动已关闭。")

def probe_embedding_dim(embedding_model)->int:
    """用embedding_model模型对探针文本求向量维度（同步，调用方需要 to_thread 异步化）。"""
    global _probed_dims
    if _probed_dims is None:
        if embedding_model is None:
            raise RuntimeError("embedding_model为空,无法探测向量维度。")
        _probed_dims = len(embedding_model.embed_query(_PROBE_TEXT))
        logger.info(f"成功探测到向量维度为 {_probed_dims}。")
    return _probed_dims


_SCHEMA_DDL = (
    # Chunk/Doc 不设单列 id 唯一约束：id 是业务键（md5/来源:序号）跨用户可重复，
    # 隔离由 (id, user_id) 复合 MERGE 键保证，查询一律叠加 user_id 过滤
    "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
    "CREATE CONSTRAINT entity_user_name_unique IF NOT EXISTS FOR (e:Entity) REQUIRE (e.user_id, e.name) IS UNIQUE",
    "CREATE CONSTRAINT entity_type_id_unique IF NOT EXISTS FOR (t:EntityType) REQUIRE t.id IS UNIQUE",
    "CREATE CONSTRAINT note_id_unique IF NOT EXISTS FOR (n:Note) REQUIRE n.id IS UNIQUE",
    "CREATE INDEX chunk_user_index IF NOT EXISTS FOR (c:Chunk) ON (c.user_id)",
    "CREATE INDEX chunk_source_user_index IF NOT EXISTS FOR (c:Chunk) ON (c.user_id, c.kind, c.source_id)",
    "CREATE INDEX entity_user_index IF NOT EXISTS FOR (e:Entity) ON (e.user_id)",
    "CREATE INDEX doc_user_index IF NOT EXISTS FOR (d:Doc) ON (d.user_id)",
)

async def _existing_vector_dims(driver)->int|None:
    """查询当前图谱中已存在的向量索引维度（若不存在则返回 None）。"""
    result = await driver.execute_query(
    "SHOW VECTOR INDEXES YIELD name, options WHERE name = 'chunk_embedding_index' RETURNING options"
    )

    for record in result.records:
        config = (record.get("options", {}).get("indexConfig", None)) or {}
        dims =config.get("vector_dimensions")
        if dims is not None:
            return int(dims)
    return None

async def _create_fulltext_index(driver)-> None:
    """按优先级尝试 analyzer 建 Chunk 全文索引。全部失败则抛出异常。"""

    last_error: Exception | None = None
    for analyzer in _FULLTEXT_ANALYZER:
        try:
            await driver.execute_query(
                "CREATE FULLTEXT INDEX chunk_text_index IF NOT EXISTS FOR (c:Chunk) ON EACH [c.text] "
                f"OPTIONS {{indexConfig: {{`fulltext.analyzer`: '{analyzer}', `fulltext.eventually_consistent`: false}}}}"
            )
            if analyzer != _FULLTEXT_ANALYZER[0]:
                logger.warning(f"⚠️ fulltext analyzer '{_FULLTEXT_ANALYZER[0]}' 不可用，已降级 '{analyzer}'")

            return
        except Exception as e:
            last_error = e
            logger.warning(f"⚠️ fulltext analyzer '{analyzer}' 时出错: {e}")
    raise RuntimeError(f"所有 fulltext analyzer 均失败，无法创建全文索引。{last_error}")

async def ensure_graph_schema(embedding_model=None)->None:
    """幂等初始化图约束与索引：embedding_model 就绪时同时确保向量索引维度匹配"""
    driver = get_neo4j_driver()

    for ddl in _SCHEMA_DDL:
        await driver.execute_query(ddl)

    await _create_fulltext_index(driver)

    if embedding_model is None:
        logger.warning("⚠️ embed 模型未就绪，跳过向量索引创建（检索前需完成 Schema 初始化）")
        return

    dims = await asyncio.to_thread(probe_embedding_dim, embedding_model)
    existing = await _existing_vector_dims(driver)
    if existing is not None and existing != dims:
        raise RuntimeError(
            f"向量索引维度不匹配：已存在 {existing} 维，探测到 {dims} 维。"
            "请检查 embed 模型是否正确配置。"
        )
    await driver.execute_query(
        "CREATE VECTOR INDEX chunk_embedding_index IF NOT EXISTS FOR (c:Chunk) ON c.embedding "
        "OPTIONS {indexConfig: {`vector.dimensions`: $dims, `vector.similarity_function`: 'cosine'}}",
        {"dims": dims},
    )
    logger.info(f"成功创建向量索引 chunk_embedding_index，维度为 {dims}。")
