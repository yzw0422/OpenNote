"""笔记详情查询的租户隔离回归测试。"""

import pytest
from sqlalchemy.dialects import mysql

from app.services.note_service import NoteService


class _EmptyResult:
    def scalar_one_or_none(self):
        return None


class _CapturingSession:
    def __init__(self):
        self.statement = None

    async def execute(self, statement):
        self.statement = statement
        return _EmptyResult()


@pytest.mark.asyncio
async def test_get_note_query_requires_both_note_id_and_current_user():
    db = _CapturingSession()
    service = NoteService()

    result = await service.get_note(db, "note-a", "user-a")
    sql = str(db.statement.compile(dialect=mysql.dialect()))

    assert result is None
    assert "notes.id" in sql
    assert "notes.user_id" in sql
