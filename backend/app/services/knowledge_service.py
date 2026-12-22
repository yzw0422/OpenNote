import asyncio
import io
import json
import tempfile
import zipfile

import magic
import base64
import os
import time
from collections.abc import AsyncGenerator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from queue import Empty as QueueEmpty

from app.core.logger_handler import logger
from app.rag.sse_models import SliceResult, SSEEvent
from app.rag.task_queue import TaskQueue
from app.rag.vector_store import VectorStoreService
from app.utils.file_handler import get_file_md5_hex_sync
from fastapi import UploadFile, HTTPException

ALLOWED_EXTENSIONS = {'.pdf', '.txt', '.md', '.pptx', '.docx'}
OOXML_REQUIRED_PARTS = {
    '.docx': {'[Content_Types].xml', 'word/document.xml'},
    '.pptx': {'[Content_Types].xml', 'ppt/presentation.xml'},
}
MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_FOLDER_SIZE = 200 * 1024 * 1024
_MIME_DETECTOR = magic.Magic(mime=True)


def _detect_mime(content: bytes) -> str:
    return _MIME_DETECTOR.from_buffer(content)


def _remove_temp_file(path: str) -> None:
    """尽力清理临时文件；Windows 上解析库可能短暂持有句柄。"""
    for delay in (0, 0.1, 0.3):
        if delay:
            time.sleep(delay)
        try:
            os.unlink(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            continue
    logger.warning(f"临时文件暂时无法删除，后续由系统清理: {path}")


def _is_valid_ooxml(content: bytes, extension: str) -> bool:
    """校验 OOXML 容器结构，避免仅凭扩展名放行任意 ZIP/二进制文件。"""
    required_parts = OOXML_REQUIRED_PARTS.get(extension)
    if not required_parts:
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return required_parts.issubset(archive.namelist())
    except (zipfile.BadZipFile, OSError):
        return False


def _is_supported_file(content: bytes, filename: str) -> tuple[bool, str, str]:
    """同时校验扩展名与实际内容；返回（是否合法、MIME、扩展名）。"""
    file_type = _detect_mime(content)
    file_extension = os.path.splitext(filename)[1].lower()

    if file_extension not in ALLOWED_EXTENSIONS:
        return False, file_type, file_extension
    if file_extension == '.pdf':
        return file_type == 'application/pdf', file_type, file_extension
    if file_extension in {'.txt', '.md'}:
        return file_type.startswith('text/'), file_type, file_extension
    return _is_valid_ooxml(content, file_extension), file_type, file_extension

@dataclass
class ProcessingState:
    total_files:int=0
    total_valid:int=0
    slice_count:int=0
    written_count:int=0
    success_count:int=0
    failed_count:int=0
    slice_success_count:int=0

    def current_progress(self)->int:
        if self.total_valid==0:
            return 0
        slice_progress = (self.slice_count/self.total_valid)*60
        write_progress = (self.written_count/self.total_valid)*40
        return min(99, int(slice_progress+write_progress))

def _sync_slice_file(
        file_content:bytes,
        filename:str,
        file_index:int,
        user_id:str,
        queue:TaskQueue,
):
    """在 ThreadPoolExecutor 中同步处理文件切片"""
    try:
        with tempfile.NamedTemporaryFile(delete=False,suffix=os.path.splitext(filename)[1]) as f:
            f.write(file_content)
            f_path = f.name

        try:
            # 在加载文档之前计算MD5,因为多模态PDF加载器需要 MD5 来确定图片的存储路径
            md5_hex = get_file_md5_hex_sync(f_path)
            store = VectorStoreService()
            documents = store.get_file_document_sync(f_path,md5=md5_hex,user_id=user_id)
            if not documents:
                queue.put(SliceResult.error_result(file_index=file_index,filename=filename,error="文件加载失败"))
                return
            split_docs = store.split_documents_sync(documents)
            if not split_docs:
                queue.put(SliceResult.error_result(file_index=file_index,filename=filename,error="文档切片结果为空"))
                return
            for doc in split_docs:
                doc.metadata['user_id'] = user_id
                doc.metadata['original_filename'] = filename
                doc.metadata['md5'] = md5_hex

            queue.put(SliceResult.success_result(file_index=file_index,filename=filename,documents=split_docs,md5=md5_hex))
        finally:
            if os.path.exists(f_path):
                _remove_temp_file(f_path)
    except Exception as e:
        logger.error(f"文件切片失败: {e}")
        queue.put(SliceResult.error_result(file_index=file_index,filename=filename,error=str(e)))

class KnowledgeService:
    """知识库管理服务"""
    async def handle_add_vector_single(self,file:UploadFile,user_id:str):
        """处理单个文件的向量添加"""
        filenames = await self.handle_add_vector_multiple([file], user_id)
        if not filenames:
            raise HTTPException(status_code=400, detail="文件处理失败")
        return filenames[0]

    async def handle_add_vector_multiple(self,files:list[UploadFile],user_id:str)->list[str]:
        """处理多个文件的向量添加，复用流式上传管线并汇总结果。"""
        completed: list[str] = []
        errors: list[str] = []
        async for event in self.handle_add_vector_multiple_stream(files, user_id):
            payload = next(
                (json.loads(line[6:]) for line in event.splitlines() if line.startswith('data: ')),
                None,
            )
            if not payload:
                continue
            if payload.get('event_type') == 'completed':
                completed.append(payload.get('filename') or '')
            elif payload.get('event_type') == 'error':
                filename = payload.get('filename') or '文件'
                errors.append(f"{filename}: {payload.get('error_message') or payload.get('message')}")

        if errors:
            raise HTTPException(status_code=400, detail="；".join(errors))
        return [filename for filename in completed if filename]

    def _yield_start_event(self,total_files:int)->str:
        """SSE 事件：开始处理，通知前端文件总数"""
        return SSEEvent(
            event_type="start",
            total_files=total_files,
            message="开始处理文件...",
            progress=0
        ).to_sse()

    def _yield_size_error_event(self)->str:
        """SSE 事件：文件大小错误，通知前端"""
        max_mb = MAX_FOLDER_SIZE // (1024 * 1024)
        message = f"文件总大小不能超过{max_mb}MB"
        return SSEEvent(
            event_type="error",
            message=message,
            error_message=message
        ).to_sse()

    def _yield_single_file_size_error_event(
            self, current_index: int, total_files: int, filename: str, failed_count: int
    ) -> str:
        """SSE 事件：单个文件超过大小限制，通知前端。"""
        max_mb = MAX_FILE_SIZE // (1024 * 1024)
        message = f"文件{filename}大小不能超过{max_mb}MB"
        return SSEEvent(
            event_type='error',
            file_index=current_index,
            total_files=total_files,
            filename=filename,
            step='validation',
            message=message,
            error_message=message,
            progress=int(current_index / total_files * 100) if total_files else 0,
            failed_count=failed_count,
        ).to_sse()

    def _yield_validation_error_event(self,current_index:int,total_files:int,filename:str,
                                      file_type:str,file_extension:str,failed_count:int
                                      )->str:
        """SSE 事件：单个文件类型错误，通知前端"""
        return SSEEvent(
            event_type='error',file_index=current_index,total_files=total_files,
            filename=filename,step='validation',message=f"文件{filename}类型不支持",
            error_message=f'文件类型：{file_type}，文件扩展名为：{file_extension}',
            progress=int(current_index/total_files*100) if total_files else 0,
            failed_count=failed_count,
        ).to_sse()
    def _yield_slicing_completed_event(self,result:SliceResult,state:ProcessingState)->str:
        """SSE 事件：单个文件多线程切片完成，准备写入向量库"""
        return SSEEvent(
            event_type='slicing_completed', file_index=result.file_index,
            total_files=state.total_files,filename=result.filename,
            chunk_count=result.chunk_count,step='slicing',
            message=f"文件{result.filename}切片完成，共{result.chunk_count}个chunk",
            progress=state.current_progress(),success_count=state.success_count,
            failed_count=state.failed_count,slice_success_count=state.slice_success_count
        ).to_sse()
    def _yield_writing_event(self,result:SliceResult,state:ProcessingState)->str:
        """SSE 事件：开始将切片的结果写入向量数据库"""
        return SSEEvent(
            event_type='writing',file_index=result.file_index,
            total_files=state.total_files,filename=result.filename,
            step = "writing",message=f"文件{result.filename}写入向量数据库...",
            progress=state.current_progress(),failed_count=state.failed_count,
            success_count=state.success_count,slice_success_count=state.slice_success_count
        ).to_sse()
    def _yield_completed_event(
            self, result: SliceResult, state: ProcessingState, message: str | None = None
    ) -> str:
        """SSE 事件：单个文件全部处理完成（切片+写入）"""
        return SSEEvent(
            event_type='completed',file_index=result.file_index,
            total_files=state.total_files,filename=result.filename,
            step = "completed",message=message or f"文件{result.filename}处理完成",
            progress=state.current_progress(),failed_count=state.failed_count,
            success_count=state.success_count,slice_success_count=state.slice_success_count
        ).to_sse()

    def _yield_write_error_event(self,result:SliceResult,state:ProcessingState,error:str)->str:
        """SSE 事件：单个文件写入向量数据库失败"""
        return SSEEvent(
            event_type='error',file_index=result.file_index,
            total_files=state.total_files,filename=result.filename,
            step = "writing",message=f"文件{result.filename}写入向量数据库失败",
            error_message=error,
            progress=state.current_progress(),failed_count=state.failed_count,
            success_count=state.success_count,slice_success_count=state.slice_success_count
        ).to_sse()

    def _yield_slice_error_event(self,result:SliceResult,state:ProcessingState)->str:
        """SSE 事件：单个文件切片失败"""
        return SSEEvent(
            event_type='error',file_index=result.file_index,
            total_files=state.total_files,filename=result.filename,
            step = "slicing",message=f"文件{result.filename}切片失败",
            error_message=result.error,
            progress=state.current_progress(),failed_count=state.failed_count,
            success_count=state.success_count,slice_success_count=state.slice_success_count
        ).to_sse()

    def _yield_finish_event(self,start_time:float,total_files:int,success_count:int,failed_count:int)->str:
        """SSE 事件：所有文件处理完成"""
        total_time = round(time.time()-start_time,2)
        return SSEEvent(
            event_type='finish',
            total_files=total_files,
            success_count=success_count,
            failed_count=failed_count,
            message=f"所有文件处理完成，耗时{total_time}秒",
            progress=100
        ).to_sse()
    async def _validate_and_read_files(self,files:list[UploadFile])->tuple[list[dict],list[str],int]:
        """
        阶段1：读取文件内容并验证总大小
        阶段2：逐一验证文件大小、扩展名与真实内容类型
        返回 （有效文件列表，SSE错误事件列表，总文件数）
        """
        total_files = len(files)
        total_size = 0
        file_content = []
        error_events: list[str] = []
        failed_count = 0

        for current_index, file in enumerate(files):
            declared_size = getattr(file, 'size', None)
            total_size += declared_size or 0
            if declared_size is not None and declared_size > MAX_FILE_SIZE:
                failed_count += 1
                error_events.append(
                    self._yield_single_file_size_error_event(
                        current_index, total_files, file.filename, failed_count
                    )
                )
                await file.seek(0)
                continue

            content = await file.read()
            if declared_size is None:
                total_size += len(content)
            if len(content) > MAX_FILE_SIZE:
                failed_count += 1
                error_events.append(
                    self._yield_single_file_size_error_event(
                        current_index, total_files, file.filename, failed_count
                    )
                )
            else:
                file_content.append({
                    'file': file,
                    'content': content,
                    'file_index': current_index,
                })
            await file.seek(0)

        if total_size > MAX_FOLDER_SIZE:
            logger.error(f"文件总大小{total_size}超过最大允许{MAX_FOLDER_SIZE}")
            return [], [self._yield_size_error_event()], total_files

        valid_files = []

        for file_info in file_content:
            file = file_info['file']
            content = file_info['content']
            current_index = file_info['file_index']
            supported, file_type, file_extension = _is_supported_file(content, file.filename)
            if not supported:
                failed_count += 1
                error_events.append(self._yield_validation_error_event(current_index,total_files,file.filename,file_type,file_extension,failed_count))
                logger.warning(f"文件{file.filename}类型{file_type}扩展名{file_extension}校验失败，跳过")
            else:
                valid_files.append({
                    'content':content,
                    'filename':file.filename,
                    'file_index':current_index,
                })
                logger.debug(f"文件{file.filename}类型{file_type}扩展名{file_extension}验证通过")
        return valid_files,error_events,total_files

    def _start_slicing(self,
            valid_files:list[dict],user_id:str)->tuple[TaskQueue,ThreadPoolExecutor,list]:
        """启动多线程切片，返回（队列，执行器，future列表）"""
        queue=TaskQueue(maxsize=10)
        queue.set_total_count(len(valid_files))

        slice_tasks=[
            (info['content'],info['filename'],info['file_index'],user_id,queue)
            for info in valid_files
        ]

        max_worker = min(len(slice_tasks),max(1,os.cpu_count() or 1))
        logger.info(f"启动{max_worker}个线程进行切片")
        executor = ThreadPoolExecutor(max_workers=max_worker)
        futures = []

        def queue_unexpected_failure(
                completed, filename: str, file_index: int, target: TaskQueue
        ) -> None:
            error = completed.exception()
            if error is not None:
                target.put(
                    SliceResult.error_result(
                        file_index=file_index,
                        filename=filename,
                        error=str(error),
                    )
                )

        for file_content, filename, file_index, current_user_id, task_queue in slice_tasks:
            future = executor.submit(
                _sync_slice_file,
                file_content,
                filename,
                file_index,
                current_user_id,
                task_queue,
            )
            future.add_done_callback(
                lambda completed, name=filename, index=file_index, target=task_queue: (
                    queue_unexpected_failure(completed, name, index, target)
                )
            )
            futures.append(future)
        return queue,executor,futures

    async def _process_slice_results(
            self,
            queue:TaskQueue,
            valid_count:int,
            store:VectorStoreService,
            state:ProcessingState,user_id:str,
    )->AsyncGenerator[str,None]:
        """消费切片队列-> 写入向量库 -> yield SSE进度事件"""
        while state.written_count< valid_count:
            try:
                # 阻塞式队列在协程里会饿死事件循环：改为线程内等待（每次至多0.1s）
                result = await asyncio.to_thread(queue.get,True,0.1)
            except QueueEmpty:
                continue

            state.slice_count += 1
            try:
                if result.success:
                    state.slice_success_count += 1
                    yield self._yield_slicing_completed_event(result, state)

                    if await store.check_md5_hex(result.md5, user_id):
                        state.success_count += 1
                        state.written_count += 1
                        yield self._yield_completed_event(
                            result,
                            state,
                            message=f"文件{result.filename}已存在，跳过重复入库",
                        )
                        logger.info(f"文件{result.filename}已存在，跳过重复入库")
                        continue

                    yield self._yield_writing_event(result, state)
                    await store.save_md5_hex(
                        result.md5, result.filename, result.filename, user_id
                    )

                    # 知识库文档入图谱：入库成功后入队构建任务（携带预切切片，保留页码/图片元数据）
                    # 懒加载避免循环依赖；失败不影响上传主流程
                    try:
                        from app.graph.services.graph_service import maybe_schedule_doc_extraction
                        full_text = "\n".join(d.page_content for d in result.documents)
                        graph_chunk = [
                            {
                                "chunk_index": i,
                                'text': d.page_content,
                                "page": d.metadata.get("page"),
                                "image_paths": d.metadata.get("image_paths") or [],
                            }
                            for i, d in enumerate(result.documents)
                        ]
                        # 完成事件发出前必须先登记 graph_docs；否则前端收到 finish
                        # 立即刷新列表时，文档注册任务可能还没执行，列表会暂时缺项。
                        await maybe_schedule_doc_extraction(
                            user_id,
                            result.md5,
                            result.filename,
                            full_text,
                            graph_chunk,
                        )
                    except Exception as e:
                        logger.info(f"触发文档图谱抽取失败 filename={result.filename}:{e}")

                    state.success_count += 1
                    state.written_count += 1
                    yield self._yield_completed_event(result, state)
                    logger.info(f"文件{result.filename}写入完成")
                else:
                    state.failed_count += 1
                    state.written_count += 1
                    logger.error(f"切片文件{result.filename}失败：{result.error}")
                    yield self._yield_slice_error_event(result, state)
            except Exception as e:
                state.written_count += 1
                state.failed_count += 1
                logger.error(f"处理文件{result.filename}时出错：{e}")
                yield self._yield_write_error_event(result, state, str(e))
            finally:
                queue.task_done()
    async def handle_add_vector_multiple_stream(
            self,
            files:list[UploadFile],
            user_id:str,
    )->AsyncGenerator[str,None]:
        """处理多个文件上传并返回流式进度（多线程切片+单线程串行写入）"""
        total_files = len(files)
        logger.info(f"开始处理文件上传，文件数量：{total_files}，用户id:{user_id}")
        start_time = time.time()

        yield self._yield_start_event(total_files)
        #文件检验
        valid_files,error_events,_ = await self._validate_and_read_files(files)
        for event in error_events:
            yield event

        if not valid_files:
            logger.info(f"无有效文件可处理")
            yield self._yield_finish_event(
                start_time, total_files, success_count=0, failed_count=total_files
            )
            return

        state = ProcessingState(
            total_files=total_files,
            total_valid=len(valid_files),
        )

        #多线程切片
        queue,executor,_ = self._start_slicing(valid_files,user_id)

        #串行消费+写入
        store = VectorStoreService()
        try:
            async for sse in self._process_slice_results(queue,len(valid_files),store,state,user_id):
                yield sse
        finally:
            # shutdown(wait=true)会阻塞事件循环线程，切片任务在此处必已全部完成，移到线程等待
            await asyncio.to_thread(executor.shutdown,True)

        failed_count = (total_files - len(valid_files)) + state.failed_count
        yield self._yield_finish_event(start_time,total_files,state.success_count,failed_count)

    async def clean_user_upload(self,user_id:str)->None:
        """处理删除用户上传的所有向量逻辑"""
        store = VectorStoreService()
        await store.delete_user_documents(user_id)

    async def handle_clear_user_md5(self,user_id:str,delete_documents:bool=True)->None:
        store = VectorStoreService()
        success=await store.delete_user_md5(user_id,delete_documents)
        if success:
            logger.info(f"已删除用户{user_id}的MD5记录")
        else:
            logger.warning(f"删除用户{user_id}的MD5记录失败")
        return success
    async def handle_get_all_md5_records(self,user_id:str):
        store = VectorStoreService()
        return await store.get_all_md5_records(user_id)
    async def handle_get_md5_info(self,user_id:str,md5_value:str):
        store = VectorStoreService()
        return await store.get_md5_info(user_id,md5_value)
    async def handle_delete_single_md5(self,user_id:str,md5_value:str,delete_documents:bool=True)->bool:
        store = VectorStoreService()
        success=await store.delete_single_md5(user_id,md5_value,delete_documents)
        if success:
            logger.info(f"删除用户{user_id}的md5记录:{md5_value}")
        else:
            logger.warning(f"删除用户{user_id}的MD5记录：{md5_value}")
        return success
    async def handle_delete_by_filename(self,user_id:str,filename:str,delete_documents:bool=True)->bool:
        store = VectorStoreService()
        success=await store.delete_by_filename(user_id,filename,delete_documents)
        if success:
            logger.info(f"删除用户{user_id}的文件：{filename}")
        else:
            logger.warning(f"删除用户{user_id}的文件失败：{filename}")
        return success
    async def handle_get_document_detail(self,user_id:str,filename:str)->dict:
        store = VectorStoreService()
        documents = await store.get_document_detail(user_id,filename)
        if not documents:
            raise HTTPException(404,detail=f"用户{user_id}的知识库文档中未找到文件{filename}")
        logger.info(f"获取用户{user_id}的知识库文档，共{len(documents)}个文件")
        return documents

    async def handle_get_user_knowledge(self,user_id:str)->list:
        store = VectorStoreService()
        documents = await store.get_user_documents(user_id)
        logger.info(f"获取用户{user_id}的知识库文档，共{len(documents)}个文件")
        return documents

    async def handle_get_document_chunks(self,user_id:str,filename:str)->dict:
        store = VectorStoreService()
        chunks = await store.get_document_chunks(user_id,filename)
        if chunks['total_chunks']==0:
            raise HTTPException(404,detail=f"文档{filename}不存在或者没有切片")
        logger.info(f"获取文档{filename}的切片，共{chunks['total_chunks']}个切片")
        return chunks

    async def handle_get_batch_images(self,user_id:str,md5:str)->dict:
        """一次性读取某个文档的所有提取图片，以base64 data url格式返回
        这样前端可以一次请求拿到所有图片，然后根据chunk中的image_path 按需渲染，
        避免了每个图片单独发HTTP请求，提高了渲染效率。
        """
        from app.utils.path_tool import get_data_path
        image_dir = os.path.join(get_data_path(),'extracted_images',user_id,md5)
        if not os.path.exists(image_dir):
            logger.warning(f"图片目录不存在:{image_dir}")
            return {"md5":md5,"images":{}}

        images={}
        try:
            for filename in sorted(os.listdir(image_dir)):
                filepath = os.path.join(image_dir,filename)
                if not os.path.isfile(filepath):
                    continue
                _,ext = os.path.splitext(filepath)
                mime_map = {
                    ".png":"image/png",
                    ".jpg":"image/jpeg",
                    ".jpeg":"image/jpeg",
                    ".tiff":"image/tiff",
                    ".tif":"image/tiff",
                    ".bmp":"image/bmp",
                    ".gif":"image/gif",
                    ".webp":"image/webp",
                }
                mime=mime_map.get(ext.lower(),"application/octet-stream")
                with open(filepath,"rb") as f:
                    bs4 = base64.b64encode(f.read()).decode("utf-8")
                images[filename]=f"data:{mime};base64,{bs4}"
        except Exception as e:
            logger.error(f"读取图片目录{image_dir}失败：{e}")
            raise HTTPException(500,detail=f"读取图片目录{image_dir}失败：{e}")
        logger.info(f"获取图片目录{image_dir}的图片，共{len(images)}个图片")
        return {"md5":md5,"images":images}

def get_knowledge_service()->KnowledgeService:
    """获取知识服务实例"""
    return KnowledgeService()

