"""知识图谱ORM 模型（全部带 user_id 隔离）"""


from sqlalchemy import JSON, Boolean, String, DateTime, UniqueConstraint, Text, Float,Integer
from sqlalchemy.orm import mapped_column,Mapped
from sqlalchemy.sql import func
from sqlalchemy.dialects import mysql
from app.models.Base import Base
from datetime import datetime


class GraphEntityType(Base):
    __tablename__ = "graph_entity_types"

    id :Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")
    user_id :Mapped[str] = mapped_column(String(36),comment="NULL=系统用户,非NULL=用户用户")
    name :Mapped[str] = mapped_column(String(50), nullable=False,comment="实体类型名称")
    display_name :Mapped[str] = mapped_column(String(50), nullable=False,comment="实体类型显示名称")
    color :Mapped[str] = mapped_column(String(50), nullable=False,comment="实体类型颜色")
    icon :Mapped[str] = mapped_column(String(50), nullable=True,comment="实体类型图标")
    is_system :Mapped[bool] = mapped_column(Boolean, nullable=False,comment="是否系统预制")
    created_at :Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at :Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),onupdate=func.now())


class GraphEntity(Base):
    __tablename__ = 'graph_entities'
    __table_args__ = (
        UniqueConstraint('user_id','name',name="uq_graph_entity_user_name"),
    )

    id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")
    user_id : Mapped[str] = mapped_column(String(36),nullable=False)
    name: Mapped[str] = mapped_column(String(50),nullable=False,comment="规范化名")
    display_name : Mapped[str] = mapped_column(String(50), nullable=False,comment="展示名称")
    type_id : Mapped[str] = mapped_column(String(36), nullable=False,comment="关联 graph_entity_types.id,空=未分类")
    description : Mapped[str] = mapped_column(Text, nullable=True,comment="实体描述")
    aliases : Mapped[str] = mapped_column(JSON, default=list,comment="实体别名")
    confidence : Mapped[float] = mapped_column(Float,default=0.0,comment="置信度")
    source_note_ids : Mapped[str] = mapped_column(JSON, default=list,comment="来源笔记ID列表")
    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),onupdate=func.now())

class GraphRelation(Base):
   __tablename__ = 'graph_relations'

   id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")
   user_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   source_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   target_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   relation_type : Mapped[str] = mapped_column(String(50), nullable=False,comment="关系类型")
   properties : Mapped[str] = mapped_column(JSON, default=dict,comment="关系属性")
   confidence : Mapped[float] = mapped_column(Float,default=0.0,comment="置信度")
   source_note_ids : Mapped[str] = mapped_column(String(36), nullable=False,comment="来源笔记UUID或者 md5(null=手动创建，不被自动清理)")
   source_type : Mapped[str] = mapped_column(String(10), nullable=False,comment="note/doc(null=手动创建，不被自动清理)")
   created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
   updated_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),onupdate=func.now())

class GraphEntityEdge(Base):
   __tablename__ = 'graph_entity_edges'

   id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")
   user_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   entity_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   note_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True,comment="笔记UUID或者 md5")
   source_type : Mapped[str] = mapped_column(String(10), nullable=False,comment="note/doc(null=手动创建，不被自动清理)",server_default="note")
   mention_count : Mapped[int] = mapped_column(Integer,default=0,comment="提及次数")

   context : Mapped[str] = mapped_column(JSON, default=list,comment="提及证据片段列表")
   created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GraphNoteEdge(Base):
   __tablename__ = 'graph_note_edges'

   id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")
   user_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   source_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   target_note_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   kind : Mapped[str] = mapped_column(String(20),default="wiki",nullable=False,index=True,comment="边类型")
   created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GraphExtractLog(Base):
   __tablename__ = 'graph_extract_logs'

   # 唯一键含 source_type：note 用笔记 UUID、doc 用 md5，同用户两命名空间各行其是；
   # 旧库需手动迁移：ALTER TABLE graph_extract_logs DROP INDEX uq_graph_extract_user_note,
   #   ADD UNIQUE KEY uq_graph_extract_user_note_type (user_id, note_id, source_type)

   __table_args__ = (
        UniqueConstraint('user_id','note_id','source_type',name="uq_graph_extract_user_note_type"),
   )

   id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")

   user_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
   note_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True,comment="笔记UUID或者 md5")
   source_type : Mapped[str] = mapped_column(String(10), nullable=False,comment="note/doc(null=手动创建，不被自动清理)",server_default="note")
   content_hash : Mapped[str] = mapped_column(String(64), nullable=False,comment="内容哈希值")
   status : Mapped[str] = mapped_column(String(20), nullable=False,comment="pending/success/failed",server_default="pending")

   new_count : Mapped[int] = mapped_column(Integer,default=0,comment="新增次数",nullable=False)
   update_count : Mapped[int] = mapped_column(Integer,default=0,comment="更新次数",nullable=False)
   error_message : Mapped[str] = mapped_column(Text, nullable=True,comment="错误信息")
   triggered_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True,comment="触发时间",server_default=func.now())
   finished_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True,comment="完成时间")


class GraphDoc(Base):
    __tablename__ = 'graph_docs'

    id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="文档 MD5")
    user_id : Mapped[str] = mapped_column(String(36),primary_key=True,index=True)
    filename : Mapped[str] = mapped_column(String(255),nullable=False)
    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GraphBuildTask(Base):
    __tablename__ = 'graph_build_tasks'
    """图谱构建任务表：worker 异步消费（pending → running → completed/failed）。
        payload 为 JSON 字符串：笔记 {"text": 正文}；文档 {"chunks": [{text, page?, image_paths?}]}
        或 {"text": 全文}（无预切切片时由 worker 兜底现切）。
        run_token 为认领令牌：worker 认领时生成并写入，执行方在写图谱数据与回写状态前
        校验令牌未被替换——期间任务被重新入队（编辑触发/force）则旧执行自愿中止，
        防止旧内容抽取结果覆盖新任务。
    """
    __table_args__ = (
        UniqueConstraint("user_id","source_type","source_id",name="uq_graph_build_user_source"),
    )

    id : Mapped[str] = mapped_column(String(36), primary_key=True, column_name="UUId")
    user_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
    source_id : Mapped[str] = mapped_column(String(36),nullable=False,index=True)
    source_type : Mapped[str] = mapped_column(String(10), nullable=False,comment="note/doc(null=手动创建，不被自动清理)")
    title : Mapped[str] = mapped_column(String(255),nullable=False,comment="笔记标题或者文档名称")
    content_hash : Mapped[str] = mapped_column(String(64), nullable=False,comment="内容哈希值")
    payload : Mapped[str] = mapped_column(Text().with_variant(mysql.LONGTEXT(),"mysql"),nullable=False)
    status : Mapped[str] = mapped_column(String(20), nullable=False,comment="pending/running/success/failed",server_default="pending")
    attempts : Mapped[int] = mapped_column(Integer,default=0,comment="尝试次数",nullable=False)
    force : Mapped[bool] = mapped_column(Boolean,default=False,comment="是否强制执行",nullable=False)
    run_token : Mapped[str] = mapped_column(String(36),nullable=True,comment="当前认领令牌（worker 生成;重入队后旧令牌失效）")
    error_message : Mapped[str] = mapped_column(Text, nullable=True,comment="错误信息")
    created_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at : Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(),onupdate=func.now())
