"""
chat 路由：Agent 对话（流式/非流式）与 Agentic Rag 前置检索编排

流式端点时序：先发占位 thinking 帧（前端折叠框即时出现）-> 转发RAG 真实思考事件 -> Agent 流式回答
-> done;RAG 失败不阻塞回答（rag_context 置空继续走Agent）

"""
import asyncio
import json
import uuid

from fastapi import Depends
from fastapi.responses import StreamingResponse
from fastapi.routing import APIRouter
from pydantic import BaseModel,Field
from app.agent.agent import (
    get_agent_resume_stream_response,
    get_agent_stream_response,
    read_approval_snapshot,
    read_pending_interrupt,
)
from app.agent.agent_rag_tool import build_pre_search_queries
from app.agent.checkpoint.mysql_saver import MySQLCheckpointSaver
from app.core.logger_handler import logger
from app.core.rate_limit import rate_limit
from app.core.success_response import success_response
from app.rag.agentic_rag.service import AgenticRagService
from app.schema.models import QueryRequest, ReorderRequest, ReorderResponse, SessionResponse
from app.services import session_manager as sm
from app.utils.auth_utils import get_current_user_id

chat_router = APIRouter(prefix="/chat",tags=["chat"])

def get_router_service():
    from app.services.chat_service import get_router_service as _get_router_service
    return _get_router_service()

@chat_router.post("/agent/query/stream")
async def query_stream(
        request:QueryRequest,
        user_id:str = Depends(get_current_user_id),
        _:None=Depends(rate_limit(limit=10,window=60))
):
    """Agent流式输出"""
    session_id = request.session_id or str(uuid.uuid4())
    async def stream_with_rag_thinking():
        """实时转发 Agentic RAG 思考事件，再转发 Agent 流式响应"""
        from app.core.logger_handler import logger
        rag_context = ""
        thinking_queue = asyncio.Queue()
        rag_done = object()

        async def thinking_callback(data:dict):
            await thinking_queue.put(data)

        async def run_rag():
            try:
                return await AgenticRagService().run(
                    request.query,user_id,thinking_callback=thinking_callback,
                )
            except Exception as e:
                logger.error(f"RAG thinking error: {e}")
                return None
            finally:
                await thinking_queue.put(rag_done)
        rag_task = asyncio.create_task(run_rag())
        try:
            # 先发占位符号
            yield "data: "+json.dumps({
                "type":"thinking",
                "stage":"agentic_plan",
                "content":"正在规划检索策略",
                "details":{"placeholder":True},
            },ensure_ascii=False)+"\n\n"

            while True:
                event = await thinking_queue.get()
                if event is rag_done:
                    break
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            result = await rag_task
            if result:
                rag_context= result.context or ""

            searched_queries = build_pre_search_queries(request.query,result)

            async for chunk in get_agent_stream_response(
                request.query,session_id,user_id,rag_context=rag_context,rag_searched_queries=searched_queries
            ):
                yield chunk
        finally:
            if not rag_task.done():
                rag_task.cancel()
    return StreamingResponse(
            stream_with_rag_thinking(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )
class ResumeRequest(BaseModel):
    session_id: str
    decisions:list[dict]=Field(default_factory=list)

@chat_router.post("/agent/resume")
async def resume_stream(
        request:ResumeRequest,
        user_id:str = Depends(get_current_user_id),
        _:None = Depends(rate_limit(limit=10,window=60))
):
    """恢复被中断的 Agent run( decisions : [{"type":"approve"|"reject", ....}])"""
    pending_run_id = await sm.session_manager.get_pending_run_id(request.session_id,user_id)
    if not pending_run_id:
        async def stream_error():
            yield f"data: {json.dumps({"type":"error",'content':'RESUME_MISMATCH'},ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
        return StreamingResponse(stream_error(),media_type="text/event-stream")

    async def stream_resum():
        async for chunk in get_agent_resume_stream_response(
            session_id=request.session_id,user_id=user_id,
            run_id=pending_run_id,decisions=request.decisions,
        ):
            yield chunk
    return StreamingResponse(stream_resum(),
                             media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache","Connection": "keep-alive"}
                             )

@chat_router.get('/session/{session_id}/pending')
async def get_pending(session_id:str,user_id:str=Depends(get_current_user_id)):
    """返回待审批中断元数据（含原始query）; 无pending 返回null"""
    pending_run_id = await sm.session_manager.get_pending_run_id(session_id,user_id)
    if not pending_run_id:
        return success_response(data=None)
    info = await read_pending_interrupt(pending_run_id)
    return success_response(message="获取成功",data=info)
@chat_router.get('/session/{session_id}/approval')
async def get_approval(session_id:str,user_id:str=Depends(get_current_user_id)):
    """返回待审批中断元数据（含原始query）; 无pending 返回null"""
    pending_run_id = await sm.session_manager.get_pending_run_id(session_id,user_id)
    if not pending_run_id:
        return success_response(data=None)
    info = await read_approval_snapshot(pending_run_id)
    return success_response(message="获取成功",data=info)

@chat_router.post('/session')
async def create_session(
        user_id:str=Depends(get_current_user_id),
        router_service=Depends(get_router_service)
):
    """显式创建空会话，返回新会话 id"""
    session_id = str(uuid.uuid4())
    data = await router_service.handle_create_session(session_id,user_id)
    return success_response(message="创建成功",data=data)

@chat_router.get('/sessions/me')
async def get_my_sessions(
        user_id:str=Depends(get_current_user_id),
        router_service=Depends(get_router_service)
):
    """获取当前登录用户的会话列表（含标题、更新时间、待审批状态）"""
    sessions = await router_service.handle_get_user_sessions(user_id,user_id)
    return success_response(message="获取成功",data={"sessions":sessions})

@chat_router.get('/session/{session_id}',response_model=SessionResponse)
async def get_session(session_id:str,user_id:str=Depends(get_current_user_id),router_service=Depends(get_router_service)):
    """返回会话详情,使用user_id 验证"""
    history = await sm.session_manager.get_history(session_id,user_id)
    pending_run_id = await router_service.handle_get_pending_run_id(session_id,user_id)
    return success_response(message="获取成功",data=SessionResponse(history=history,session_id=session_id,pending_run_id=pending_run_id))

@chat_router.delete('/session/{session_id}')
async def delete_session(
        session_id:str,
        user_id:str=Depends(get_current_user_id),
        router_service=Depends(get_router_service)
):
    """删除当前用户的会话及其消息"""
    await router_service.handle_delete_session(session_id,user_id)
    return success_response(message="删除成功",data=None)

@chat_router.get('/sessions/{user_id}')
async def get_user_sessions(user_id:str,current_user_id:str=Depends(get_current_user_id),router_service=Depends(get_router_service)):
    """获取用户会话（保留兼容路径，仅允许访问自己）"""
    sessions = await router_service.handle_get_user_sessions(user_id,current_user_id)
    return success_response(message="获取成功",data={"sessions":sessions})
