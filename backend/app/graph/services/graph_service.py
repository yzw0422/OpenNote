"""
图谱业务编排； 抽取触发、抽取管线、生命周期清理

抽取管线在 create_task 后不管的任务内执行，自开启 AsyncSessionLocal 会话。
失败不阻塞笔记主流程，写回 extract_logs(failed) 并推送失败事件。
"""

import asyncio
import hashlib
import json
import uuid

import numpy as np
from app.db.db_config import AsyncSessionLocal
from app.graph.extraction.chunk_matcher import build_text_chunks, match_entities_in_chunks
from app.graph.schemas.graph import EntityIn
from app.graph.services.event_bus import event_bus
from app.graph.storage import get_graph_store
from app.models.graph import GraphExtractLog, GraphBuildTask
from neo4j.exceptions import Neo4jError
from sqlalchemy import delete
from sqlalchemy import select
from app.graph.storage.neo4j_client import GraphUnavailableError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.logger_handler import logger
from app.models.note import Note
from app.graph.extraction.link_parser import parse_links
from app.graph.extraction.entity_extractor import extract_entities
from app.models.graph import GraphDoc
from datetime import datetime

from sqlalchemy.util import await_only

#任务失败重试上限（超过后标记为失败，需要手动重试）
MAX_TASK_ATTEMPTS = 3


def _graph_degradation_errors()->tuple:
    """图谱降级捕获的异常：未配置（GraphUnavailableError） 与运行期运行故障（Neo4jError）"""
    from neo4j.exceptions import Neo4jError

    return GraphUnavailableError,Neo4jError


def content_hash(content:str)->str:
    """抽取内容hash(MD5):任务判重与抽取日志幂等的唯一标识，内容不变不重抽"""
    return hashlib.md5((content or "").encode("utf-8")).hexdigest()


def document_body_from_payload(payload: dict) -> str:
    """文档任务通常只携带预切片 chunks，抽取前需还原为完整正文。"""
    body = payload.get("text", "")
    if body:
        return body
    return "\n\n".join(
        str(chunk.get("text", ""))
        for chunk in payload.get("chunks", [])
        if isinstance(chunk, dict) and chunk.get("text")
    )


async def _type_name_to_id(store,user_id:str)->dict[str,str]:
    """
    把LLM 返回的语义类型名 （person/tech/concept/...） 映射到类型id.

    通过 store.list_types 获取（所有用户定义的类型）
    避免抽取时类型缺失而丢弃 type_id

    """
    types = await store.list_types(user_id)
    return {t.name:t.id for t in types}

async def _ensure_extract_log(db:AsyncSession,user_id:str,source_id:str,content_hash_value:str,
                              source_type:str="note")-> bool:
    """
    返回False 表示哈希相同需要跳过：True 表示继续抽取（写入 pending）
    source_id 为笔记 UUID 或文档 md5:source_type 为note/doc.
    """

    row = (await db.execute(
        select(GraphExtractLog).where(
            GraphExtractLog.user_id == user_id,
            GraphExtractLog.note_id == source_id,
            GraphExtractLog.source_type == source_type,
        )
    )).scalar_one_or_none()

    if row and row.status!="failed":
        if row.content_hash == content_hash_value:
            return False

    if row is None:
        db.add(
            GraphExtractLog(
                id=str(uuid.uuid4()),
                user_id=user_id,
                note_id=source_id,
                source_type=source_type,
                content_hash=content_hash_value,
                status="pending",
            )
        )
    else:
        row.content_hash = content_hash_value
        row.status = "pending"
        row.error_message = None

    try:
        await db.commit()
    except IntegrityError:
        # 并发竞态：两个调度同时插入同一 (user_id, note_id, source_type)，
        # 唯一约束冲突 → 回滚重查复用（按新行语义继续抽取）。
        await db.rollback()
        row = (await db.execute(
            select(GraphExtractLog).where(
                GraphExtractLog.user_id == user_id,
                GraphExtractLog.note_id == source_id,
                GraphExtractLog.source_type == source_type,
            )
        )).scalar_one_or_none()
        if row is None:
            db.add(
                GraphExtractLog(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    note_id=source_id,
                    source_type=source_type,
                    content_hash=content_hash_value,
                    status="pending",
                )
            )
        else:
            row.content_hash = content_hash_value
            row.status = "pending"
            row.error_message = None
        await db.commit()
    return True


async def _run_extraction(
        source_id:str,
        user_id:str,
        title:str,
        body_hash:str,
        body:str =None,
        source_type:str="note",
        chunks:list[dict]|None=None,
        claim_check = None
)->bool:
    """
    抽取管线：LLM 抽取 -> upsert 实体/关系 -> 先请后插来源关联 -> 落日志-> 推送

    source_type="note" 时额外做双链解析与笔记双链边；“doc”时 不做双链（文档不入笔记图），
    写入 Chunk 节点与Chunk级 MENTIONS 边：chunks 为上传管线预先切好的payload。
    (含 page/image_paths),未提供时对body现切（笔记路径）。

    返回 True 表示任务完成 （含“来源已删除/无正文”这类无事可做的正常终态），
    False 表示任务失败（如异常、重试上限）。
    """
    try:
        async with AsyncSessionLocal() as db:
            if body is None:
                if source_type=="doc":
                    logger.info(f"文档抽取缺少正文：source_id={source_id}")
                    return True
                note = (await db.execute(
                    select(Note).where(
                        Note.id == source_id,
                        Note.user_id == user_id,
                    )
                )).scalar_one_or_none()
                if not note:
                    return True

                title = title or note.title
                body = note.content
                body_hash = content_hash(body)

            store = get_graph_store(db)

            #1. 双链解析（仅笔记：同步、快）
            links = parse_links(body) if source_type =="note" else []

            #2.LLM 抽取
            from app.core.background_init import init_manager
            chat_model = init_manager.chat_model
            if chat_model is None:
                raise RuntimeError("LLM 模型未初始化")
            result = await extract_entities(title,body,chat_model)


            # 2.5 来源存在性复检：LLM 抽取期间来源可能被删除（清理先于抽取完成），
            # 此时放弃写入，避免“复活”已清理的数据

            if source_type =="doc":
                alive = (await db.execute(
                    select(GraphDoc.id).where(
                        GraphDoc.user_id == user_id,
                        GraphDoc.id == source_id,
                    )
                )).first()
            else:
                alive = (await db.execute(
                    select(Note.id).where(
                        Note.user_id == user_id,
                        Note.id == source_id,
                    )
                )).first()

            if alive is None:
                #清理遗留的pending日志，提交后放弃
                await db.execute(
                    delete(GraphExtractLog).where(
                        GraphExtractLog.user_id == user_id,
                        GraphExtractLog.note_id == source_id,
                        GraphExtractLog.source_type == source_type,
                    )
                )
                await db.commit()
                return True

            #2.6 认领复检：抽取期间任务被重新入队（状态/令牌/哈希已变）则放弃写入，
            # 防旧正文的抽取结果覆盖新任务（写图谱的最后一道闸）
            if claim_check is not None and not await claim_check():
                logger.info(f"抽取任务被重新入队：放弃写入：source_id={source_id}")
                return True

            # upsert 实体+关系（关系按来源溯源，先请后写）
            type_map = await _type_name_to_id(store,user_id)
            name_to_id:dict[str,str]={}
            new_count = 0
            update_count =0
            for ent in result.entities:
                e = await store.upsert_entity(
                  user_id=user_id,
                entity=EntityIn(
                        name=ent.name,
                        display_name=getattr(ent, "display_name", None) or ent.name,
                        aliases=ent.aliases,
                        description=ent.description,
                    confidence=0.8,
                    type_id = type_map.get(ent.type) if ent.type else None,
                    source_note_ids=[source_id]
                    )
                )
                name_to_id[ent.name] = e.id
                new_count += 1 # 新实体计数
            source_rels =[
                {"source_id":name_to_id[rel.source],"target_id":name_to_id[rel.target],
                 "relation_type":rel.relation_type,"confidence":0.7
                 }
            for rel in result.relations if rel.source in name_to_id and rel.target in name_to_id
            ]

            await store.set_relations_from_source(user_id,source_type,source_id,source_rels)

            #4.5 记录本来源于此前的关联：写入后据此收缩 source_note_ids 并孤儿清扫
            # 防正文已删除的旧实体继续以图证据身份存在
            old_entities_id = await store.source_entity_candidates(user_id,source_type,source_id)

            mention_links = [
                {"entity_id":name_to_id[ent.name],"mention_count":len(ent.mentions),
                 "context":[{"snippet":m} for m in ent.mentions]
                 } for ent in result.entities if ent.name in name_to_id
            ]

            await store.ensure_source_node(user_id,source_type,source_id,title)
            await store.set_source_mentions(user_id,source_type,source_id,mention_links)

            #5.5 Chunk 写入Chunk级 MENTIONS （规则匹配零 LLM成本）
            chunk_payloads = list(chunks) if chunks else [
                {"chunk_index":i,"text": text}
                  for i,text in enumerate(await asyncio.to_thread(build_text_chunks,body or ""))
            ]

            if chunk_payloads:
                texts = [chunk["text"] for chunk in chunk_payloads]
                embed_model = init_manager.embed_model
                if embed_model :
                    vectors = await asyncio.to_thread(embed_model.embed_documents,texts)
                    for chunk,vector in zip(chunk_payloads,vectors):
                        chunk["embedding"] = vector

                await store.upsert_chunks(user_id,source_type,source_id,title,chunk_payloads)

                matched = match_entities_in_chunks(result.entities,texts)
                await store.set_chunk_mentions(
                    user_id=user_id,
                    source_type=source_type,
                    source_id=source_id,
                    links=[
                        {"entity_id":name_to_id[name],"chunk_indexes":idxs}
                        for name,idxs in matched.items() if name in name_to_id
                    ]

                )

            # 引用收缩：本轮抽取未再关联的旧实体摘除本来源，无任何应用残留即级联删除

            removed = [eid for eid in old_entities_id if eid not in name_to_id.values()]
            if removed:
                await store.sweep_orphan_entities(user_id=user_id,candidate_entity_ids=removed,removed_source_ids=[source_id])
                logger.info(f"删除旧实体：{removed}")

            #6. 笔记双链边：先清后插出边（目标笔记需要存在，Neo4J单向存储、查询双向匹配）
            if source_type == "note":
                wiki_targets = []
                for link in links:
                    target = (
                        await db.execute(
                            select(Note).where(
                                Note.user_id == user_id,
                                Note.title == link
                            )
                        )
                    ).scalars().first()
                    if target:
                        wiki_targets.append(
                            {"target_note_id":target.id,
                             "target_title":link,
                             "kind":"wiki"
                             }
                        )
                await store.set_note_wiki_edges(user_id=user_id,note_id=source_id,links=wiki_targets)


            # 7. 落日志（日志行缺失时自建————抽取期间被清理或从未持久化时不得崩溃）

            log = (
                await db.execute(
                    select(GraphExtractLog).where(
                        GraphExtractLog.user_id == user_id,
                        GraphExtractLog.note_id == source_id,
                        GraphExtractLog.source_type == source_type
                    )
                )
            ).scalar_one_or_none()

            if not log:
                log = GraphExtractLog(
                    id=source_id,
                    user_id=user_id,
                    note_id=source_id,
                    source_type=source_type,
                    content_hash=body_hash,
                    status="pending",
                )
                db.add(log)

            log.status = "success"
            log.content_hash = body_hash
            log.new_count = new_count
            log.update_count = update_count
            log.finished_at = datetime.now()
            await db.commit()

            await event_bus.publish(
                user_id=user_id,
                event={
                    "type":"extract_done",
                    "note_id":source_id,
                    "source_type":source_type,
                    "status":"success",
                    "new_count":new_count,
                    "update_count":update_count,

                }
            )
            return True
    except Exception as e:
        logger.error(f"抽取失败：{e}")

        try:
            async with AsyncSessionLocal() as db:
                log = (
                    await db.execute(
                        select(GraphExtractLog).where(
                            GraphExtractLog.user_id == user_id,
                            GraphExtractLog.note_id == source_id,
                            GraphExtractLog.source_type == source_type
                        )
                    )
                ).scalar_one_or_none()
                if log:
                    log.status = "failed"
                    log.error_message = str(e)[:500]
                    log.finished_at = datetime.now()
                    await db.commit()
            await event_bus.publish(
                user_id=user_id,
                event={
                    "type":"extract_failed",
                    "note_id":source_id,
                    "source_type":source_type,
                    "status":"failed",
                    "error":str(e)[:200],
                }
            )
        except Exception as e2:
            logger.info(f"写失败日志/推送失败 source_id={source_id} error={e2}")
        return False
async def _enqueue_build_task(
        user_id:str,
        source_type:str,
        source_id:str,
        title:str,
        body_hash:str,
        payload:dict,
        force:bool = False
        )->bool:
    """任务表幂等 upsert(同来源重触发覆盖并置 pending;内容变化重置重试计数)"""
    payload_json = json.dumps(payload,ensure_ascii=False)
    async with AsyncSessionLocal() as db:
        row = (await db.execute(
            select(GraphBuildTask).where(
                GraphBuildTask.user_id == user_id,
                GraphBuildTask.source_type == source_type,
                GraphBuildTask.source_id == source_id,
            )
        )).scalar_one_or_none()

        if not row:
            db.add(GraphBuildTask(
                id=str(uuid.uuid4()),
                user_id=user_id,
                source_type=source_type,
                source_id=source_id,
                title=title,
                content_hash=body_hash,
                payload=payload_json,
                status="pending",
                force=force,
            ))
        else:
            content_changed = row.content_hash != body_hash
            row.title = title
            row.content_hash = body_hash
            row.payload = payload_json
            row.status = "pending"
            row.force = force
            row.error_message = None
            row.force = force
            if content_changed:
                row.attempt =0
        await db.commit()
    return True
async def maybe_schedule_extraction(
        note_id:str,
        user_id:str,
        title:str,
        content:str,
)->bool:
    """笔记保存后触发：入队图谱构建任务（worker 异步消费：哈希判重在worker 侧做）"""
    return await _enqueue_build_task(
        user_id=user_id,
        source_type="note",
        source_id=note_id,
        title=title,
        body_hash=content_hash(content),
        payload={"text":content or ""},
    )

async def maybe_schedule_doc_extraction(
        user_id:str,
        md5:str,
        filename:str,
        content:str,
        chunks:list[dict]|None = None,
)->bool:
    """
    知识库文档抽取触发（上传成功后由知识库管线调用）：
    1. upsert graph_docs 文档注册行（id=md5,幂等）；
    2. 入队构建任务（payload 优先携带长传管线预切的chunks,保留 page/图片元数据）
    未携带时 worker 对全文兜底现切
    返回是否入队。失败不阻塞上传主流程。
    """
    body_hash = content_hash(content)
    async with AsyncSessionLocal() as db:
        doc = (
            await db.execute(
            select(GraphDoc).where(
                GraphDoc.id == md5,GraphDoc.user_id==user_id
            )
        )

    ).scalar_one_or_none()

        if doc is None:
            db.add(GraphDoc(
                id=md5,
                user_id=user_id,
                filename=filename,
            ))

        elif doc.filename != filename:
            doc.filename = filename

        await db.commit()

    payload = {"chunks":chunks} if chunks else {"text":content or ""}
    return await _enqueue_build_task(
        user_id=user_id,
        source_type="doc",
        source_id=md5,
        title=filename,
        body_hash=body_hash,
        payload=payload,
    )
async def manual_re_extract(
        note_id:str,

        user_id:str
)->bool:
    """手动重抽：强制入队构建任务（worker 跳过哈希判重）"""
    async with AsyncSessionLocal() as db:
        row = (await db.execute(
            select(GraphExtractLog).where(
                GraphExtractLog.note_id == note_id,
                GraphExtractLog.user_id == user_id,
                GraphExtractLog.source_type == "note",
            )
        )).scalar_one_or_none()

        h = row.content_hash if row else ""
        if row is None:
            db.add(GraphExtractLog(
                id= str(uuid.uuid4()),
                note_id= note_id,
                user_id= user_id,
                content_hash= h,
                status="pending",
            ))

        else:
            row.status = "pending"
            row.error_message = None
        await db.commit()
    return await _enqueue_build_task(user_id,"note",note_id,"",h,{},force=True)


async def process_task(task_id:str,run_token:str|None = None)->bool:
    """执行单条已认领（running）的构建任务：哈希判重 -> 跑抽取管线 -> 回写任务状态

    run_token 为worker 认领时写入的令牌：执行前与回写前均需验证未被替换———期间任务被重新入队
    （编辑/force 触发） 则本次结果作废（不写终态、不重试）,防止内容覆盖新任务。
    传入None 走无令牌兼容路径（直接调用/旧测试）
    返回任务是否到达终态（completed/failed）; 重试（重回pending）返回False
    """
    async with AsyncSessionLocal() as db:
        task = (await db.execute(
            select(GraphBuildTask).where(
                GraphBuildTask.id == task_id,
            )
        )).scalar_one_or_none()
        if task is None or task.status != "running":
            return True

        if run_token and task.run_token != run_token:
            # 认领即易主 （重启恢复/重试竞态）：令牌已换，本次放弃
            logger.info(f"task {task_id} run_token 已换，本次放弃")
            return True
        user_id,source_type,source_id = task.user_id,task.source_type,task.source_id
        title,body_hash,force = task.title or "",task.content_hash,bool(task.force)

        payload_raw = task.payload
        attempts = task.attempts

        async def _claim_still_valid()->bool:
            """抽取中途校验：任务未被重新入队（状态/令牌/内容哈希均未变）才允许写图谱"""
            row = (
                await db.execute(
                    select(GraphBuildTask).where(
                        GraphBuildTask.id == task_id,
                    )
                )
            ).scalar_one_or_none()
            return (row is not None and row.status == "running"
                    and (run_token is None or row.run_token == run_token)
                    and row.content_hash == body_hash
                    )
        if not force:
            proceed = await _ensure_extract_log(
                db=db,
                user_id=user_id,
                source_id=source_id,
                content_hash_value=body_hash,
                source_type=source_type,
            )
            if not proceed:
                task.status = "completed"
                task.error_message = None
                await db.commit()
                return True
        else:
            #强制重抽：extract_logs 置pending ,让管线正常回落 success
            row =(await db.execute(
                select(GraphExtractLog).where(
                    GraphExtractLog.note_id == source_id,
                    GraphExtractLog.user_id == user_id,
                    GraphExtractLog.source_type == source_type,
                )
            )).scalar_one_or_none()
            if row is None:
                row.status = "pending"
                row.error_message = None
                await db.commit()
        try:
            payload = json.loads(payload_raw) if payload_raw else {}
        except ValueError:
            payload = {}
        if source_type=="doc":
            chunks = payload.get("chunks",[])
            body = document_body_from_payload(payload)
        else:
            # 笔记：优先用入队时的正文（与 content_hash 一致）: force 重抽payload为空 -> 管线读 Note表最新内容
            body = payload.get("text","")
            chunks = None

        ok = await _run_extraction(
            source_id=source_id,
            user_id=user_id,
            title=title,
            body_hash=body_hash,
            body=body,
            source_type=source_type,
            chunks=chunks,
            claim_check=_claim_still_valid
        )

        async with AsyncSessionLocal() as db:
            task = (await db.execute(
                select(GraphBuildTask).where(
                    GraphBuildTask.id == task_id,
                )
            )).scalar_one_or_none()
            if task is None:
                return True

            #认领守卫：执行期间任务被重新入队（状态/令牌已变）时本次结果作废
            # 不写终态、不重试——新荷载已回 pending,由新认领者消费

            if run_token is not None and (task.status != "running" or task.run_token != run_token):
                logger.info(f"task {task_id} run_token 已换，本次放弃")
                return True
            if ok:
                task.status = "completed"
                task.error_message = None
                await db.commit()
                return True

            if task.attempts < MAX_TASK_ATTEMPTS:
                # 重试:重回pending,若extract log 已被管线置failed,_ensure_extract_log 会返回 False
                # 允许 failed 状态重新进入，无需额外处理
                task.status = "pending"
                task.error_message = "抽取失败，待重试"
                await db.commit()
                return False

            task.status = "failed"

            log = (
                await db.execute(select(GraphExtractLog).where(
                    GraphExtractLog.note_id == source_id,
                    GraphExtractLog.user_id == user_id,
                    GraphExtractLog.source_type == source_type,
                ))
            ).scalar_one_or_none()

            task.error_message = log.error_message or "抽取失败"
            await db.commit()
            return True

async def clean_note_graph(db:AsyncSession,user_id:str,note_id:str)->None:
    """笔记删除联动：清理该笔记的双链边、实体联动、Chunk、抽取日志、溯源关系，
    并清理因该笔记而变成的孤儿实体（事务内调用）

    Neo4j 不可用时跳过图谱清理，Mysql抽取日志仍要删除
    """
    store = get_graph_store(db)
    try:
        candidates = await store.clear_source_data(user_id, "note", note_id)
        await store.sweep_orphan_entities(user_id,candidates,[note_id])

    except _graph_degradation_errors() as e:
        logger.warning(f"Neo4j不可用，跳过图谱清理：{e}")

    await db.execute(delete(GraphExtractLog).where(GraphExtractLog.note_id == note_id,GraphExtractLog.user_id == user_id))


async def cleanup_doc_graph(user_id:str,doc_id:str)->None:
    """知识库文档删除成功：清理该文档的图节点与注册行/抽取日志、
    实体关系、Chunk、溯源关系，并清理因该文档而变成的孤儿实体（事务内调用）

    与 clean_note_graph 不同，文档删除走知识库服务（无DB会话），故自开AsyncSessionLocal 会话。
    Neo4j 不可调用时跳过图谱清理，Mysql抽取日志仍要删除
    """

    try:
        async with AsyncSessionLocal() as db:
            store = get_graph_store(db)
            try:
                candidates = await store.clear_source_data(user_id, "doc", doc_id)
                await store.sweep_orphan_entities(user_id,candidates,[doc_id])
            except _graph_degradation_errors() as e:
                logger.warning(f"Neo4j不可用，跳过图谱清理：{e}")

            await db.execute(
                delete(GraphDoc).where(
                    GraphDoc.id == doc_id,
                    GraphDoc.user_id == user_id,
                )
            )

            await db.execute(delete(GraphExtractLog).where(GraphExtractLog.note_id == doc_id,GraphExtractLog.user_id == user_id,GraphExtractLog.source_type == "doc"))
            await db.commit()

    except Exception as e:
        logger.error(f"清理知识库文档图谱失败：{e}")


async def cleanup_doc_graph_by_filename(user_id:str,filename:str)->None:
    """根据文件名清理知识库文档图谱"""
    try:
        async with AsyncSessionLocal() as db:
            doc = (await db.execute(select(GraphDoc).where(GraphDoc.filename == filename,GraphDoc.user_id == user_id))).scalar_one_or_none()
            if doc:
                await cleanup_doc_graph(user_id,doc.id)

    except Exception as e:
        logger.error(f"根据文件名清理知识库文档图谱失败：{e}")


async def clean_all_docs_graph(user_id:str)->None:
    """清理用户所有知识库文档图谱"""

    try:
        async with AsyncSessionLocal() as db:
            store = get_graph_store(db)
            try:
                await store.clear_all_docs(user_id)
            except _graph_degradation_errors() as e:
                logger.warning(f"Neo4j不可用，跳过图谱清理：{e}")

            await db.execute(delete(GraphDoc).where(GraphDoc.user_id == user_id))
            await db.execute(delete(GraphExtractLog).where(GraphExtractLog.user_id == user_id,GraphExtractLog.source_type == "doc"))
            await db.commit()
    except Exception as e:
        logger.error(f"清理用户所有知识库文档图谱失败：{e}")

