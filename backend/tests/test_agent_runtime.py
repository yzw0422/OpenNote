"""Agent 流式生命周期的回归测试（不连接 MySQL/Redis/模型服务）。"""

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import ValidationError

TEST_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(TEST_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_ROOT))

from app.agent import agent as agent_module
from app.agent import agent_tools as agent_tools_module
from app.router import chat as chat_module
from app.schema.models import AgentResponse, QueryRequest


def parse_events(chunks):
    return [
        json.loads(chunk.removeprefix("data: ").strip())
        for chunk in chunks
        if chunk.startswith("data: ")
    ]


def test_pending_without_checkpoint_is_stale(monkeypatch):
    class EmptyCheckpoint:
        async def aget_tuple(self, config):
            return None

    monkeypatch.setattr(agent_module, "get_checkpoint", lambda: EmptyCheckpoint())

    active = asyncio.run(agent_module._pending_is_active("expired-run"))

    assert active is False


def test_stale_pending_is_cleared(monkeypatch):
    cleared = []

    async def get_pending(session_id, user_id):
        return "expired-run"

    async def set_pending(session_id, user_id, run_id):
        cleared.append((session_id, user_id, run_id))

    monkeypatch.setattr(agent_module.sm.session_manager, "get_pending_run_id", get_pending)
    monkeypatch.setattr(agent_module.sm.session_manager, "set_pending_run_id", set_pending)

    async def stale(_run_id):
        return False

    monkeypatch.setattr(agent_module, "_pending_is_active", stale)

    pending = asyncio.run(
        agent_module.get_active_pending_run_id("session-1", "user-1")
    )

    assert pending is None
    assert cleared == [("session-1", "user-1", None)]


def test_collect_steps_returns_string_tool_output():
    messages = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "search_notes_tool",
                    "args": {"query": "RAG"},
                    "id": "call-1",
                    "type": "tool_call",
                }
            ],
        ),
        ToolMessage(content=[{"type": "text", "text": "检索结果"}], tool_call_id="call-1"),
    ]

    steps = agent_module._collect_steps(messages)

    assert steps == [
        {
            "thought": None,
            "tool": "search_notes_tool",
            "tool_input": {"query": "RAG"},
            "tool_output": "检索结果",
        }
    ]
    AgentResponse.model_validate(
        {"response": "done", "session_id": "session-1", "steps": steps}
    )


def test_chat_history_injects_prior_tool_calls_and_redacts_secrets():
    history = [("查一下检索结果", "检索到了两份资料。")]
    timelines = [[
        {
            "type": "thinking",
            "stage": "tool_start",
            "details": {
                "tool": "search_rag",
                "tool_call_id": "original-call-id",
                "tool_input": {"query": "收入趋势", "access_token": "header.payload.signature"},
            },
        },
        {
            "type": "thinking",
            "stage": "tool_end",
            "details": {
                "tool": "search_rag",
                "tool_call_id": "original-call-id",
                "tool_output": "收入连续三年增长。",
            },
        },
    ]]

    messages = agent_module._build_chat_history(history, timelines)

    assert [type(message) for message in messages] == [
        HumanMessage,
        AIMessage,
        ToolMessage,
        AIMessage,
    ]
    tool_call_message = messages[1]
    assert tool_call_message.tool_calls == [
        {
            "name": "search_rag",
            "args": {"query": "收入趋势", "access_token": "[已脱敏]"},
            "id": "call_history_0_1",
            "type": "tool_call",
        }
    ]
    tool_result_message = messages[2]
    assert tool_result_message.tool_call_id == "call_history_0_1"
    assert tool_result_message.name == "search_rag"
    assert tool_result_message.content == "收入连续三年增长。"
    assert tool_result_message.status == "success"


def test_chat_history_injects_tool_errors_and_ignores_unfinished_calls():
    timeline = [
        {
            "type": "thinking",
            "stage": "tool_start",
            "details": {"tool": "update_note_tool", "tool_call_id": "call-error", "tool_input": {}},
        },
        {
            "type": "thinking",
            "stage": "tool_error",
            "details": {
                "tool": "update_note_tool",
                "tool_call_id": "call-error",
                "error": "笔记不存在",
            },
        },
        {
            "type": "thinking",
            "stage": "tool_start",
            "details": {"tool": "search_notes_tool", "tool_call_id": "still-running", "tool_input": {}},
        },
    ]

    messages = agent_module._build_chat_history(
        [("更新笔记", "更新失败")],
        [timeline],
    )

    tool_messages = [message for message in messages if isinstance(message, ToolMessage)]
    assert len(tool_messages) == 1
    assert tool_messages[0].status == "error"
    assert "工具执行失败：笔记不存在" in tool_messages[0].content


def test_tool_call_id_is_shared_by_start_and_end_events():
    event = {"run_id": "run-1"}
    start_data = {"tool_call_id": "call-1", "input": {"query": "RAG"}}
    end_data = {"tool_call_id": "call-1", "output": "完成"}

    assert agent_module._tool_call_id(event, start_data) == "call-1"
    assert agent_module._tool_call_id(event, end_data) == "call-1"
    assert agent_module._tool_call_id(
        {"run_id": "run-2"},
        {"tool_call": {"id": "call-2"}},
    ) == "call-2"


def test_default_agent_middleware_initializes_with_human_review_tools():
    assert len(agent_module.agent_factory.default_middleware) > 0
    assert "create_note_tool" in agent_module.agent_factory.approval_tools
    assert "delete_note_tool" in agent_module.agent_factory.approval_tools


def test_internal_rag_model_events_are_excluded_from_main_response_stream():
    internal = {
        "event": "on_chat_model_stream",
        "tags": ["internal_rag"],
        "data": {"chunk": SimpleNamespace(content='{"need_retrieval":true}')},
    }
    outer = {
        "event": "on_chat_model_stream",
        "tags": ["agent"],
        "data": {"chunk": SimpleNamespace(content="正常回答")},
    }

    assert agent_module._is_internal_rag_model_event(internal) is True
    assert agent_module._is_internal_rag_model_event(outer) is False


def test_graph_chunk_splitter_uses_configured_separators():
    from app.graph.extraction.chunk_matcher import build_text_chunks

    chunks = build_text_chunks("第一段。\n\n第二段，用于验证图谱切片参数。")

    assert chunks
    assert "第二段" in "".join(chunks)


def test_note_stats_inventory_exposes_follow_up_fields_and_pagination():
    note = SimpleNamespace(
        id="9c8f99c4-05bf-44a0-8bfc-2bdcc4bdb6e1",
        title="周会记录\n第二行",
        category="",
        tags=["项目", "RAG"],
        is_pinned=True,
        updated_at="2026-12-22 10:30:00",
        content="讨论了检索图片展示与工具上下文注入，下一步补齐测试。",
    )

    result = agent_tools_module._format_note_inventory(
        [note],
        total=12,
        page=1,
        page_size=10,
    )

    assert "note_id=9c8f99c4-05bf-44a0-8bfc-2bdcc4bdb6e1" in result
    assert "标题=周会记录 第二行" in result
    assert "分类=未分类" in result
    assert "标签=项目、RAG" in result
    assert "置顶=是" in result
    assert f"内容长度={len(note.content)}字" in result
    assert "还有 2 条未显示" in result
    assert "page=2" in result


def test_note_detail_formatter_returns_full_metadata_and_bounded_content():
    note = SimpleNamespace(
        id="9c8f99c4-05bf-44a0-8bfc-2bdcc4bdb6e1",
        title="检索链路设计",
        category="project",
        tags=["RAG", "笔记"],
        is_pinned=False,
        created_at="2026-12-20 09:00:00",
        updated_at="2026-12-22 10:30:00",
        content="正文内容" * 3001,
    )

    result = agent_tools_module._format_note_detail(note)

    assert "note_id：9c8f99c4-05bf-44a0-8bfc-2bdcc4bdb6e1" in result
    assert "标题：检索链路设计" in result
    assert "分类：project" in result
    assert "标签：RAG、笔记" in result
    assert "创建时间：2026-12-20 09:00:00" in result
    assert "更新时间：2026-12-22 10:30:00" in result
    assert "正文过长，已截断" in result
    assert len(result) < 12300


def test_get_note_by_id_tool_is_registered():
    tool_names = {tool.name for tool in agent_module.agent_factory.default_tools}

    assert "get_note_by_id_tool" in tool_names


def test_non_stream_exception_keeps_steps_defined(monkeypatch):
    def fail_create_agent(**kwargs):
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(agent_module, "get_checkpoint", lambda: None)
    monkeypatch.setattr(agent_module.agent_factory, "create_agent", fail_create_agent)

    result = asyncio.run(agent_module.get_agent_response("hello", user_id="user-1"))

    assert result["steps"] == []
    assert "model unavailable" in result["response"]


@pytest.mark.parametrize(
    "decision",
    [
        {},
        {"type": "unknown"},
        {"type": "approve", "unexpected": True},
        {"type": "edit"},
        {"type": "edit", "edited_action": {"name": "", "args": {}}},
        {"type": "reject", "message": "x" * 2001},
    ],
)
def test_resume_decisions_reject_invalid_structure(decision):
    with pytest.raises(ValidationError):
        chat_module.ResumeRequest(
            session_id="session-1",
            decisions=[decision],
        )


def test_resume_decisions_accept_supported_variants():
    request = chat_module.ResumeRequest(
        session_id="session-1",
        decisions=[
            {"type": "approve"},
            {"type": "reject", "message": "不要执行"},
            {
                "type": "edit",
                "edited_action": {"name": "create_note_tool", "args": {"title": "x"}},
            },
        ],
    )

    assert [decision.type for decision in request.decisions] == [
        "approve",
        "reject",
        "edit",
    ]


def test_query_request_defaults_to_on_demand_retrieval():
    request = QueryRequest(query="hello")

    assert request.pre_retrieval_mode == "on_demand"
    assert request.web_search_enabled is False


def test_system_prompt_allows_on_demand_search_when_pre_retrieval_is_off():
    prompt = agent_module._system_prompt_for_run("", pre_retrieval_enabled=False)

    assert "本轮未启用前置检索" in prompt
    assert "search_rag" in prompt
    assert "{context}" not in prompt


def test_on_demand_mode_skips_pre_retrieval(monkeypatch):
    captured = {}
    rag_started = False

    class UnexpectedRagService:
        async def run(self, *args, **kwargs):
            nonlocal rag_started
            rag_started = True
            raise AssertionError("按需模式不应预先启动 Agentic RAG")

    async def no_pending(session_id, user_id):
        return None

    async def fake_agent_stream(*args, **kwargs):
        captured.update(kwargs)
        yield 'data: {"type":"response","content":"直接回答"}\n\n'
        yield 'data: {"type":"done"}\n\n'

    async def connected():
        return False

    monkeypatch.setattr(chat_module, "AgenticRagService", UnexpectedRagService)
    monkeypatch.setattr(chat_module, "get_active_pending_run_id", no_pending)
    monkeypatch.setattr(chat_module, "get_agent_stream_response", fake_agent_stream)

    response = asyncio.run(
        chat_module.query_stream(
            QueryRequest(query="你好", session_id="session-1"),
            SimpleNamespace(is_disconnected=connected),
            user_id="user-1",
            _=None,
        )
    )
    chunks = asyncio.run(collect_response_chunks(response))
    events = parse_events(chunks)

    assert rag_started is False
    assert events[0]["stage"] == "agent_thinking"
    assert events[0]["details"]["pre_retrieval"] is False
    assert captured["rag_context"] == ""
    assert captured["rag_searched_queries"] == []
    assert captured["pre_retrieval_enabled"] is False
    assert captured["web_search_enabled"] is False
    assert captured["initial_timeline"][0]["stage"] == "agent_thinking"


def test_pre_retrieval_mode_injects_rag_context(monkeypatch):
    captured = {}
    rag_started = False

    class FakeRagService:
        async def run(self, query, user_id, thinking_callback, **kwargs):
            nonlocal rag_started
            rag_started = True
            captured["allow_web_search"] = kwargs.get("allow_web_search")
            return SimpleNamespace(
                context="前置检索证据：年度营收增长。",
                plan=SimpleNamespace(need_retrieval=False, steps=[]),
                answerability=None,
            )

    async def no_pending(session_id, user_id):
        return None

    async def fake_agent_stream(*args, **kwargs):
        captured.update(kwargs)
        yield 'data: {"type":"response","content":"基于证据回答"}\n\n'
        yield 'data: {"type":"done"}\n\n'

    async def connected():
        return False

    monkeypatch.setattr(chat_module, "AgenticRagService", FakeRagService)
    monkeypatch.setattr(chat_module, "get_active_pending_run_id", no_pending)
    monkeypatch.setattr(chat_module, "get_agent_stream_response", fake_agent_stream)

    response = asyncio.run(
        chat_module.query_stream(
            QueryRequest(
                query="营收趋势如何？",
                session_id="session-1",
                pre_retrieval_mode="pre_retrieval",
            ),
            SimpleNamespace(is_disconnected=connected),
            user_id="user-1",
            _=None,
        )
    )
    asyncio.run(collect_response_chunks(response))

    assert rag_started is True
    assert captured["rag_context"] == "前置检索证据：年度营收增长。"
    assert captured["pre_retrieval_enabled"] is True
    assert captured["allow_web_search"] is False


def test_query_pending_guard_runs_before_rag(monkeypatch):
    rag_started = False

    class UnexpectedRagService:
        async def run(self, *args, **kwargs):
            nonlocal rag_started
            rag_started = True
            raise AssertionError("pending 已存在时不应启动 RAG")

    async def active_pending(session_id, user_id):
        return "pending-run"

    async def connected():
        return False

    monkeypatch.setattr(chat_module, "AgenticRagService", UnexpectedRagService)
    monkeypatch.setattr(chat_module, "get_active_pending_run_id", active_pending)

    response = asyncio.run(
        chat_module.query_stream(
            QueryRequest(query="hello", session_id="session-1"),
            SimpleNamespace(is_disconnected=connected),
            user_id="user-1",
            _=None,
        )
    )
    chunks = asyncio.run(
        collect_response_chunks(response)
    )

    assert rag_started is False
    assert parse_events(chunks)[0]["content"] == "PENDING_EXISTS"
    assert response.headers["x-accel-buffering"] == "no"


async def collect_response_chunks(response):
    return [chunk async for chunk in response.body_iterator]


def test_resume_sse_disables_proxy_buffering(monkeypatch):
    async def no_pending(session_id, user_id):
        return None

    async def connected():
        return False

    monkeypatch.setattr(chat_module, "get_active_pending_run_id", no_pending)

    response = asyncio.run(
        chat_module.resume_stream(
            chat_module.ResumeRequest(
                session_id="session-1",
                decisions=[{"type": "approve"}],
            ),
            SimpleNamespace(is_disconnected=connected),
            user_id="user-1",
            _=None,
        )
    )

    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"


@pytest.mark.parametrize("termination", ["generator_close", "disconnect"])
def test_stream_termination_cancels_agent_task(monkeypatch, termination):
    started = asyncio.Event()
    cancelled = asyncio.Event()
    deleted_threads = []
    messages_written = []

    class BlockingAgent:
        async def astream_events(self, inputs, config, version):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
            yield  # pragma: no cover

    class FakeCheckpoint:
        async def adelete_thread(self, run_id):
            deleted_threads.append(run_id)

    async def no_pending(session_id, user_id):
        return None

    async def empty_session(session_id, user_id):
        return {"history": [], "timelines": [], "metadata": {}}

    async def record_message(*args, **kwargs):
        messages_written.append(args)

    async def disconnected():
        return termination == "disconnect" and started.is_set()

    monkeypatch.setattr(agent_module, "get_active_pending_run_id", no_pending)
    monkeypatch.setattr(agent_module, "get_checkpoint", lambda: FakeCheckpoint())
    monkeypatch.setattr(
        agent_module.agent_factory,
        "create_agent",
        lambda **kwargs: BlockingAgent(),
    )
    monkeypatch.setattr(agent_module.sm.session_manager, "get_session", empty_session)
    monkeypatch.setattr(agent_module.sm.session_manager, "add_message", record_message)

    async def scenario():
        stream = agent_module.get_agent_stream_response(
            "hello",
            "session-1",
            "user-1",
            is_disconnected=disconnected,
        )
        await anext(stream)
        await asyncio.wait_for(started.wait(), timeout=1)
        if termination == "generator_close":
            await stream.aclose()
        else:
            with pytest.raises(StopAsyncIteration):
                await asyncio.wait_for(anext(stream), timeout=2)
        await asyncio.wait_for(cancelled.wait(), timeout=1)

    asyncio.run(scenario())

    assert messages_written == []
    assert len(deleted_threads) == 1
