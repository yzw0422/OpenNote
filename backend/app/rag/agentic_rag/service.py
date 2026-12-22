"""
建议的折中方案
保留前置检索作为可靠性锚点，但把它变成条件触发 + 会话感知：
1. 检索前做 query 改写（condense）：用最近几轮历史把追问补全成独立问题再交给 planner 和检索器。性价比最高，一次改动就能解决上面第 2、3 条的大半。
2. 会话级证据缓存：按 session_id 存已检索的 query + evidence，配上笔记更新时间的失效判断；改写后的 query 与缓存 query 做 embedding 相似度命中就直接复用证据当 rag_context，跳过整条管线。
3. 让 planner 看到上下文：把上轮 evidence 摘要和最近几轮对话塞进 planner prompt，让它能在纯承接/闲聊时返回 need_retrieval=False——"首轮之后不检索"的正确实现位置在这里，而不是在路由层硬编码"第几轮"。
4. search_rag 工具保持现在的角色（新角度补充检索），护栏的语义去重换成 embedding 相似度。
5. 如果以后想让 checkpointer 真正参与多轮记忆（同会话复用固定 thread_id），要一并处理 checkpoint 无界增长和清理策略；现在每轮新建+删除是刻意换来的无状态设计。
"""

import asyncio
import inspect
from collections.abc import Callable
from typing import Any
from app.core.logger_handler import logger
from app.rag.agentic_rag.evaluator import AnswerabilityEvaluator
from app.rag.agentic_rag.evidence import format_evidence_context, merge_evidence
from app.rag.agentic_rag.local_retriever import LocalRetriever
from app.rag.agentic_rag.planner import AgenticRagPlanner
from app.rag.agentic_rag.schema import AgenticRagResult, AnswerabilityResult, Evidence
from app.rag.agentic_rag.web_search import WebSearchClient

ThinkingCallback = Callable[[dict[str,Any]],Any]
class AgenticRagService:
    def __init__(
            self,
            planner: AgenticRagPlanner|None = None,
            local_retriever: LocalRetriever|None = None,
            evaluator: AnswerabilityEvaluator|None = None,
            web_search_client: WebSearchClient|None = None,
    ):
        self.planner = planner or AgenticRagPlanner()
        self.local_retriever = local_retriever or LocalRetriever()
        self.evaluator = evaluator or AnswerabilityEvaluator()
        self.web_search_client = web_search_client or WebSearchClient()

    async def run(
            self,
            query:str,
            user_id:str,
            thinking_callback:ThinkingCallback|None=None,
            allow_web_search:bool=False,
    )->AgenticRagResult:
        plan = await self.planner.plan(query)
        await self._emit(
            thinking_callback,
            "agentic_plan",
            "Planned retrieval strategy",
            {
                "query":query,
                "source":plan.metadata.get("source","unknown"),
                "steps":[step.model_dump() for step in plan.steps],
                "need_retrieval":plan.need_retrieval,
                "allow_web_fallback":plan.allow_web_fallback,
                "step_count":len(plan.steps),
                "reason":plan.reason
            }
        )
        if not plan.need_retrieval:
            return AgenticRagResult(context="",evidences=[],plan=plan,answerability=None,used_web=False)

        graph_steps = [step for step in plan.steps if step.tool=="search_graph"]
        text_steps = [step for step in plan.steps if step.tool!="search_graph"]

        await self._emit(
            thinking_callback,
            "local_retriever",
            "Searching local source.",
            {"status":"Searching"}
        )
        #图检索（含LLM实体抽取）与文本检索并行，避免LLM抽取拉长整体的延迟
        graph_task = asyncio.create_task(self._search_graph_only(user_id,graph_steps))
        text_task = asyncio.create_task(self._search_graph_only(user_id,text_steps))
        local_evidences = []
        graph_evidences = []
        if graph_steps:
            #图检索内部会再次调LLM抽取实体；失败不阻塞全文检索
            try:
                graph_evidences = await graph_task
            except Exception as e:
                logger.warning(f"Graph search failed: {e}")
        if text_steps:
            local_evidences = await text_task
        await asyncio.gather(graph_task,text_task,return_exceptions=True) #等待所有任务完成
        local_evidences = [*graph_evidences,*local_evidences]
        await self._emit(
            thinking_callback,
            "local_retriever",
            "Retrieving local evidence.",
            {
                "status":"evidence",
                 "queries":[step.query for step in plan.steps],
                "evidence_count":len(local_evidences),
                "results":[self._evidence_preview(evidence) for evidence in local_evidences]
             }
        )
        await asyncio.sleep(0) #分帧；让各阶段落入不同事件循环tick,避免一次涌入前端

        answerability = await self.evaluator.evaluate(query,local_evidences)
        await self._emit(
            thinking_callback,
            "answerability",
            "Evaluating local answerability.",
            {
                "answerability":answerability.answerable,
                "confidence":answerability.confidence,
                "reason":answerability.reason,
                "web_queries":answerability.web_queries
            }
        )
        await asyncio.sleep(0) #分帧；让各阶段落入不同事件循环tick,避免一次涌入前端
        web_evidences = await self._maybe_search_web(
            query,
            answerability,
            thinking_callback,
            allow_web_search=allow_web_search,
        )
        fused_evidences = merge_evidence([*local_evidences,*web_evidences])
        await self._emit(
            thinking_callback,
            "evidence_fusion",
            "Merged local and web evidence.",
            {
                "local_count":len(local_evidences),
                "web_count":len(web_evidences),
                "fused_count":len(fused_evidences)
            }
        )
        await asyncio.sleep(0)
        context = format_evidence_context(fused_evidences)
        await self._emit(
            thinking_callback,
            "context_ready",
            "Prepared evidence context.",
            {"context_chars":len(context),"evidence_count":len(fused_evidences)}
        )
        return AgenticRagResult(
            context=context,
            evidences=fused_evidences,
            plan=plan,
            answerability=answerability,
            used_web=bool(web_evidences)
        )

    async def _maybe_search_web(
            self,
            query:str,
            answerability:AnswerabilityResult,
            thinking_callback:ThinkingCallback|None,
            allow_web_search:bool=False,
    )->list[Evidence]:
        """仅在请求明确授权联网、且本地证据不足时执行 web 兜底。"""
        if not allow_web_search:
            return []
        if answerability.answerable and not answerability.web_queries:
            return []
        queries = answerability.web_queries or [query]
        web_evidences:list[Evidence] = []
        await self._emit(
            thinking_callback,
            "web_search",
            "Searching external source.",
            {"status":"Searching"},
        )
        for web_query in queries:
            web_evidences.extend(await self.web_search_client.search(web_query,max_results=5))

        await self._emit(
            thinking_callback,
            "web_search",
            "Searched web fallback evidence.",
            {
                "status":"evidence",
                 "queries":queries,
                "evidence_count":len(web_evidences),
                "results":[self._evidence_preview(evidence) for evidence in web_evidences]
             }
        )
        return web_evidences
    async def _emit(self,thinking_callback:ThinkingCallback|None,stage:str,content:str,details:dict[str,Any])->None:
        if thinking_callback is None:
            return
        event = {"type":"thinking","stage":stage,"content":content,"details":details}
        result = thinking_callback(event)
        if inspect.isawaitable(result):
            await result

    async def _search_graph_only(self,user_id:str,steps:list):
        """仅执行 search_graph 步骤"""
        if not steps:
            return []
        return await self.local_retriever.search(user_id,steps)
    @staticmethod
    def _evidence_preview(evidence:Evidence)->dict[str,Any]:
        return {
            "id":evidence.id,
            "source":evidence.source,
            "title":evidence.title,
            "score":evidence.score,
            "url":evidence.url,
            "preview":evidence.content[:500],
            "images":[image.model_dump() for image in evidence.images],
        }

