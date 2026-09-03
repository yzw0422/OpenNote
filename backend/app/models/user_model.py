import uuid as _uuid

from sqlalchemy import Boolean,DateTime,Column,String,Integer,Text
from sqlalchemy.sql import func
from sqlalchemy.orm import Mapped,mapped_column,DeclarativeBase
from datetime import datetime
def generate_uuid():
    return _uuid.uuid4().hex[:24]


class UserStatusChoice:
    LOCKED = 2
    ACTIVE = 1
    DISABLED = 0

from backend.app.models.Base import Base
class User(Base):
    __tablename__ = "users_service"

    uuid : Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    username : Mapped[str] = mapped_column(String(255), nullable=False)
    email : Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    telephone : Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password : Mapped[str] = mapped_column(String(255), nullable=False)
    is_active : Mapped[bool] = mapped_column(Boolean, default=False)
    status : Mapped[int] = mapped_column(Integer, default=UserStatusChoice.DISABLED)
    gender : Mapped[int] = mapped_column(Integer, nullable=True)
    bio: Mapped[str] = mapped_column(Text, nullable=True)
    avatar: Mapped[str] = mapped_column(String(255), nullable=True)
    data_joined : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),insert_default=func.now())
    last_login : Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)



