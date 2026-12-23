"""
知识库文档服务（文档列表/详情/切片/MD5/上传管线）。

- chunk/向量统一存Neo4j (:Chunk) 节点，由图谱构建worker写入
- 本服务保留：文档列表/详情/切片查询 （读Neo4j节点）、MD5记录（上传去重）、文档删除联动
- 文档加载与切片（DocumentProcessor）保留；上传管线用它产出的任务负载

"""
import asyncio
import threading

from langchain_core.documents import Document

from app.core.logger_handler import logger
from app.utils.image_extractor import delete_image_directory,delete_user_all_images


from app.rag.document_handler import DocumentProcessor

from app.rag.md5_manager import MD5Store


def _document_processing_status(
        chunk_count: int,
        task_status: str | None,
        task_error: str | None,
) -> tuple[str, str | None]:
    """把后台抽取任务状态转换成知识库文档的稳定状态。"""
    if chunk_count > 0:
        return "completed", None
    if task_status == "failed":
        return "failed", task_error or "文档解析失败"
    if task_status == "completed":
        # 任务已结束却没有可检索分块，不能继续显示为“解析中”。
        return "failed", task_error or "文档解析任务已结束，但未生成可检索分块"
    if task_status == "running":
        return "processing", None
    return "pending", None


class VectorStoreService:
    """知识库文档服务（单例，线程安全初始化）"""
    _instance = None
    _initialized = False
    _init_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    def __init__(self):
        if VectorStoreService._initialized:
            return
        with VectorStoreService._init_lock:
            if VectorStoreService._initialized:
                return
            self.md5_store = MD5Store()
            self.document_processor = DocumentProcessor(self.md5_store)
            VectorStoreService._initialized = True
    @staticmethod
    def _neo4j_driver():
        # 独立访问点：测试可替换
        from app.graph.storage.neo4j_client import get_neo4j_driver
        return get_neo4j_driver()

    @classmethod
    async def _query_noe4j(cls,query:str,params:dict|None=None):
        """执行neo4j 查询并取回 records(本服务读文档数据的统一入口)"""
        driver = cls._neo4j_driver()
        result = await driver.execute_query(query, params or {})
        return list(result.records)
    @staticmethod
    def _chunk_image_urls(md5:str,image_paths)->list[str]:
        """chunk 图片相对路径 -> 前端可访问的 /knowledge/image URL 列表。"""
        if isinstance(image_paths,list) and image_paths:
            return [f"/knowledge/image/{md5}/{path}" for path in image_paths]
        return []

    async def get_user_documents(self,user_id:str=None):
        """获取用户的知识库文档列表
        graph_doc 在上传入队时即登记，时文档存在性的即时准则——新上传的文档无需等待
        图谱抽取完成即可出现在列表中；chunk 数与预览来自Neo4j,抽取未完成时为0.
        created_at 优先取注册行的真实上传时间。
        """
        #1. MySQL 注册行（上传即写入）
        registered:dict[str,dict]={}
        try:
            from sqlalchemy import select
            from app.db.db_config import AsyncSessionLocal
            from app.models.graph import GraphBuildTask, GraphDoc

            async  with AsyncSessionLocal() as db:
                stmt = select(GraphDoc.id,GraphDoc.filename,GraphDoc.created_at)
                if user_id:
                    stmt = stmt.where(GraphDoc.user_id == user_id)
                rows = (await db.execute(stmt.order_by(GraphDoc.created_at))).all()
                task_stmt = select(
                    GraphBuildTask.source_id,
                    GraphBuildTask.status,
                    GraphBuildTask.error_message,
                ).where(GraphBuildTask.source_type == "doc")
                if user_id:
                    task_stmt = task_stmt.where(GraphBuildTask.user_id == user_id)
                task_rows = (await db.execute(task_stmt)).all()
            tasks = {
                source_id: {"status": status, "error": error}
                for source_id, status, error in task_rows
            }
            for rid,filename,created_at in rows:
                task = tasks.get(rid, {})
                registered[rid] = {
                    "filename":filename,
                    "created_at":created_at,
                    "task_status":task.get("status"),
                    "task_error":task.get("error"),
                }
        except Exception as e:
            logger.error(f"知识库读取注册行失败：{e}")


        # 2.Neo4j Doc/Chunk 聚合（抽取完成后才有；）
        try:
            records = await self._query_noe4j(
                "MATCH (d:Doc) where $uid is NULL or d.user_id = $uid "
                "OPTIONAL MATCH (c:Chunk {kind:'doc'}) "
                "WHERE c.source_id = d.id and c.user_id = d.user_id "
                "WITH d,count(c) as chunk_count,head(collect(c.text)) as first_text "
                "RETURN d.id as id,d.filename as filename,d.user_id as user_id,chunk_count,first_text",
                {"uid":user_id}
            )
        except Exception as e:
            logger.error(f"知识库读取用户文档列表失败：{e}")
            records = []

        preview_length = 100

        def _entry(
                doc_id:str,
                filename:str,
                user,
                chunk_count:int,
                preview:str,
                created_at,
                status:str,
                error_message:str|None,
        )->dict:
            if hasattr(created_at, "isoformat"):
                created_at = created_at.isoformat()
            return {
                "id":doc_id,
                "filename":filename,
                "original_filename":filename,
                "user_id":user_id,
                "chunk_count":chunk_count,
                "preview":(preview or "")[:preview_length]+("..." if len(preview or "") > preview_length else ""),
                "created_at":created_at,
                "status":status,
                "error_message":error_message,
            }
        docs_info:list[dict]=[]
        seen_ids:set[str]=set()

        for row in records:
            doc_id = row.get("id")
            seen_ids.add(doc_id)
            reg = registered.get(doc_id,{})
            chunk_count = int(row.get("chunk_count") or 0)
            status, error_message = _document_processing_status(
                chunk_count,
                reg.get("task_status"),
                reg.get("task_error"),
            )
            docs_info.append(_entry(
                doc_id,reg.get("filename") or row.get("filename") or "unknown",
                row.get("user_id"),chunk_count,
                row.get("first_text") or "",reg.get("created_at"),
                status,error_message))
        #注册了但尚未抽取完成的文档（Neo4j 还没有 Doc 节点）
        for rid,meta in registered.items():
            if rid in seen_ids:
                continue
            status, error_message = _document_processing_status(
                0,
                meta.get("task_status"),
                meta.get("task_error"),
            )
            docs_info.append(_entry(
                rid,meta['filename'],user_id,0,"",meta['created_at'],
                status,error_message,
            ))
        docs_info.sort(key=lambda  d:(d['created_at'] is not None,d['created_at'] or ""))
        logger.info(f"知识库获取用户{user_id}的知识库文档，共{len(docs_info)}个文件")
        return docs_info
    async def get_document_detail(self,user_id:str,filename:str):
        """获取文档详情：完整内容、图片列表与切片明细（Neo4j）"""
        try:
            records = await self._query_noe4j(
                "MATCH (d:Doc) where d.user_id = $uid and d.filename = $filename "
                "OPTIONAL MATCH (c:Chunk {kind:'doc'}) "
                "WHERE c.source_id =d.id and c.user_id =d.user_id "
                "RETURN d,c ORDER BY c.chunk_index",
                {"uid":user_id,"filename":filename}
            )
        except Exception as e:
            logger.error(f"知识库读取文档详情失败：{e}")
            raise
        if not records:
            return None
        doc_node = records[0]['d']
        doc_md5 = doc_node['id']
        chunks=[]
        all_images:set[str]=set()
        full_context:list[str]=[]
        for index,row in enumerate(records):
            chunk = row['c']
            if chunk is None:
                continue
            text = chunk.get('text') or ""
            full_context.append(text)
            chunk_images = self._chunk_image_urls(doc_md5,chunk.get('image_paths'))
            all_images.update(chunk_images)
            chunks.append({
                "chunk_id":chunk.get('id'),
                "index":index,
                "content_type":text,
                "page":chunk.get('page'),
                "images":chunk_images,
            })
        return {
            "id":doc_md5,
            "filename":filename,
            "user_id":user_id,
            "chunk_count":len(chunks),
            "context":"".join(full_context),
            "images":sorted(all_images),
            "md5":doc_md5,
            "created_at":None,
            "chunks":chunks,
        }
    async def get_document_chunks(self,user_id:str,filename:str):
        """获取文档的所有切片信息"""
        try:
            records = await self._query_noe4j(
                "MATCH (d:Doc) where d.user_id = $uid "
                "OPTIONAL MATCH (c:Chunk {kind:'doc'}) "
                "WHERE c.source_id =d.id and c.user_id =d.user_id "
                "RETURN d,c ORDER BY d.chunk_index",
                {"uid":user_id,"filename":filename}
            )
        except Exception as e:
            logger.error(f"知识库读取文档切片失败：{e}")
            raise

        chunks = []
        for index,row in enumerate(records):
            chunk = row['c']
            if chunk is None:
                continue
            text = chunk.get('text') or ""
            md5 = row['d']['id']
            chunks.append(
                {
                    "chunk_id":chunk.get('id'),
                    "index":index,
                    "content":text,
                    "metadata":{"md5":md5,"page":chunk.get('page'),"user_id":user_id},
                    "images":self._chunk_image_urls(md5,chunk.get('image_paths'))
                }
            )
        return {"filename":filename,"total_chunks":len(chunks),"chunks":chunks}
    async def delete_user_documents(self,user_id:str):
        """删除指定用户的所有文档"""
        try:
            await self.delete_user_md5(user_id)
        except Exception as e:
            logger.error(f"知识库删除用户{user_id}的知识库文档失败，原因：{e}")
            raise
    async def delete_user_md5(self,user_id:str,delete_document:bool=True):
        """删除指定用户的MD5记录（delete_document:是否联动清理Neo4j文档图谱）"""
        try:
            await self.md5_store.delete_user_md5(user_id)
            if delete_document:
                logger.info(f"知识库删除用户{user_id}的知识库文档，联动清理Neo4j文档图谱")
                #同步清理该用户在磁盘上存储的所有PDF提取图片
                delete_user_all_images(user_id)
                #图谱联动：清空该用户的文档节点/Chunk/关联/抽取日志
                try:
                    from app.graph.services.graph_service import clean_all_docs_graph
                    await clean_all_docs_graph(user_id)
                except Exception as e:
                    logger.error(f"知识库删除用户{user_id}的知识库文档失败，原因：{e}")
            return True
        except Exception as e:
            logger.error(f"知识库删除用户{user_id}的知识库文档失败，原因：{e}")
            raise
    async def delete_by_filename(self,user_id:str,filename:str,delete_document:bool=True):
        """通过文件名删除MD5记录及其对应的知识库内容（Neo4j 图谱联动）"""
        try:
            md5_to_delete = await self.md5_store.delete_by_filename(user_id, filename)
            if md5_to_delete is None:
                logger.info(f"知识库删除文件{filename}的知识库文档失败，文件不存在")
                #兜底：MD5缺失时仍然按照文件名清除知识库文档
                if delete_document:
                    try:
                        from app.graph.services.graph_service import cleanup_doc_graph_by_filename
                        await cleanup_doc_graph_by_filename(user_id, filename)
                    except Exception as e:
                        logger.error(f"知识库删除文件{filename}的知识库文档失败，原因：{e}")
                return False
            logger.info(f"知识库删除文件{filename}的知识库文档成功")

            if delete_document:
                #删除文档对应的PDF提取图片目录
                delete_image_directory(user_id, md5_to_delete)
                #图谱联动
                try:
                    from app.graph.services.graph_service import cleanup_doc_graph
                    await cleanup_doc_graph(user_id, md5_to_delete)
                except Exception as e:
                    logger.error(f"知识库删除文件{filename}的知识库文档失败，原因：{e}")

            return True
        except Exception as e:
            logger.error(f"知识库删除文件{filename}的知识库文档失败，原因：{e}")
            return False
    async def delete_single_md5(self,user_id:str,md5_to_delete:str,delete_documents:bool=True):
        """删除单个MD5记录及其对应的知识库内容（Neo4j 图谱联动）"""
        try:
            success = await self.md5_store.delete_single_md5(user_id, md5_to_delete)
            if not success:
                logger.info(f"知识库删除MD5记录{md5_to_delete}的知识库文档失败，记录不存在")
                #兜底：MD5缺失时仍然按照MD5清除知识库文档
                if delete_documents:
                    try:
                        from app.graph.services.graph_service import cleanup_doc_graph
                        await cleanup_doc_graph(user_id, md5_to_delete)
                    except Exception as e:
                        logger.error(f"知识库删除MD5记录{md5_to_delete}的知识库文档失败，原因：{e}")
                return False
            logger.info(f"知识库删除MD5记录{md5_to_delete}的知识库文档成功")
            if delete_documents:
                #删除文档对应的PDF提取图片目录
                delete_image_directory(user_id, md5_to_delete)
                #图谱联动
                try:
                    from app.graph.services.graph_service import cleanup_doc_graph
                    await cleanup_doc_graph(user_id, md5_to_delete)
                except Exception as e:
                    logger.error(f"知识库删除MD5记录{md5_to_delete}的知识库文档失败，原因：{e}")
            return True
        except Exception as e:
            logger.error(f"知识库删除MD5记录{md5_to_delete}的知识库文档失败，原因：{e}")
            return False

    async def check_md5_hex(self, md5_for_check: str, user_id: str = None) -> bool:
        return await self.md5_store.check_md5(md5_for_check, user_id)

    async def save_md5_hex(self, md5_hex: str, filename: str = None, original_filename: str = None,
                           user_id: str = None):
        await self.md5_store.save_md5_hex(md5_hex, filename, original_filename, user_id)

    def save_md5_hex_sync(self, md5_hex: str, filename: str = None, original_filename: str = None, user_id: str = None):
        self.md5_store.save_md5_hex_sync(md5_hex, filename, original_filename, user_id)

    async def get_md5_info(self, user_id: str, md5_value: str):
        """获取MD5对应的文档信息，不存在返回None。"""
        try:
            return await self.md5_store.get_md5_info(user_id, md5_value)
        except Exception as e:
            logger.error(f"【知识库】获取MD5信息 {md5_value} 时出错: {e}")
            return None

    async def get_all_md5_records(self, user_id: str):
        """获取用户的所有MD5记录。"""
        try:
            records = await self.md5_store.get_all_md5_records(user_id)
            logger.info(f"【知识库】获取用户 {user_id} 的MD5记录，共 {len(records)} 条")
            return records
        except Exception as e:
            logger.error(f"【知识库】获取用户 {user_id} 的MD5记录时出错: {e}")
            return []

    # ---- 文档加载与切片（上传管线） ----
    async def get_file_document(self, read_path: str, md5: str = None, user_id: str = None) -> list[Document]:
        return await self.document_processor.get_file_document(read_path, md5, user_id)

    def get_file_document_sync(self, read_path: str, md5: str = None, user_id: str = None) -> list[Document]:
        return self.document_processor.get_file_document_sync(read_path, md5, user_id)

    def split_documents_sync(self, documents: list[Document]) -> list[Document]:
        return self.document_processor.split_documents_sync(documents)

if __name__ == '__main__':
    async def main():
        store = VectorStoreService()
        docs = await store.get_user_documents()
        logger.debug(f"知识库文档数量: {len(docs)}")

    asyncio.run(main())
