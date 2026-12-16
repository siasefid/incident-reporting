from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import settings
from app.db.database import initialize_database
from app.security import ReleaseSecurityMiddleware
from app.static import SPAStaticFiles

_API_FALLBACK_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


def create_app(
    database_path: Path | None = None,
    incident_types_path: Path | None = None,
    frontend_dist_path: Path | None = None,
) -> FastAPI:
    selected_database_path = database_path or settings.database_path
    selected_content_path = incident_types_path or settings.incident_types_path
    selected_frontend_path = frontend_dist_path or settings.frontend_dist_path

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        initialize_database(selected_database_path)
        yield

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    application.state.database_path = selected_database_path
    application.state.incident_types_path = selected_content_path
    application.state.frontend_dist_path = selected_frontend_path
    application.include_router(router, prefix="/api/v1")

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request,
        error: RequestValidationError,
    ) -> JSONResponse:
        details = [
            {
                "loc": list(item.get("loc", ())),
                "msg": item.get("msg", "Invalid value."),
                "type": item.get("type", "value_error"),
            }
            for item in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    async def api_not_found(_: Request) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "Not Found"})

    if (selected_frontend_path / "index.html").is_file():
        application.add_api_route(
            "/api",
            api_not_found,
            methods=_API_FALLBACK_METHODS,
            include_in_schema=False,
        )
        application.add_api_route(
            "/api/{path:path}",
            api_not_found,
            methods=_API_FALLBACK_METHODS,
            include_in_schema=False,
        )
        application.mount(
            "/",
            SPAStaticFiles(directory=str(selected_frontend_path), html=True),
            name="frontend",
        )
        application.add_middleware(ReleaseSecurityMiddleware)

    return application


app = create_app()
