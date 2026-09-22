"""
LanGraph checkpointer 持久化表（自定义MySQL saver）
字段结构对齐官方 sqlite saver 的两张表：
- agent_checkpoints:每个 超步的完整状态快照
- agent_checkpoint_writes: 任务中间写 （含 interrupt/resume 特殊操作）

checkpoint 与 metadata 序列化为字节后存入BLOB列。
"""
from sqlalchemy import Integer,LargeBinary,String
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.orm import mapped_column,Mapped
from app.models.Base import Base

class AgentCheckpointer(Base):
    __tablename__ = "agent_checkpoints"
    thread_id :Mapped[str]=mapped_column(String(255), primary_key=True,index=True)
    checkpoint_ns:Mapped[str]=mapped_column(String(255), primary_key=True,default="")
    checkpoint_id :Mapped[str]=mapped_column(String(64), primary_key=True)
    parent_checkpoint_id :Mapped[str]=mapped_column(String(64), nullable=True)
    type :Mapped[str]=mapped_column(String(64), nullable=True)
    checkpoint :Mapped[bytes]=mapped_column(LargeBinary().with_variant(LONGBLOB(),"mysql"))
    metadata_ :Mapped[bytes]=mapped_column(LargeBinary().with_variant(LONGBLOB(),"mysql"),name="metadata")

class AgentCheckpointWrite(Base):
    __tablename__ = "agent_checkpoint_writes"
    thread_id :Mapped[str]=mapped_column(String(255), primary_key=True)
    checkpoint_ns :Mapped[str]=mapped_column(String(255), primary_key=True,default="")
    checkpoint_id :Mapped[str]=mapped_column(String(64), primary_key=True)
    task_id :Mapped[str]=mapped_column(String(64), primary_key=True)
    idx :Mapped[int]=mapped_column(Integer, primary_key=True)
    channel :Mapped[str]=mapped_column(String(255), nullable=False)
    type :Mapped[str]=mapped_column(String(64), nullable=True)
    value:Mapped[bytes]=mapped_column(LargeBinary().with_variant(LONGBLOB(),"mysql"))
