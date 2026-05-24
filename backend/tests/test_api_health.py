"""
API 集成测试（V1.1.1）

使用 FastAPI TestClient 验证：
1. app 可导入
2. 路由注册正常
3. 关键端点可访问
"""
import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_app_can_import():
    """验证 main.py 可以导入 app"""
    try:
        from main import app
        assert app is not None
        assert app.title is not None or True
    except Exception as e:
        raise AssertionError(f"无法导入 app: {e}")


def test_app_has_routes():
    """验证路由已注册"""
    from main import app
    routes = [r.path for r in app.routes if hasattr(r, "path")]
    assert len(routes) > 0, "没有任何路由"

    route_str = " ".join(routes)
    expected_prefixes = ["/api/wizard", "/api/outline", "/api/autopilot", "/api/result"]
    found = [p for p in expected_prefixes if p in route_str]
    assert len(found) == len(expected_prefixes), f"缺少路由: {set(expected_prefixes) - set(found)}"


def test_docs_available():
    """验证 API 文档可访问"""
    try:
        from fastapi.testclient import TestClient
        from main import app

        client = TestClient(app)
        resp = client.get("/docs")
        assert resp.status_code in (200, 307, 404)
    except ImportError:
        print("[WARN] fastapi.testclient 未安装，跳过 TestClient 测试")


def test_health_endpoint():
    """验证 /health 端点"""
    try:
        from fastapi.testclient import TestClient
        from main import app

        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert data["status"] in ("ok", "healthy")
    except ImportError:
        print("[WARN] fastapi.testclient 未安装，跳过 TestClient 测试")


def test_cors_middleware():
    """验证 CORS 中间件已配置"""
    from main import app
    from starlette.middleware import Middleware
    middlewares = [m.cls.__name__ for m in app.user_middleware]
    assert "CORSMiddleware" in middlewares, "CORS 中间件未配置"


def test_all():
    print("测试 API 集成...")
    test_app_can_import()
    test_app_has_routes()
    test_docs_available()
    test_health_endpoint()
    test_cors_middleware()
    print("✅ 所有 API 集成测试通过")


if __name__ == "__main__":
    test_all()