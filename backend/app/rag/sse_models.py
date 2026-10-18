import json
from dataclasses import dataclass,asdict


EVENT_RESPONSE = "response"
EVENT_ERROR = "error"
EVENT_DONE = "done"



@dataclass
class SSEEvent:
    event_type:str
    message:str
    total_files:int=0
    file_index:int|None=None
    filename:str|None=None
    step:str|None=None
    progress:int =0
    failed_count :int =0
    slice_success_count:int=0
    success_count:int=0
    error_message:str|None=None
    chunk_count:int|None=None
    
    def to_sse(self)->str:
        """
        将事件对象转换为SSE格式的字符串

        Returns:
            SSE格式的字符串
        """
        payload = {k: v for k, v in asdict(self).items() if v is not None}
        return f"event: progress\ndata: {json.dumps(payload,ensure_ascii=False)}\n\n"
    
class SliceResult:
    """
    文本切片结果数据结构
    """
    def __init__(self):
        self.file_index:int = 0
        self.filename:str =""
        self.documents:list =[]
        self.md5:str =""
        self.success:bool = False
        self.error :str|None = None
        self.chunk_count:int = 0
        self.chunk_size:int = 0
    @classmethod
    def success_result(cls,file_index:int,filename:str,documents:list,md5:str)->'SliceResult':
        """
        设置切片成功的结果

        Args:
            file_index: 文件索引
            filename: 文件名
            documents: 切片后的文档列表
            md5: 文件的MD5值

        Returns:
            SliceResult对象
        """
        result = cls()
        result.file_index = file_index
        result.filename = filename
        result.documents = documents
        result.md5 = md5
        result.success = True
        result.chunk_count = len(documents)
        result.chunk_size = len(documents)
        return result
    @classmethod
    def error_result(cls,file_index:int,filename:str,error:str)->'SliceResult':
        """
        设置切片失败的结果

        Args:
            file_index: 文件索引
            filename: 文件名
            error: 错误信息

        Returns:
            SliceResult对象
        """
        result = cls()
        result.file_index = file_index
        result.filename = filename
        result.error = error
        result.success = False
        return result
    
    def to_dict(self)->dict:
        """
        将切片结果转换为字典

        Returns:
            字典形式的切片结果
        """
        return {
            "file_index": self.file_index,
            "filename": self.filename,
            "documents": self.documents,
            "md5": self.md5,
            "success": self.success,
            "error": self.error,
            "chunk_size": self.chunk_size
        }
