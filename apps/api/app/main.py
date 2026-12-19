from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.auth.csrf import CSRFMiddleware
from app.auth.router import router as auth_router
from app.catalog import images
from app.catalog.router import admin as catalog_admin_router
from app.catalog.router import public as catalog_public_router
from app.core.errors import AppError
from app.infra import s3


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await s3.ensure_bucket(images.PUBLIC_PREFIX, images.TMP_PREFIX)
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(CSRFMiddleware)
app.include_router(auth_router)
app.include_router(catalog_admin_router)
app.include_router(catalog_public_router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.to_out().model_dump(mode="json"))


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
