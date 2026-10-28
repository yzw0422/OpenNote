"""Chat 业务服务层：会话管理、Agent 问答、重排序（旧 RagService 链路已退役，检索统一走 Agentic RAG）。"""
from typing import Any
from fastapi import HTTPException

from app.core.logger_handler import logger
from app.rag.rerank_service import reorder_service
from app.services import session_manager as sm


class ChatService:
    """处理聊天业务逻辑"""
    async def handle_get_session(self,session_id:str,user_id:str):
        """处理获取会话逻辑"""
        history = await sm.session_manager.get_history(session_id,user_id)
        return history

    async def handle_get_pending_run_id(self,session_id:str,user_id:str)->str|None:
        """处理获取会话待审批 run_id 逻辑"""
        return await sm.session_manager.get_pending_run_id(session_id,user_id)

    async def handle_delete_session(self,session_id:str,user_id:str)->None:
        """处理删除会话逻辑，并清理对应的 Agent checkpoint"""
        pending_run_id = await sm.session_manager.get_pending_run_id(session_id,user_id)
        await sm.session_manager.clear_session(session_id,user_id)
        if not pending_run_id:
            return
        try:
            from app.agent.agent import get_checkpoint
            await get_checkpoint().adelete_thread(pending_run_id)
        except Exception as e:
            logger.warning(f"删除会话 {session_id} 的 pending checkpoint 失败：{str(e)}")

    async def handle_get_all_sessions(self)->list[str]:
        """处理获取所有会话逻辑"""
        return await sm.session_manager.get_all_session_ids()

    async def handle_create_session(self, session_id: str, user_id: str) -> dict:
        """创建空会话（已存在时校验归属，不重复创建）"""
        await sm.session_manager.get_session(session_id, user_id)
        return {"session_id": session_id}

    async def handle_get_user_sessions(self,user_id:str,current_user_id:str)->list[dict]:
        """处理获取用户会话逻辑（返回标题、更新时间等摘要信息）"""
        if current_user_id != user_id:
            raise HTTPException(status_code=403,detail="Forbidden")

        return await sm.session_manager.get_user_sessions(user_id)
    async def handle_reorder(self,query:str,documents:list[str])->list[dict[str,Any]]:
        """使用重排序模型对文档进行中文重排序"""
        try:
            result = await reorder_service.reorder_documents(query, documents)

            if result["success"]:
                logger.info(
                    f"【重排序结果】查询: {query} 排序结果: "
                    f"{[f'文档 {doc['document']}: {doc['similarity']:.4f}' for doc in result['documents']]}"
                )
                return result["documents"]
            else:
                logger.warning(f"【重排序失败】{result['error']}")
                return [{"document": doc, "similarity": 0.0} for doc in documents]
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"重排序过程中出错: {str(e)}")
def get_router_service()->ChatService:
    return ChatService()