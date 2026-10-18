import os
from fastapi import Depends,File,HTTPException,UploadFile
from fastapi.responses import FileResponse,StreamingResponse
from fastapi.routing import APIRouter

from app.core.rate_limit import rate_limit
from app.core.success_response import success_response
from app.schema.models import MD5ListResponse, MD5Record, KnowledgeListResponse, KnowledgeDocumentDetail, \
    DocumentChunkResponse
from app.services.knowledge_service import KnowledgeService, get_knowledge_service
from app.utils.auth_utils import get_current_user_id

knowledge_router = APIRouter(prefix="/knowledge",tags=["knowledge"])


@knowledge_router.post("/add/single")
async def add_vector_single(
        file: UploadFile = File(...),
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=5))
):
    """上传文件，将文件保存到向量数据库，仅支持TXT和PDF格式"""
    filename = await knowledge_service.handle_add_vector_single(file,user_id)
    return success_response(message=f"文件{filename} 上传成功并添加到向量数据库")

@knowledge_router.post("/add/multiple")
async def add_vector_multiple(
        files: list[UploadFile] = File(...,description="上传多个文件"),
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=3))
):
    """上传多个文件，将文件保存到向量数据库，仅支持TXT和PDF格式"""
    filenames=await knowledge_service.handle_add_vector_multiple(files,user_id)
    return success_response(message=f"文件{filenames} 上传成功并添加到向量数据库")

@knowledge_router.post("/add/multiple/stream")
async def add_vector_multiple_stream(
        files: list[UploadFile] = File(...,description="上传多个文件"),
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=3))
):
    """上传多个文件，将文件保存到向量数据库，支持TXT、PDF、MD、PPTX、DOCX格式"""
    return StreamingResponse(
        knowledge_service.handle_add_vector_multiple_stream(files,user_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        }
    )
@knowledge_router.delete("/clean")
async def clean_user_vector(
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
):
    """删除用户上传的所有向量"""
    await knowledge_service.clean_user_upload(user_id)
    return success_response(message="已成功删除用户上传的所有向量")

@knowledge_router.post("/md5/clear")
async def clear_user_md5(
        delete_documents:bool=True,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
):
    """清空用户的md5记录
    delete_documents 是否同时删除用户的知识库文档
    """
    await knowledge_service.handle_clear_user_md5(user_id,delete_documents)
    if delete_documents:
        return success_response(message="已成功清空用户的MD5记录和知识库文档")
    else:
        return success_response(message="已成功清空用户的MD5记录（保留知识库文档）")

@knowledge_router.post("/md5/delete/{md5_value}")
async def delete_single_md5(
        md5_value:str,
        delete_documents:bool=True,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
):
    """删除单个MD5记录以及对应的知识库内容"""
    success = await knowledge_service.handle_delete_single_md5(user_id,md5_value,delete_documents)
    if success:
        if delete_documents:
            return success_response(message=f"已成功删除MD5记录 {md5_value} 及其对应的知识库文档")
        else:
            return success_response(message=f"已成功删除MD5记录 {md5_value}（保留知识库文档）")
    else:
        raise HTTPException(status_code=404, detail=f"MD5记录 {md5_value} 不存在")

@knowledge_router.get("/md5/list",response_model=MD5ListResponse)
async def get_all_md5_records(
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """获取用户的MD5记录"""
    records = await knowledge_service.handle_get_all_md5_records(user_id)
    return success_response(data=MD5ListResponse(
        records=records,
        total_count=len(records),
    ))

@knowledge_router.get("/delete/filename")
async def delete_by_filename(
        filename:str,
        delete_documents:bool=True,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
):
    """通过文件名删除MD5记录及其对应的知识库文档"""
    success = await knowledge_service.handle_delete_by_filename(user_id,filename,delete_documents)
    if success:
        if delete_documents:
            return success_response(message=f"已成功删除文件 {filename} 的MD5记录及其对应的知识库文档")
        else:
            return success_response(message=f"已成功删除文件 {filename} 的MD5记录（保留知识库文档）")
    else:
        raise HTTPException(status_code=404, detail=f"文件 {filename} 不存在")

@knowledge_router.get("/md5/{md5_value}",response_model=MD5Record)
async def get_md5_info(
        md5_value:str,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """获取MD5对应的文档信息"""
    md5_info = await knowledge_service.handle_get_md5_info(user_id,md5_value)
    if md5_info:
        return success_response(data=md5_info)
    else:
        raise HTTPException(status_code=404,detail=f"MD5{md5_value}不存在")

@knowledge_router.get("/list",response_model=KnowledgeListResponse)
async def get_user_knowledge_list(
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """获取用户的知识库文档"""
    documents = await knowledge_service.handle_get_user_knowledge(user_id)
    return success_response(data=KnowledgeListResponse(
        documents=documents,
        total_count=len(documents),
    ))

@knowledge_router.get("/detail",response_model=KnowledgeDocumentDetail)
async def get_document_detail(
        filename:str,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """获取文档详情内容"""
    document = await knowledge_service.handle_get_document_detail(user_id,filename)
    return success_response(data=document)

@knowledge_router.get("/chunks",response_model=DocumentChunkResponse)
async def get_document_chunks(
        filename:str,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """获取文档分块内容"""
    chunks = await knowledge_service.handle_get_document_chunks(user_id,filename)
    return success_response(data=chunks)
# 图片服务端点：提供PDF 中抽取的原始图片的访问入口
# 图片本身存储在服务器文件系统中，不直接对外暴露路径，而是通过此API 做鉴权后返回

@knowledge_router.get("/image/{md5}/{filename}")
async def serve_knowledge_image(
        md5:str,
        filename:str,
        user_id:str = Depends(get_current_user_id),
):
    """返回PDF中提取的原始图片(需要JWT鉴权)
    图片存储在 data/extract_images/{user_id}/{md5}/{filename}
    """
    from app.utils.image_extractor import get_image_storage_dir
    image_dir = get_image_storage_dir(user_id,md5)

    image_path = os.path.join(image_dir,filename)

    if not os.path.exists(image_path):
        raise HTTPException(status_code=404, detail=f"图片 {image_path} 不存在")

    # 根据文件扩展名设置之前的Content-Type,确保浏览器正确显示图片
    ext = os.path.splitext(filename)[1].lower()
    media_type_map ={
        '.png':'image/png',
        '.jpg':'image/jpeg',
        '.jpeg':'image/jpeg',
        '.tiff':'image/tiff',
        ".bmp":"image/bmp",
        ".gif":"image/gif",
        ".webp":"image/webp",
    }
    media_type = media_type_map.get(ext,"application/octet-stream")
    return FileResponse(image_path,media_type=media_type)

#批量图片获取接口：一次性拿到某个文档的所有文档，前端缓存后按需展示
# 使用 base64 编码嵌入JSON 中,减少前端的HTTP请求次数
@knowledge_router.get("/images/all/{md5}")
async def serve_batch_images(
        md5:str,
        user_id:str = Depends(get_current_user_id),
        knowledge_service:KnowledgeService = Depends(get_knowledge_service),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """返回指定PDF的所有图片（单次请求，JSON + base64）"""
    result = await knowledge_service.handle_get_batch_images(user_id,md5)
    return success_response(data=result)



