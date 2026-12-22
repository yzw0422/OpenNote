"""
本模块为rag检索任务的规划者，负责根据用户需求，规划出符合要求的检索任务。
使用LLM模型，根据用户的问题，可以执行全文检索，向量检索，知识图谱检索等功能
如果当前的证据不足以回答用户的问题，就可能执行web搜索，以获取更多的证据。
当前模块输入，agentic rag的检索任务规划。
"""
import asyncio
import json
import re
from typing import Any

from pydantic import ValidationError

from app.core.settings import settings
from app.rag.agentic_rag.schema import RetrievalPlan, RetrievalStep

#触发联网搜索的关键词,在无LLM时，进行降级处理
FRESHNESS_TERMS = (
    "最新",
    "现在",
    "今年",
    "今天",
    "版本",
    "价格",
    "新闻",
    "latest",
    "current",
    "today",
    "price",
    "version",
    "news"
)

#触发图谱检索的关键词,在无LLM时，进行降级处理
_ENTITY_PROMPTS =(
    "实体",
    "关系",
    "关联",
    "概念",
    "是什么",
    "有哪些",
    "who is",
    "what is",
    "relationship",
    "entity"
)

#如果只是普通的聊天，就跳过检索任务
_CASUAL_GREETINGS = (
    "hi",
    "hey",
    "hello",
    "你好",
    "您好",
    "嗨",
    "哈喽",
)

def has_freshness_term(question: str) -> bool:
    lowered = question.lower()
    return any(term in lowered for term in FRESHNESS_TERMS)

def _is_casual_greeting(question: str) -> bool:
    normalized = re.sub(r"[\s!！,?.，。？]+", "", question).lower() # 移除所有标点符号和空格
    return normalized in _CASUAL_GREETINGS


def _is_entity_query(question: str) -> bool:
    """判断用户的问题是否是实体查询,命中则优先走知识图谱检索"""
    lowered = question.lower()
    return any(term in lowered for term in _ENTITY_PROMPTS)

def _extract_json_object(text:str)->dict[str,Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub("^```(?:json)?\s*", "",stripped,flags=re.IGNORECASE)# 移除```json或```前缀
        stripped = re.sub(r"\s*```$","",stripped)
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", stripped,flags=re.DOTALL) # 搜索第一个JSON对象
        if not match:
            raise
        parsed = json.loads(match.group(0))
    if not isinstance(parsed, dict):
        raise ValueError("Planner JSON must be an object")
    return parsed

def _load_prompt()->str:
    try:
        from app.utils.prompt_loader import load_prompt

        return load_prompt("agentic_rag_planner_prompt")
    except Exception:
        return (
            "Return only JSON for an Agentic RAG retrieval plan with keys: "
            "need_retrieve, step, allow_web_fallback,reason. Query: {query}"
        )


def _create_default_chat_model():
    try:
        from app.utils.factory import create_chat_openai

        return create_chat_openai(
            model=settings.OPENAI_MODEL_NAME,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_URL,
            streaming=False,
            top_p=0.7,
        )
    except Exception:
        return None

def _resolve_shared_chat_model():
    """优先复用后台已预热的 chat model，避免每次请求都创建新的
    未预热完成时回落自建兜底，保证规划不阻塞
    """
    try:
        from app.core.background_init import init_manager
        if init_manager.chat_model:
            return init_manager.chat_model
    except Exception:
        pass
    return _create_default_chat_model()

# AgeRagPlanner类编写，实现rag检索任务的规划功能
class AgenticRagPlanner:
    def __init__(self,chat_model=None):
        self.chat_model = chat_model if chat_model is not None else _resolve_shared_chat_model()
        self.prompt = _load_prompt()

    async def plan(self,query:str)->RetrievalPlan:
        if self.chat_model is not None:
            try:
                prompt = self.prompt.replace("{query}",query)
                response = await self.chat_model.ainvoke(
                    prompt,
                    config={"tags": ["internal_rag"]},
                )
                content = getattr(response, "content",response)
                if isinstance(content,str):
                    plan = RetrievalPlan.model_validate(_extract_json_object(content))
                    plan.metadata ={"source":"llm"}
                    return plan
            except Exception:
                pass


        plan = self._fallback_plan(query)
        plan.metadata ={"source":"fallback"}
        return plan
    def _fallback_plan(self,query:str)->RetrievalPlan:
        if _is_casual_greeting(query):
            return RetrievalPlan(
                need_retrieval=False,
                steps=[],
                allow_web_fallback=False,
                reason="普通的聊天，跳过检索任务",
            )
        if _is_entity_query(query):
            return RetrievalPlan(
                need_retrieval=True,
                steps=[RetrievalStep(tool="search_graph",query=query),
                       RetrievalStep(tool="hybrid_search",query=query)],
                allow_web_fallback=has_freshness_term(query),
                reason="存在实体查询关键词，优先走知识图谱检索"
            )
        return RetrievalPlan(
            need_retrieval=True,
            steps=[RetrievalStep(tool="hybrid_search",query=query)],
            allow_web_fallback=has_freshness_term(query),
            reason="默认降级到普通查询，使用混合检索",
        )

if __name__ == '__main__':
    planner = AgenticRagPlanner()
    plan = asyncio.run(planner.plan("你好,帮我查询最新的新闻"))
    print(plan)

