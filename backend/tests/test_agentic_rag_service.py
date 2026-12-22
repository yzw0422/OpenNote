"""Agentic RAG 服务编排回归测试。"""

import pytest

from app.rag.agentic_rag.schema import (
    AgenticRagResult,
    AnswerabilityResult,
    Evidence,
    EvidenceImage,
    RetrievalPlan,
    RetrievalStep,
)
from app.rag.agentic_rag.evaluator import AnswerabilityEvaluator
from app.rag.agentic_rag.local_retriever import LocalRetriever
from app.rag.agentic_rag.service import AgenticRagService
from app.graph.schemas.graph import ChunkHit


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

    async def ainvoke(self, prompt: str, **kwargs):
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


def test_chunk_evidence_preserves_authenticated_image_references():
    hit = ChunkHit(
        id="doc:abc:2",
        kind="doc",
        source_id="abc",
        source_name="年度报告.pdf",
        chunk_index=2,
        text="图表显示收入持续增长。",
        page=7,
        image_paths=["p6_i0.png", "p6_i1.png"],
    )

    evidence = LocalRetriever._chunk_to_evidence(hit)

    assert evidence.metadata["page"] == 7
    assert evidence.metadata["image_paths"] == ["p6_i0.png", "p6_i1.png"]
    assert [image.url for image in evidence.images] == [
        "/knowledge/image/abc/p6_i0.png",
        "/knowledge/image/abc/p6_i1.png",
    ]
    assert all(image.document == "年度报告.pdf" for image in evidence.images)
    assert all(image.page == 7 for image in evidence.images)


@pytest.mark.asyncio
async def test_retrieval_event_exposes_images_for_chat_rendering():
    class ImageRetriever:
        async def search(self, user_id: str, steps: list[RetrievalStep]) -> list[Evidence]:
            return [
                Evidence(
                    id="doc:abc:2",
                    source="knowledge_base",
                    title="年度报告.pdf",
                    content="图表显示收入持续增长。",
                    images=[
                        EvidenceImage(
                            url="/knowledge/image/abc/p6_i0.png",
                            document="年度报告.pdf",
                            page=7,
                        )
                    ],
                )
            ]

    service = AgenticRagService(
        planner=FakePlanner(),
        local_retriever=ImageRetriever(),
        evaluator=FakeEvaluator(),
        web_search_client=FakeWebSearch(),
    )
    events = []

    await service.run("收入趋势如何？", "user-1", thinking_callback=events.append)

    retrieval_event = next(
        event
        for event in events
        if event["stage"] == "local_retriever" and event["details"].get("status") == "evidence"
    )
    assert retrieval_event["details"]["results"][0]["images"] == [
        {
            "url": "/knowledge/image/abc/p6_i0.png",
            "document": "年度报告.pdf",
            "page": 7,
        }
    ]


@pytest.mark.asyncio
async def test_agentic_rag_web_fallback_requires_explicit_authorization():
    class UnanswerableEvaluator:
        async def evaluate(self, query, evidences):
            return AnswerabilityResult(
                answerable=False,
                confidence=0.1,
                reason="local evidence is insufficient",
                web_queries=[query],
            )

    class CountingWebSearch:
        def __init__(self):
            self.calls = 0

        async def search(self, query, max_results=5):
            self.calls += 1
            return []

    web = CountingWebSearch()
    service = AgenticRagService(
        planner=FakePlanner(),
        local_retriever=FakeRetriever(),
        evaluator=UnanswerableEvaluator(),
        web_search_client=web,
    )

    result = await service.run("query", "user-1", allow_web_search=False)
    assert web.calls == 0
    assert result.used_web is False

    result = await service.run("query", "user-1", allow_web_search=True)
    assert web.calls == 1
