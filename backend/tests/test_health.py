import asyncio

from httpx import ASGITransport, AsyncClient

from app.main import app


def test_health_returns_ok() -> None:
    async def request_health():
        async with app.router.lifespan_context(app):
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as client:
                return await client.get("/api/v1/health")

    response = asyncio.run(request_health())

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unneeded_api_documentation_routes_are_not_exposed() -> None:
    async def check_routes():
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            return [
                await client.get(path)
                for path in ("/docs", "/redoc", "/openapi.json")
            ]

    responses = asyncio.run(check_routes())
    assert [response.status_code for response in responses] == [404, 404, 404]
