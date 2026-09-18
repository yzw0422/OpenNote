"""文档处理器：多格式加载 + 切片（多模态 PDF 保留页码/图片元数据）。

上传管线入口 get_document：加载 → 切片 → 记录 md5（去重）→ 携带预切切片入队图谱构建
任务（chunk/向量由 worker 落 Neo4j，本模块不再直连向量库）。
"""
import asyncio
import os


import tempfile
from langchain_core.documents import Document

from app.core.logger_handler import logger
from app.rag.text_spliter import AsyncTextSplitter
from app.utils.config import document_config
from app.utils.file_handler import (
    get_file_md5_hex,
    listdir_allowed_type,
    markdown_loader,
    markdown_loader_sync,
    pdf_loader,
    pdf_loader_sync,
    ppt_loader,
    ppt_loader_sync,
    txt_loader,
    txt_loader_sync,
    word_loader,
    word_loader_sync,
)

from app.utils.pdf_multimodel_loader import pdf_multimodel_loader, pdf_multimodel_loader_sync

class DocumentProcessor:
    """
    文档处理器：加载与切片（chunk/向量写入由图谱构建worker 落Neo4j）
    """
    
    def __init__(self,md5_store,embed_model=None):
        self.md5_store = md5_store
        self.splitter = AsyncTextSplitter(
            chunk_size=document_config["chunk_size"],
            chunk_overlap=document_config["chunk_overlap"],
            separators=document_config["separators"],
            embeddings_model=embed_model
        )
        
    async def get_file_document(
        self,
        read_path:str,
        md5:str = None,
        user_id:str = None,
    )->list[Document]:
        """
        异步加载文件并切片，返回文档列表

        Args:
            read_path: 文件路径
            md5: 文件的MD5值（可选）
            user_id: 用户ID（可选）
        """
        if read_path.endswith(".txt"):
            return await txt_loader(read_path)
        elif read_path.endswith(".pdf"):
            # 优先使用多模态加载器（提取图片+视觉描述），仅当提供了md5和user_id时才启用；
            # 这两个参数用于定位图片的存储路径 data/extracted_images/{user_id}/{md5}/
            if md5 and user_id:
                return await pdf_multimodel_loader(read_path, md5, user_id)
            return await pdf_loader(read_path)
        elif read_path.endswith(".pptx"):
            return await ppt_loader(read_path)
        elif read_path.endswith(".docx"):
            return await word_loader(read_path)
        elif read_path.endswith(".md"):
            return await markdown_loader(read_path)
        else:
            return []
        
    def get_file_document_sync(self, read_path: str, md5: str = None, user_id: str = None) -> list[Document]:
        """同步加载文件（用于多线程场景）"""
        if read_path.endswith('.txt'):
            return txt_loader_sync(read_path)
        elif read_path.endswith('.pdf'):
            if md5 and user_id:
                return pdf_multimodel_loader_sync(read_path, md5, user_id)
            return pdf_loader_sync(read_path)
        elif read_path.endswith('.md'):
            return markdown_loader_sync(read_path)
        elif read_path.endswith('.pptx'):
            return ppt_loader_sync(read_path)
        elif read_path.endswith('.docx'):
            return word_loader_sync(read_path)
        else:
            return []
        
    async def split_documents_sync(self,
                             files:list,
                             user_id:str=None,
                             progress_callback=None)->list[Document]:
        """
        处理文档并将其转为向量存入向量数据库
        :param files: 上传的文件列表
        :param user_id: 用户ID，用于标记文档的所有者
        :param progress_callback: 进度回调函数，用于实时返回处理进度
        """
        file_paths = []
        file_names ={}
        
        
        if not files:
            return []
        
        for file in files:
            temp_file_path = await asyncio.to_thread(
                tempfile.NamedTemporaryFile, delete=False, suffix=os.path.splitext(file.filename)[1]
            )
            content = await file.read()
            await asyncio.to_thread(temp_file_path.write, content)
            
            file_paths.append(temp_file_path.name)
            file_names[temp_file_path.name] = file.filename
            
        for idx,file_path in enumerate(file_paths):
            filename = file_names.get(file_path, os.path.basename(file_path))
            
            md5_hex = await get_file_md5_hex(file_path)
            
            if await self.md5_store.check_md5_hex(md5_hex,user_id):
                if progress_callback:
                    await progress_callback(
                        {
                            'step': 'skipping',
                            'filename': filename,
                            'message': f"文件 {filename} 已存在，跳过处理。",
                        }
                    )
                logger.info(f"文件 {filename} 已存在，跳过处理。")
                if files:
                    try:
                        os.unlink(file_path)
                    except Exception as e:
                        pass
                continue
            try:
                if progress_callback:
                    await progress_callback(
                        {
                            'step': 'loading',
                            'filename': filename,
                            'message': f"正在加载文件 {filename} ...",
                        }
                    )
                    logger.info(f"正在加载文件 {filename} ...")
                    
                    #传入MD5和user_id用于多模态PDF加载器提取图片
                    documents = await self.get_file_document(file_path, md5_hex, user_id)
                    if not documents:
                        if progress_callback:
                            await progress_callback(
                                {
                                    'step': 'error',
                                    'filename': filename,
                                    'message': f"文件 {filename} 内容为空。",
                                    "error_message": f"文件 {filename} 内容为空。",
                                }
                            )
                        logger.error(f"文件 {filename} 加载失败或不支持的文件类型。")
                        if files:
                            try:
                                os.unlink(file_path)
                            except Exception as e:
                                pass
                        continue

                    if progress_callback:
                        await progress_callback(
                            {
                                'step': 'splitting',
                                'filename': filename,
                                'message': f"正在切片文件 {filename} ...",
                            }
                        )
                        logger.info(f"正在切片文件 {filename} ...")
                        #记录切分的全文，供知识库文档入图谱抽取使用
                        full_text = "\n".join(d.page_content for d in documents)
                        
                        documents = await self.splitter.split_documents(documents)
                        if not documents:
                            if progress_callback:
                                await progress_callback(
                                    {
                                        'step': 'error',
                                        'filename': filename,
                                        'message': f"文件 {filename} 切片内容为空。",
                                        "error_message": f"文件 {filename} 切片内容为空。",
                                    }
                                )
                            logger.error(f"文件 {filename} 切片内容为空。")
                            if files:
                                try:
                                    os.unlink(file_path)
                                except Exception as e:
                                    pass
                            continue
                    if progress_callback:
                        await progress_callback(
                            {
                                'step': 'completed',
                                'filename': filename,
                                'message': f"正在存储向量{filename} ...",
                                "chunk_count": len(documents),
                            }
                        )
                        logger.info(f"【向量数据库】正在存储向量{filename} ...，文档数量：{len(documents)}")
                        
                    if user_id:
                        for doc in documents:
                            doc.metadata["user_id"] = user_id
                        
                    for doc in documents:
                        doc.metadata['original_filename'] = filename
                        doc.metadata['md5'] = md5_hex
                    
                    original_filename = filename
                    await self.md5_store.add_md5_hex(md5_hex, user_id, original_filename, full_text)
                    
                    # TODO 知识库文档入图谱：入库成功后入队构建任务（携带预切切片，保留页码/图片元数据；
                    # 懒加载避免循环依赖；失败不影响上传主流程）
                    
            except Exception as e:
                if progress_callback:
                    await progress_callback(
                        {
                            'step': 'error',
                            'filename': filename,
                            'message': f"文件 {filename} 处理失败。",
                            "error_message": str(e),
                        }
                    )
                if files:
                    try:
                        os.unlink(file_path)
                    except Exception as e:
                        pass
                logger.error(f"文件 {filename} 处理失败: {str(e)}")
                