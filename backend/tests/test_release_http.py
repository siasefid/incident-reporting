import asyncio
from collections import deque
from pathlib import Path

from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.security import MAX_REQUEST_BODY_BYTES, ReleaseSecurityMiddleware


def test_static_assets_spa_fallback_and_unknown_api_are_distinct(tmp_path: Path):
    frontend = tmp_path / "frontend"
    assets = frontend / "assets"
    assets.mkdir(parents=True)
    (frontend / "index.html").write_text("<main>Incident Reporting Guide</main>")
    (assets / "app.js").write_text("window.releaseAsset = true")
    content = Path(__file__).parents[1] / "app" / "content" / "incident_types.json"
    app = create_app(
        database_path=tmp_path / "reports.sqlite3",
        incident_types_path=content,
        frontend_dist_path=frontend,
    )

    async def perform_requests():
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                return (
                    await client.get("/"),
                    await client.get("/reports/review"),
                    await client.get("/assets/app.js"),
                    await client.get("/api/v1/not-a-route"),
                )

    root, route, asset, unknown_api = asyncio.run(perform_requests())

    assert root.status_code == route.status_code == asset.status_code == 200
    assert "Incident Reporting Guide" in root.text
    assert route.text == root.text
    assert asset.text == "window.releaseAsset = true"
    assert unknown_api.status_code == 404
    assert unknown_api.headers["content-type"].startswith("application/json")
    assert unknown_api.json() == {"detail": "Not Found"}
    for response in (root, route, asset, unknown_api):
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert "default-src 'self'" in response.headers["content-security-policy"]


def test_streamed_body_without_content_length_is_limited_and_secured():
    received = deque(
        [
            {
                "type": "http.request",
                "body": b"x" * (MAX_REQUEST_BODY_BYTES // 2),
                "more_body": True,
            },
            {
                "type": "http.request",
                "body": b"x" * (MAX_REQUEST_BODY_BYTES // 2),
                "more_body": True,
            },
            {"type": "http.request", "body": b"x", "more_body": False},
        ]
    )
    sent = []

    async def receive():
        return received.popleft()

    async def send(message):
        sent.append(message)

    async def unexpected_app(scope, app_receive, app_send):
        raise AssertionError("oversized request reached the application")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/reports",
        "raw_path": b"/api/v1/reports",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "server": ("test", 80),
        "client": ("127.0.0.1", 1234),
    }

    asyncio.run(ReleaseSecurityMiddleware(unexpected_app)(scope, receive, send))

    start = sent[0]
    headers = dict(start["headers"])
    assert start["status"] == 413
    assert b"32 KiB" in sent[1]["body"]
    assert headers[b"x-content-type-options"] == b"nosniff"
    assert headers[b"x-frame-options"] == b"DENY"
    assert b"content-security-policy" in headers


def test_body_limit_rejects_declared_oversize_without_reading_body():
    sent = []

    async def receive():
        raise AssertionError("declared oversized request body was read")

    async def send(message):
        sent.append(message)

    async def unexpected_app(scope, app_receive, app_send):
        raise AssertionError("oversized request reached the application")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/v1/reports",
        "raw_path": b"/api/v1/reports",
        "query_string": b"",
        "headers": [(b"content-length", str(MAX_REQUEST_BODY_BYTES + 1).encode())],
        "server": ("test", 80),
        "client": ("127.0.0.1", 1234),
    }

    asyncio.run(ReleaseSecurityMiddleware(unexpected_app)(scope, receive, send))

    assert sent[0]["status"] == 413
    assert b"content-security-policy" in dict(sent[0]["headers"])


def test_unhandled_application_errors_return_safe_secured_response():
    sent = []

    async def fail(scope, receive, send):
        raise RuntimeError("sensitive internal exception")

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/api/v1/test-error",
        "raw_path": b"/api/v1/test-error",
        "query_string": b"",
        "headers": [],
        "server": ("test", 80),
        "client": ("127.0.0.1", 1234),
    }

    asyncio.run(ReleaseSecurityMiddleware(fail)(scope, receive, send))

    headers = dict(sent[0]["headers"])
    assert sent[0]["status"] == 500
    assert sent[1]["body"] == b'{"detail":"Internal server error."}'
    assert b"sensitive internal exception" not in sent[1]["body"]
    assert headers[b"x-frame-options"] == b"DENY"
    assert b"default-src 'self'" in headers[b"content-security-policy"]
