from datetime import datetime
from sqlalchemy.sql import func
from sqlalchemy import Column, String, DateTime, Integer, JSON, ForeignKey,Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


from app.models.Base import Base
class ChatSession(Base):
    __tablename__ = 'chat_sessions'
    id : Mapped[str] = mapped_column(String(64), primary_key=True,index=True)

    user_id : Mapped[str] = mapped_column(String(36), nullable=False,index=True)

    title : Mapped[str] = mapped_column(String(255), default="新的对话")

    pending_run_id : Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    metadata_ : Mapped[dict] = mapped_column(JSON, name="metadata", default=dict)

    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),insert_default=func.now())

    updated_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),onupdate=func.now())

    #关系
    messages = relationship("ChatMessage",back_populates="session",cascade="all,delete-orphan")

class ChatMessage(Base):
    __tablename__ = 'chat_messages'
    id : Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)

    session_id : Mapped[str] = mapped_column(String(64), ForeignKey("chat_sessions.id"))

    role : Mapped[str] = mapped_column(String(32), nullable=False)

    content : Mapped[str] = mapped_column(Text, nullable=False)

    metadata_ : Mapped[dict] = mapped_column(JSON, name="metadata", default=dict)

    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),insert_default=func.now())

    session = relationship("ChatSession",back_populates="messages")
