"""知识库文档解析状态映射测试。"""

import pytest

from app.rag.vector_store import _document_processing_status


@pytest.mark.parametrize(
    ("chunk_count", "task_status", "task_error", "expected"),
    [
        (3, "completed", None, ("completed", None)),
        (0, None, None, ("pending", None)),
        (0, "pending", None, ("pending", None)),
        (0, "running", None, ("processing", None)),
        (0, "pending", "抽取失败，待重试", ("pending", None)),
        (0, "failed", "模型不可用", ("failed", "模型不可用")),
        (0, "completed", None, ("failed", "文档解析任务已结束，但未生成可检索分块")),
    ],
)
def test_document_processing_status(
    chunk_count,
    task_status,
    task_error,
    expected,
):
    assert _document_processing_status(chunk_count, task_status, task_error) == expected
