"""图谱实体抽取的回归测试。"""

import pytest

from app.graph.extraction.entity_extractor import extract_entities
from app.graph.services.graph_service import document_body_from_payload


class FakeMessage:
    def __init__(self, content: str):
        self.content = content


class EmptyThenUsefulModel:
    def __init__(self):
        self.prompts: list[str] = []

    def bind(self, **_kwargs):
        return self

    async def ainvoke(self, messages):
        self.prompts.append(messages[0].content)
        if len(self.prompts) == 1:
            return FakeMessage('{"entities": [], "relations": []}')
        return FakeMessage(
            '{"entities": ['
            '{"name": "南山", "type": "place", "aliases": [], '
            '"description": "选址报告中的目标区域", "mentions": ["南山店铺选址示例"]}, '
            '{"name": "ScaleCity", "type": "tech", "aliases": [], '
            '"description": "报告中使用的数据来源", "mentions": ["ScaleCity 1km 动态数据"]}'
            '], "relations": ['
            '{"source": "南山", "target": "ScaleCity", "relation_type": "使用数据"}'
            "]}"
        )


def test_document_body_is_built_from_chunks():
    payload = {
        "chunks": [
            {"text": "南山店铺选址示例"},
            {"text": "ScaleCity 提供人口与消费数据"},
            {"page": 1},
        ]
    }

    assert document_body_from_payload(payload) == (
        "南山店铺选址示例\n\nScaleCity 提供人口与消费数据"
    )


@pytest.mark.asyncio
async def test_entity_search_cypher_has_valid_spacing_and_user_scope():
    from app.graph.storage.neo4j_graph_store import Neo4jGraphStore

    store = object.__new__(Neo4jGraphStore)
    captured: dict = {}

    async def fake_run(query, params):
        captured["query"] = query
        captured["params"] = params
        return []

    store._run = fake_run
    result = await store.search_entities("user-1", "南山", 10)

    assert result == []
    assert "AND (" in captured["query"]
    assert ") RETURN e LIMIT $limit" in captured["query"]
    assert "ANDtoLower" not in captured["query"]
    assert captured["params"] == {"user_id": "user-1", "query": "南山", "limit": 10}


@pytest.mark.asyncio
async def test_empty_first_result_retries_with_specific_prompt(monkeypatch):
    monkeypatch.setattr(
        "app.graph.extraction.entity_extractor.load_prompt",
        lambda name: f"{name}:{{title}}:{{content}}",
    )
    model = EmptyThenUsefulModel()

    result = await extract_entities("南山店铺选址示例", "正文包含南山与 ScaleCity 数据。", model)

    assert [entity.name for entity in result.entities] == ["南山", "ScaleCity"]
    assert result.relations[0].source == "南山"
    assert len(model.prompts) == 2
    assert "entity_extraction_retry_prompt" in model.prompts[1]
