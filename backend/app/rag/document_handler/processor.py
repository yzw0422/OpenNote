"""文档处理器：多格式加载 + 切片（多模态 PDF 保留页码/图片元数据）。"""

from langchain_core.documents import Document

from app.rag.text_spliter import AsyncTextSplitter
from app.utils.config import document_config
from app.utils.file_handler import (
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
        
    def split_documents_sync(self, documents: list[Document]) -> list[Document]:
        """同步切片文档列表（供上传管线的线程池调用）。"""
        return self.splitter.split_documents_sync(documents)
