from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.config import settings
from app.utils.response import ok

router = APIRouter(tags=["system"])


@router.get("/health")
async def health() -> dict:
    return ok(
        {
            "status": "ok",
            "version": settings.app_version,
            "env": settings.app_env,
        }
    )


@router.get("/health/db")
async def health_db(db: DbSession) -> dict:
    await db.execute(text("SELECT 1"))
    return ok({"status": "ok", "database": "ok"})
