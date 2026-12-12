"""Maruti FabriScan - Main FastAPI Application.
Specification: MSIL-FS-SRS-2026-V1.0.
Edge-Accelerated Automated Optical Inspection Backend.
"""

import time
import uuid
from pathlib import Path
from fastapi import FastAPI, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.lifecycle import lifespan
from app.core.logging import request_id_ctx, logger
from app.core.exceptions import FabriScanException
from app.api.router import api_router
from app.websocket.rejection import router as ws_rejection_router

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Edge Automated Optical Inspection (AOI) Industrial Backend for Maruti Suzuki India Limited.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    """Assigns unique correlation request_id and measures execution latency."""
    req_id = request.headers.get("X-Request-ID", f"req-{uuid.uuid4().hex[:12]}")
    token = request_id_ctx.set(req_id)
    start_time = time.time()

    try:
        response = await call_next(request)
        duration_ms = round((time.time() - start_time) * 1000, 2)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = str(duration_ms)
        response.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
        return response
    finally:
        request_id_ctx.reset(token)


# Exception Handlers ensuring consistent Error Envelopes conforming to Backend.md Section 84
@app.exception_handler(FabriScanException)
async def fabriscan_exception_handler(request: Request, exc: FabriScanException):
    req_id = request_id_ctx.get()
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "request_id": req_id,
                "details": exc.details
            }
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    req_id = request_id_ctx.get()
    errors = []
    sanitized_errors = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", []))
        msg = str(err.get("msg", "Validation error"))
        errors.append(f"{loc}: {msg}")
        sanitized_errors.append({
            "loc": [str(p) for p in err.get("loc", [])],
            "msg": msg,
            "type": str(err.get("type", ""))
        })

    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "; ".join(errors),
                "request_id": req_id,
                "details": {"validation_errors": sanitized_errors}
            }
        }
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    req_id = request_id_ctx.get()
    detail = exc.detail
    code = "HTTP_ERROR"
    msg = str(detail)
    if isinstance(detail, dict):
        code = detail.get("code", code)
        msg = detail.get("message", msg)

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": code,
                "message": msg,
                "request_id": req_id
            }
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    req_id = request_id_ctx.get()
    logger.exception("Unhandled server exception: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal server error occurred",
                "request_id": req_id
            }
        }
    )


# Include Routers
app.include_router(api_router)
app.include_router(ws_rejection_router)

# A production frontend build is served by the same local FastAPI process.
# This makes the supported USB deployment same-origin and avoids a separate
# web server or internet dependency. During development Vite remains separate.
_frontend_dist = Path(__file__).resolve().parents[2] / "Frontend" / "dist"
_frontend_dist = _frontend_dist.resolve()
if (_frontend_dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=_frontend_dist / "assets"), name="frontend-assets")

    @app.get("/{frontend_path:path}", include_in_schema=False)
    async def frontend_fallback(frontend_path: str):
        candidate = (_frontend_dist / frontend_path).resolve()
        if candidate.is_relative_to(_frontend_dist) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_frontend_dist / "index.html")
