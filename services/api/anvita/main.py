import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from .config import get_settings
from .deps import client_ip
from .logging_setup import configure, request_id_var
from .security.ratelimit import hit

log = logging.getLogger("anvita.http")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Opener-Policy": "same-origin",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure()
    db.engine()
    yield
    await db.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Anvita AI API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.env != "production" else None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["authorization", "content-type", "x-workspace-id", "x-request-id"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        request_id_var.set(rid)
        start = time.perf_counter()
        if request.url.path.startswith("/v1/"):
            auth = request.headers.get("authorization", "")
            key = f"api:{auth[-24:]}" if auth else f"ip:{client_ip(request)}"
            allowed, remaining = await hit(key, settings.rate_limit_per_minute)
            if not allowed:
                return JSONResponse({"error": {"code": "rate_limited", "message": "Too many requests"}}, status_code=429, headers={"Retry-After": "60"})
        response = await call_next(request)
        response.headers["X-Request-Id"] = rid
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        if settings.env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        log.info(
            "request",
            extra={"path": request.url.path, "method": request.method, "status": response.status_code, "duration_ms": round((time.perf_counter() - start) * 1000, 1)},
        )
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
        return JSONResponse({"error": detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        errors = [{"field": ".".join(str(x) for x in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse({"error": {"code": "validation_error", "message": "Invalid request", "fields": errors}}, status_code=422)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        log.exception("unhandled error")
        return JSONResponse({"error": {"code": "internal", "message": "Something went wrong", "request_id": request_id_var.get()}}, status_code=500)

    @app.get("/healthz", include_in_schema=False)
    async def healthz():
        return {"ok": True}

    @app.get("/readyz", include_in_schema=False)
    async def readyz():
        async with db.sessionmaker()() as s:
            await s.execute(text("select 1"))
        return {"ok": True}

    from .routers import audit_log, auth, workspace

    for r in (auth.router, workspace.router, audit_log.router):
        app.include_router(r)
    _include_optional(app)
    return app


def _include_optional(app: FastAPI) -> None:
    """Routers owned by later modules; registered when present."""
    import importlib

    for name in ("threads", "approvals", "workers", "catalog", "knowledge", "memory", "policies", "connections", "usage", "notifications", "webhooks"):
        try:
            mod = importlib.import_module(f"anvita.routers.{name}")
        except ModuleNotFoundError as e:
            if e.name == f"anvita.routers.{name}":
                continue
            raise
        app.include_router(mod.router)


app = create_app()
