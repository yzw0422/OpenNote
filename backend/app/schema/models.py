from typing import Any, Literal

from pydantic import BaseModel, Field

class QueryRequest(BaseModel):
    """查询请求"""
    session_id: str|None = None
    query: str
    # 默认按需：不强制运行前置 Agentic RAG，Agent 仍可按需调用 search_rag。
    pre_retrieval_mode: Literal["on_demand","pre_retrieval"] = "on_demand"
    # 联网兜底必须由用户明确授权，避免私人笔记/知识库查询被发送到外部搜索。
    web_search_enabled: bool = False


class RAGRequest(BaseModel):
    """RAG请求"""
    query: str|None


class SessionResponse(BaseModel):
    """会话响应"""
    session_id: str|None
    pending_run_id: str | None = None
    history : list[tuple[str,str]]
    timelines: list[list[dict[str,Any]]] = Field(default_factory=list)

class AgentStep(BaseModel):
    """agent执行步骤模型"""
    thought: str|None = None
    tool:str|None = None
    tool_name:str|None = None
    tool_input:dict[str,Any]|None = None
    tool_output:str|None = None

class AgentResponse(BaseModel):
    """Agent的响应模型"""
    response : str
    session_id: str
    steps: list[AgentStep] | None = None

class RAGResponse(BaseModel):
    """RAG检索响应模型"""
    response : str

class ReorderRequest(BaseModel):
    """重排序请求模型"""
    query: str|None
    documents: list[str]|None = None

class ReorderResponse(BaseModel):
    """重排序响应模型"""
    documents: list[dict]

class KnowledgeDocument(BaseModel):
    """知识库文档信息模型"""
    id: str
    filename: str
    original_filename: str | None = None
    user_id:str | None = None
    chunk_count:int
    preview:str
    created_at:str | None = None
    status: str = "pending"
    error_message: str | None = None

class KnowledgeListResponse(BaseModel):
    """知识库文档列表响应模型"""
    documents: list[KnowledgeDocument]
    total_count: int

class ChunkDetail(BaseModel):
    """
    文档切片详情（含对应图片）
    images 字段保存该切片所涉及的所有图片url,前端可据此在切片旁边展示对应的图片
    """
    chunk_id: str
    index: int
    content: str
    page:int | None = None
    images: list[str] =[]

class KnowledgeDocumentDetail(BaseModel):
    """
    知识库文档详情响应模型
    """
    id: str
    filename: str
    user_id: str | None = None
    chunk_count: int
    content: str
    chunks: list[ChunkDetail] =[]
    images: list[str] =[]
    created_at: str | None = None

class ChunkInfo(BaseModel):
     """
     文档切片信息模型
     images 字段保存该切片所涉及的所有图片url,前端可据此在切片旁边展示对应的图片
     """
     chunk_id: str
     index: int
     content: str
     metadata: dict
     images: list[str] =[]

class DocumentChunkResponse(BaseModel):
    """文件切片列表响应模型"""
    filename: str
    total_count: int
    chunks: list[ChunkInfo]

class MD5Record(BaseModel):
    """文件md5记录模型"""
    filename: str|None = None
    md5: str
    original_filename: str | None = None
    upload_time: str | None = None

class MD5ListResponse(BaseModel):
    """文件md5记录列表响应模型"""
    records: list[MD5Record]
    total_count: int

class NoteCreate(BaseModel):
    """创建笔记请求模型"""
    title: str
    content: str
    category: str | None = None
    tags: list[str] | None = None

class NoteResponse(BaseModel):
    """创建笔记响应模型"""
    id: str
    user_id:str
    title: str
    content: str
    tags: list[str] | None = None
    category: str | None = None
    is_pinned: bool = False
    created_at: str | None = None
    updated_at: str | None = None

class NoteListResponse(BaseModel):
    """笔记列表响应模型"""
    notes: list[NoteResponse]
    total_count: int

class NoteSearchRequest(BaseModel):
    """笔记搜索请求模型"""
    query: str

class RelatedNoteItem(BaseModel):
    """关联相关笔记项模型"""
    id: str
    title: str
    content_preview: str
    similarity: float
    source: str # 来源:knowledge_base 或者 note

class RelatedNoteResponse(BaseModel):
    """关联相关笔记响应模型"""
    notes: list[RelatedNoteItem]

class PageRequest(BaseModel):
    """分页请求模型"""
    page: int = 1
    page_size: int = 10
    category:str | None = None
    tag : str | None = None

class BatchIdsRequest(BaseModel):
    """批量操作请求模型"""
    ids: list[str]

class BatchCategoryRequest(BaseModel):
    """批量分类请求模型"""
    ids: list[str]
    category:str
class BatchPinRequest(BaseModel):
    """批量置顶请求模型"""
    ids: list[str]
    is_pinned: bool
class NoteUpdate(BaseModel):
    """更新笔记请求模型（所有字段可选）"""
    title: str | None = None
    content: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    is_pinned: bool | None = None
class NoteTemplateCreate(BaseModel):
    """创建笔记模板请求模型"""
    name: str
    icon:str ="FileText"
    category:str =""
    title:str =""
    content:str =""
    tags: list[str]=[]

class NoteTemplateUpdate(BaseModel):
    """更新笔记模板请求模型"""
    name: str | None = None
    icon: str | None = None
    category: str | None = None
    title: str | None = None
    content: str | None = None
    tags: list[str] | None = None


class NoteTemplateResponse(BaseModel):
    """笔记模板响应模型"""
    id: str
    user_id: str
    name: str
    icon: str
    category: str
    title: str
    content: str
    tags: list[str] | None = None
    is_default: bool = False
    sort_order: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class NoteTemplateReorder(BaseModel):
    """笔记模板重新排序请求模型"""
    ids: list[str]
