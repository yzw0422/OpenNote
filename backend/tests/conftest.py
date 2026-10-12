"""测试环境初始化。"""

import sys
import types
from pathlib import Path


# 允许从项目根目录或 backend 目录执行 pytest。
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# 导入路由时，生产配置会立即创建 MySQL(aiomysql) 引擎；接口测试不需要真实数据库，
# 预先提供最小 db_config 模块，避免测试环境必须安装/启动 MySQL 驱动。
if "backend.app.db.db_config" not in sys.modules:
    db_config_stub = types.ModuleType("backend.app.db.db_config")

    async def get_db():
        yield None

    db_config_stub.get_db = get_db
    db_config_stub.AsyncSessionLocal = None
    sys.modules["backend.app.db.db_config"] = db_config_stub


# 当前开发环境可能未安装生产依赖（python-jose/passlib/shortuuid）。路由层测试将
# 这些业务实现全部 mock，因此仅提供可导入的占位函数即可。
if "backend.app.utils.auth_utils" not in sys.modules:
    auth_stub = types.ModuleType("backend.app.utils.auth_utils")

    async def get_current_user_id():
        return "test-user"

    def get_user_info_from_redis(user_id):
        return None

    async def blacklist_token(token):
        return None

    auth_stub.get_current_user_id = get_current_user_id
    auth_stub.get_user_info_from_redis = get_user_info_from_redis
    auth_stub.blacklist_token = blacklist_token
    sys.modules["backend.app.utils.auth_utils"] = auth_stub

if "backend.app.services.user" not in sys.modules:
    curd_stub = types.ModuleType("backend.app.services.user")

    async def _not_implemented(*args, **kwargs):
        raise AssertionError("业务函数应在测试中被 monkeypatch")

    curd_stub.register_user = _not_implemented
    curd_stub.login_user = _not_implemented
    curd_stub.reset_user_password = _not_implemented
    curd_stub.refresh_token_ = _not_implemented
    curd_stub.update_user = _not_implemented
    sys.modules["backend.app.services.user"] = curd_stub

if "shortuuid" not in sys.modules:
    shortuuid_stub = types.ModuleType("shortuuid")
    shortuuid_stub.uuid = lambda: "test-file-id"
    sys.modules["shortuuid"] = shortuuid_stub
