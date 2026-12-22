"""本地检索器：全部走Neo4j 图存储（种子=Chunk 向量+全文，图拓展=实体/关系/提及 chunk）

- search_notes -> search_chunks(kinds=['note'])
- search_knowledge_base -> search_chunks(kinds=['doc'])
- hybrid_search -> search_chunks(kinds=None)(单次调用，RRF 已融合笔记与文档)
- search_graph -> 实体候选词匹配-> 实体证据 + 命中实体的chunk 片段补充

工具名保持不变，执行层为图存储检索。
"""
import asyncio
from collections.abc import Callable
from typing import Any
from app.core.logger_handler import logger
from app.db.db_config import AsyncSessionLocal
from app.graph.schemas.graph import ChunkHit
from app.graph.storage import get_graph_store
from app.rag.agentic_rag.query_entity_extractor import QueryEntityExtractor
from app.rag.agentic_rag.schema import Evidence,EvidenceImage,RetrievalStep
from app.graph.storage.neo4j_graph_store import Neo4jGraphStore
from sqlalchemy.util import await_only


class LocalRetriever:
    def __init__(
            self,
            note_service:Any | None =None,
            session_factory:Callable[[],Any]=AsyncSessionLocal,
            query_entity_extractor:QueryEntityExtractor|None=None,
    ):
        self.note_service = note_service
        self.session_factory = session_factory
        self.query_entity_extractor = query_entity_extractor
    async def _search_chunks(self,user_id:str,step:RetrievalStep,kinds:list[str]|None)->list[Evidence]:
        """种子检索：向量+全文（store 内 RRF 已融合笔记与文档）"""
        async with self.session_factory() as db:
            store = get_graph_store(db)
            embedding = await self._query_embedding(step.query)
            hits = await store.search_chunks(user_id,embedding,step.query,kinds,step.top_k)
            return [self._chunk_to_evidence(hit) for hit in hits]
    async def search(self,user_id:str,steps:list[RetrievalStep])->list[Evidence]:
        """执行检索"""
        evidences:list[Evidence] = []
        for step in steps:
            try:
                if step.tool =="search_notes":
                    evidences.extend(await self._search_chunks(user_id,step,['note']))
                elif step.tool =="search_knowledge_base":
                    evidences.extend(await self._search_chunks(user_id,step,['doc']))
                elif step.tool =="search_graph":
                    evidences.extend(await self._search_graph(user_id,step))
                elif step.tool =="hybrid_search":
                    evidences.extend(await self._search_chunks(user_id,step,None))
            except Exception as e:
                logger.error(f"检索失败：{e}")
        return evidences
    async def _search_graph(self,user_id:str,step:RetrievalStep)->list[Evidence]:
        """从知识库中检索：先抽取实体候选词匹配实体（证据=描述+类型+别名+关联来源），
        Neo4j 主路径再补命中实体所在的chunk片段，让图谱证据有正文可引
        """
        evidences:list[Evidence] = []
        names = await self._entity_candidates(step.query)
        matched_entity_ids = []
        async with self.session_factory() as db:
            store = get_graph_store(db)
            seen_entity_ids:set[str] = set()
            for name in names:
                entities = await store.search_entities(user_id,name,limit=step.top_k)
                for entity in entities:
                    if entity.id in seen_entity_ids:
                        continue
                    seen_entity_ids.add(entity.id)
                    matched_entity_ids.append(entity.id)
                    links = await store.get_entity_notes(user_id, entity.id) # 获取实体关联的笔记
                    noted:set[str] = set()
                    notes:list[str] = []
                    for link in links:
                        label =link.source_name or link.note_id
                        if label in noted:
                            continue
                        noted.add(label)
                        notes.append(label)
                    title = entity.display_name or entity.name
                    content = entity.description or ""
                    if content:
                        content +=f"{content}(类型：{entity.type_id or "无"}；{",".join(entity.aliases) if entity.aliases else ""})"
                    if notes:
                        content = f"{content}\n 关联来源：{','.join(notes)}" if content else "关联来源："+"，".join(notes)
                    evidences.append(Evidence(
                        id=entity.id,
                        source="graph",
                        title=title,
                        content = content or title,
                        metadata={"type_id":entity.type_id,"aliases":entity.aliases}
                    ))
            if isinstance(store,Neo4jGraphStore) and matched_entity_ids:
                try:
                    chunk_hits = await store.get_chunks_mentioning(user_id,matched_entity_ids,limit=6)
                except NotImplementedError:
                    chunk_hits =[]
                evidences.extend([self._chunk_to_evidence(hit) for hit in chunk_hits])
            return evidences
    async def _entity_candidates(self,query:str)->list[str]:
        """从问句中抽取实体。优先LLM,失败时回落规则。"""
        extractor = self.query_entity_extractor or QueryEntityExtractor()
        from app.rag.agentic_rag.query_entity_extractor import _fallback_candidates
        try:
            return await extractor.extract(query)
        except Exception as e:
            from app.core.logger_handler import logger
            logger.warning(f"【抽取实体】从 {query} 中抽取实体时出错: {e}")
            return _fallback_candidates(query)
    @staticmethod
    async def _query_embedding(query:str)->list[float]|None:
        """query 向量实时计算（失败返回None,退化为纯全文检索）"""
        from app.core.background_init import init_manager
        model = init_manager.embed_model
        if model is None or not query:
            return None
        try:
            return await asyncio.to_thread(model.embed_query,query)
        except Exception as e:
            return None
    @staticmethod
    def _chunk_to_evidence(hit:ChunkHit)->Evidence:
        """将ChunkHit 转换为Evidence"""
        images: list[EvidenceImage] = []
        if hit.kind == "doc" and hit.source_id:
            document = hit.source_name or "知识库文档"
            images = [
                EvidenceImage(
                    url=f"/knowledge/image/{hit.source_id}/{path}",
                    document=document,
                    page=hit.page,
                )
                for path in hit.image_paths
            ]
        return Evidence(
            id=hit.id,
            source="note" if hit.kind is None else "knowledge_base",
            title=hit.source_name or ("笔记" if hit.kind is None else "知识库文档"),
            content=hit.text,
            score=hit.score,
            images=images,
            metadata={
                "source_id": hit.source_id,
                "chunk_index": hit.chunk_index,
                "page": hit.page,
                "image_paths": hit.image_paths,
                **hit.metadata,
            },
        )


if __name__ == '__main__':
    print("LocalRetriever 测试")
