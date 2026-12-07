"""Agent 流式生命周期的回归测试（不连接 MySQL/Redis/模型服务）。"""

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import ValidationError

TEST_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(TEST_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(TEST_BACKEND_ROOT))

from app.agent import agent as agent_module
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

    async def no_history(session_id, user_id):
        return []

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
    monkeypatch.setattr(agent_module.sm.session_manager, "get_history", no_history)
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
