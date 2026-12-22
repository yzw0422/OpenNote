"""聊天事件时间线持久化格式测试。"""

from app.services.chat_timeline import append_timeline_event


def test_timeline_preserves_event_order_and_merges_response_chunks():
    timeline = []

    append_timeline_event(
        timeline,
        {"type": "thinking", "stage": "agentic_plan", "content": "规划检索"},
    )
    append_timeline_event(
        timeline,
        {
            "type": "thinking",
            "stage": "tool_start",
            "content": "正在调用 search_rag",
            "details": {"tool": "search_rag", "tool_call_id": "call-1"},
        },
    )
    append_timeline_event(timeline, {"type": "response", "content": "根据"})
    append_timeline_event(timeline, {"type": "response", "content": "文档，"})
    append_timeline_event(
        timeline,
        {
            "type": "thinking",
            "stage": "tool_end",
            "content": "search_rag 已完成",
            "details": {"tool": "search_rag", "tool_call_id": "call-1"},
        },
    )
    append_timeline_event(timeline, {"type": "response", "content": "最终回答。"})

    assert [event["seq"] for event in timeline] == [1, 2, 3, 4, 5]
    assert [event["type"] for event in timeline] == [
        "thinking",
        "thinking",
        "response",
        "thinking",
        "response",
    ]
    assert timeline[2]["content"] == "根据文档，"


def test_timeline_serializes_non_json_tool_details():
    class CustomValue:
        def __str__(self):
            return "custom"

    timeline = []
    append_timeline_event(
        timeline,
        {
            "type": "thinking",
            "stage": "tool_end",
            "content": "完成",
            "details": {"tool": "demo", "custom": CustomValue()},
        },
    )

    assert timeline[0]["details"]["custom"] == "custom"


def test_timeline_persists_retrieved_image_references_for_history():
    timeline = []
    append_timeline_event(
        timeline,
        {
            "type": "thinking",
            "stage": "local_retriever",
            "content": "Retrieving local evidence.",
            "details": {
                "status": "evidence",
                "results": [
                    {
                        "title": "年度报告.pdf",
                        "images": [
                            {
                                "url": "/knowledge/image/abc/p6_i0.png",
                                "document": "年度报告.pdf",
                                "page": 7,
                            }
                        ],
                    }
                ],
            },
        },
    )

    assert timeline[0]["details"]["results"][0]["images"] == [
        {
            "url": "/knowledge/image/abc/p6_i0.png",
            "document": "年度报告.pdf",
            "page": 7,
        }
    ]
