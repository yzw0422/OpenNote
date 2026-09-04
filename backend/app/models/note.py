from sqlalchemy.orm import DeclarativeBase,Mapped,mapped_column
from sqlalchemy import String,Text,DateTime,Boolean,JSON
from datetime import datetime
from sqlalchemy.sql import func
from backend.app.models.Base import Base
class Note(Base):
    __tablename__ = "notes"

    id : Mapped[str] = mapped_column(String(36), primary_key=True,comment="UUID")
    user_id : Mapped[str] = mapped_column(String(36),index=True,nullable=False)
    title : Mapped[str] = mapped_column(String(255),nullable=False,comment="笔记标题")
    content : Mapped[str] = mapped_column(Text, nullable=False,comment="Markdown原文")

    tags : Mapped[list[str]] = mapped_column(JSON, name="tags",nullable=False,comment='标签列表 ["AI", "FastAPI"]')

    category : Mapped[str] = mapped_column(String(32),comment="分类 work/study/life/project")

    is_pinned : Mapped[bool] = mapped_column(Boolean, nullable=False, comment="是否置顶")

    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),insert_default=func.now())

    updated_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),onupdate=func.now())
