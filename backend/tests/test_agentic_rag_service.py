"""Agentic RAG 服务编排回归测试。"""

import pytest

from app.rag.agentic_rag.schema import (
    AgenticRagResult,
    AnswerabilityResult,
    Evidence,
    RetrievalPlan,
    RetrievalStep,
)
from app.rag.agentic_rag.evaluator import AnswerabilityEvaluator
from app.rag.agentic_rag.service import AgenticRagService


class FakePlanner:
    async def plan(self, query: str) -> RetrievalPlan:
        return RetrievalPlan(
            need_retrieval=True,
            steps=[RetrievalStep(tool="hybrid_search", query=query)],
            reason="local knowledge is relevant",
        )


class FakeRetriever:
    async def search(self, user_id: str, steps: list[RetrievalStep]) -> list[Evidence]:
        return [
            Evidence(
                id="evidence-1",
                source="knowledge_base",
                title="nanshan_store_site_summary.pdf",
                content="高德 POI 提供周边搜索和分类筛选服务。",
                score=0.92,
            )
        ]


class FakeEvaluator:
    def __init__(self):
        self.called = False

    async def evaluate(self, query: str, evidences: list[Evidence]) -> AnswerabilityResult:
        self.called = True
        return AnswerabilityResult(
            answerable=True,
            confidence=0.9,
            reason="The local document directly answers the question.",
            web_queries=[],
        )


class FakeWebSearch:
    async def search(self, query: str, max_results: int = 5) -> list[Evidence]:
        return []


class CapturingChatModel:
    def __init__(self):
        self.prompt = ""

    async def ainvoke(self, prompt: str):
        self.prompt = prompt

        class Response:
            content = (
                '{"answerable": true, "confidence": 0.9, '
                '"reason": "Document contains the answer.", "web_queries": []}'
            )

        return Response()


@pytest.mark.asyncio
async def test_answerability_prompt_receives_formatted_evidence():
    model = CapturingChatModel()
    evaluator = AnswerabilityEvaluator(
        chat_model=model,
        prompt_template="Query: {query}\nEvidence: {evidence}",
    )
    evidence = Evidence(
        id="evidence-1",
        source="knowledge_base",
        title="nanshan_store_site_summary.pdf",
        content="高德 POI 提供周边搜索和分类筛选服务。",
        score=0.9,
    )

    result = await evaluator.evaluate("高德 POI 提供了什么服务？", [evidence])

    assert result.answerable is True
    assert "nanshan_store_site_summary.pdf" in model.prompt
    assert "高德 POI 提供周边搜索" in model.prompt
    assert "{evidence}" not in model.prompt


@pytest.mark.asyncio
async def test_service_calls_evaluator_method_and_returns_local_context():
    evaluator = FakeEvaluator()
    service = AgenticRagService(
        planner=FakePlanner(),
        local_retriever=FakeRetriever(),
        evaluator=evaluator,
        web_search_client=FakeWebSearch(),
    )
    events = []

    result = await service.run(
        "nanshan_store_site_summary.pdf 中高德 POI 提供了什么服务？",
        "user-1",
        thinking_callback=events.append,
    )

    assert evaluator.called is True
    assert isinstance(result, AgenticRagResult)
    assert "高德 POI" in result.context
    assert result.answerability is not None
    assert result.answerability.answerable is True
    assert any(event["stage"] == "answerability" for event in events)
