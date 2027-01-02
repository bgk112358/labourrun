import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.admin.router import admin_router
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import setup_logging
from app.core.middleware import OperationLogMiddleware, TraceIdMiddleware
from app.db.session import SessionLocal, dispose_engine
from app.services import buzzer as buzzer_service
from app.services.admin_auth import bootstrap_admin
from app.services.c_end_script_rooms import expire_overdue_rooms
from app.services.messages import run_auto_reminders
from app.utils.response import ok

logger = logging.getLogger(__name__)


async def _expire_script_rooms_loop() -> None:
    while True:
        try:
            await asyncio.sleep(30)
            async with SessionLocal() as session:
                expired = await expire_overdue_rooms(session)
                if expired:
                    logger.info("auto closed %s overdue script rooms", expired)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("script room auto-expire loop failed")


async def _auto_reminder_loop() -> None:
    while True:
        try:
            await asyncio.sleep(20)
            async with SessionLocal() as session:
                sent = await run_auto_reminders(session)
                if sent:
                    logger.info("sent %s activity reminder messages", sent)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("activity auto-reminder loop failed")


async def _buzzer_expire_loop() -> None:
    while True:
        try:
            await buzzer_service.process_expired_tasks()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("buzzer expire loop failed")
        await asyncio.sleep(0.5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    if settings.is_prod and settings.jwt_secret == "dev-only-change-me":
        logger.warning("JWT_SECRET 使用开发默认值，生产环境必须修改")
    logger.info(
        "starting %s %s env=%s",
        settings.app_name,
        settings.app_version,
        settings.app_env,
    )
    try:
        async with SessionLocal() as session:
            await bootstrap_admin(session)
    except Exception:
        logger.exception("admin bootstrap failed")
    expire_task = asyncio.create_task(_expire_script_rooms_loop())
    reminder_task = asyncio.create_task(_auto_reminder_loop())
    buzzer_task = asyncio.create_task(_buzzer_expire_loop())
    try:
        yield
    finally:
        expire_task.cancel()
        reminder_task.cancel()
        buzzer_task.cancel()
        for task in (expire_task, reminder_task, buzzer_task):
            try:
                await task
            except asyncio.CancelledError:
                pass
        await dispose_engine()
        logger.info("shutdown complete")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="微信活动报名小程序后端",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Trace-Id"],
)
app.add_middleware(TraceIdMiddleware)
app.add_middleware(OperationLogMiddleware)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(api_router, prefix=settings.api_v1_prefix)
app.include_router(admin_router, prefix=settings.admin_api_prefix)

upload_dir = Path(settings.upload_dir).resolve()
upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"service": settings.app_name, "docs": "/docs"}


@app.get("/health", tags=["system"])
async def health() -> dict:
    return ok(
        {
            "status": "ok",
            "version": settings.app_version,
            "env": settings.app_env,
        }
    )
