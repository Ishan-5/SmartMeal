"""SmartMeal FastAPI application — the complete Python backend."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .config import get_settings, production_config_errors
from .logging_utils import log
from .routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    errors = production_config_errors(get_settings())
    if errors:
        raise RuntimeError("Invalid production configuration: " + "; ".join(errors))
    yield


app = FastAPI(title="SmartMeal Python API", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse({"error": detail}, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"error": "Invalid request."}, status_code=400)


@app.middleware("http")
async def response_headers(request: Request, call_next) -> JSONResponse:
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    try:
        response = await call_next(request)
    except Exception:
        log("error", "Unhandled backend error", requestId=request_id, path=request.url.path)
        response = JSONResponse({"error": "Something went wrong."}, status_code=500)
    response.headers.setdefault("x-request-id", request_id)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if get_settings().is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response
