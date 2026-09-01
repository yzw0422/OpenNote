from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.logger_handler import logger
from backend.app.core.settings import settings

ASYNC_DATABASE_URL = (
    f"mysql+aiomysql://{settings.MYSQL_USER}:{settings.MYSQL_PASSWORD}"
    f"@{settings.MYSQL_HOST}:{settings.MYSQL_PORT}"
    f"/{settings.MYSQL_DATABASE}?charset=utf8"
)

async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    pool_size=10,
    max_overflow=10,
    echo=False,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

_MYSQL_TYPE_MAP = {
    "String": lambda col: f"VARCHAR({col.type.length or 255})",
    "Text": lambda col: "TEXT",
    "Boolean": lambda col: "TINYINT(1) NOT NULL DEFAULT 0",
    "Integer": lambda col: "INT",
    "Float": lambda col: "DOUBLE",
    "JSON": lambda col: "JSON",
    "DateTime": lambda col: "DATETIME",
}
def _get_mysql_type_ddl(col):
    type_name = type(col.type).__name__
    mapper = _MYSQL_TYPE_MAP.get(type_name)
    if mapper:
        return mapper(col)
    return "TEXT"

#TODO
async def _migrate_columns(conn):
    """检查所有已注册的表，自动补全缺失的列"""
    def _check(sync_conn):
        inspector = inspect(sync_conn)
        existing_tables = inspector.get_table_names()


#TODO
async def init_db():
    pass

#依赖项
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

        finally:
            await session.close()

#TODO 创建测试用户admin
async def seed_test_user():
    pass

async def check_mysql_connection():

    try:
        async with async_engine.connect() as conn:
            await conn.execute("select 1")
        return True
    except Exception as e:
        logger.error(f"Mysql连接失败:{e}")
        return False