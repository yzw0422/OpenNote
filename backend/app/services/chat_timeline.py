"""聊天事件时间线：统一记录 SSE 事件顺序并转换为可持久化 JSON。"""

import json
from typing import Any


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def append_timeline_event(timeline: list[dict], event: dict) -> None:
    """按到达顺序追加事件；连续回答块合并，避免每个 token 占一条记录。"""
    event_type = event.get("type")
    if event_type not in {"thinking", "response"}:
        return

    if event_type == "response":
        content = str(event.get("content") or "")
        if not content:
            return
        if timeline and timeline[-1].get("type") == "response":
            timeline[-1]["content"] += content
            return

    item: dict[str, Any] = {
        "seq": len(timeline) + 1,
        "type": event_type,
    }
    for key in ("stage", "content", "details"):
        if key in event and event[key] is not None:
            item[key] = event[key]
    timeline.append(_json_safe(item))
