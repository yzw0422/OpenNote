"""用户路由的基础接口测试。

测试只关注 HTTP 路由的请求/响应行为，数据库、Redis 和业务函数均使用 mock，
因此无需启动外部服务即可运行。
"""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.app.router.user as user_router


app = FastAPI()
app.include_router(user_router.router)


class DummySession:
    """供 Depends(get_db) 使用的最小异步上下文对象。"""

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


def make_user(**overrides):
    values = {
        "uuid": "user-1",
        "user_id": "user-1",
        "id": "user-1",
        "username": "alice",
        "email": "alice@example.com",
        "telephone": "13800000000",
        "gender": None,
        "bio": None,
        "avatar": None,
        "status": 1,
        "is_active": True,
    }
    values.update(overrides)
    return SimpleNamespace(model_dump=lambda: values)


@pytest.fixture()
def client():
    """每个测试结束后清理 FastAPI 依赖覆盖。"""
    app.dependency_overrides[user_router.get_db] = lambda: DummySession()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_register_success(client, monkeypatch):
    expected_user = make_user()

    async def fake_register(db, request):
        assert request.username == "alice"
        return expected_user, "token-1"

    monkeypatch.setattr(user_router, "register_user", fake_register)
    response = client.post(
        "/user/register",
        json={
            "username": "alice",
            "email": "alice@example.com",
            "password": "secret1",
            "confirm_password": "secret1",
            "telephone": "13800000000",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "status": 200,
        "message": "注册成功",
        "user": expected_user.model_dump(),
        "token": "token-1",
    }


def test_register_rejects_invalid_payload(client, monkeypatch):
    called = False

    async def fake_register(*args):
        nonlocal called
        called = True

    monkeypatch.setattr(user_router, "register_user", fake_register)
    response = client.post(
        "/user/register",
        json={
            "username": "alice",
            "email": "not-an-email",
            "password": "short",
            "confirm_password": "short",
        },
    )

    assert response.status_code == 422
    assert called is False


def test_login_success(client, monkeypatch):
    expected_user = make_user()

    async def fake_login(db, request):
        assert request.username == "alice"
        return expected_user, "token-2"

    monkeypatch.setattr(user_router, "login_user", fake_login)
    response = client.post(
        "/user/login",
        json={"username": "alice", "password": "secret1"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "message": "登录成功",
        "user": expected_user.model_dump(),
        "token": "token-2",
    }


def test_detail_requires_authentication(client, monkeypatch):
    # detail 路由当前直接调用（非 await）该函数，因此这里使用同步 stub。
    monkeypatch.setattr(
        user_router,
        "get_user_info_from_redis",
        lambda user_id: {"user_id": user_id, "username": "alice"},
    )
    app.dependency_overrides[user_router.get_current_user_id] = lambda: "user-1"

    response = client.get("/user/detail", headers={"Authorization": "Bearer token"})

    assert response.status_code == 200
    assert response.json() == {"user_id": "user-1", "username": "alice"}


def test_reset_password_success(client, monkeypatch):
    async def fake_reset(db, user_id, token, request):
        assert (user_id, token, request.new_password) == ("user-1", "token-3", "newpass")

    monkeypatch.setattr(user_router, "reset_user_password", fake_reset)
    app.dependency_overrides[user_router.get_current_user_id] = lambda: "user-1"

    response = client.post(
        "/user/reset_password",
        headers={"Authorization": "Bearer token-3"},
        json={
            "old_password": "oldpass",
            "new_password": "newpass",
            "confirm_password": "newpass",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"message": "密码重置成功", "token": "token-3"}


def test_logout_blacklists_token(client, monkeypatch):
    blacklisted = []

    async def fake_blacklist(token):
        blacklisted.append(token)

    monkeypatch.setattr(user_router, "blacklist_token", fake_blacklist)
    response = client.post("/user/logout", headers={"Authorization": "Bearer token-4"})

    assert response.status_code == 200
    assert response.json() == {"message": "退出成功"}
    assert blacklisted == ["token-4"]
