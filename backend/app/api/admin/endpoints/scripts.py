from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.schemas.script import ScriptCreateRequest, ScriptSaveRequest
from app.services import scripts as script_service
from app.utils.response import ok

router = APIRouter(prefix="/scripts", tags=["admin-scripts"])

ScriptListAdmin = Annotated[AdminUser, Depends(require_permission("script:list"))]
ScriptManageAdmin = Annotated[AdminUser, Depends(require_permission("script:manage"))]


def _parse_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "剧本不存在") from exc


@router.get("")
async def list_scripts(
    db: DbSession,
    admin: ScriptListAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    game_mode: str | None = Query(default=None, alias="gameMode"),
    keyword: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, max_length=20),
    difficulty: str | None = Query(default=None, max_length=20),
) -> dict:
    return ok(
        await script_service.list_scripts(
            db,
            page=page,
            page_size=page_size,
            game_mode=game_mode,
            keyword=keyword,
            status=status,
            difficulty=difficulty,
        )
    )


@router.post("")
async def create_script(
    payload: ScriptCreateRequest,
    db: DbSession,
    admin: ScriptManageAdmin,
) -> dict:
    return ok(await script_service.create_script(db, admin, payload))


@router.get("/{script_id}")
async def get_script(
    script_id: str,
    db: DbSession,
    admin: ScriptListAdmin,
) -> dict:
    return ok(await script_service.get_script_detail(db, _parse_id(script_id)))


@router.put("/{script_id}")
async def save_script(
    script_id: str,
    payload: ScriptSaveRequest,
    db: DbSession,
    admin: ScriptManageAdmin,
) -> dict:
    return ok(
        await script_service.save_script(db, admin, _parse_id(script_id), payload)
    )


@router.post("/{script_id}/publish")
async def publish_script(
    script_id: str,
    db: DbSession,
    admin: ScriptManageAdmin,
) -> dict:
    return ok(await script_service.publish_script(db, admin, _parse_id(script_id)))


@router.post("/{script_id}/offline")
async def offline_script(
    script_id: str,
    db: DbSession,
    admin: ScriptManageAdmin,
) -> dict:
    return ok(await script_service.offline_script(db, admin, _parse_id(script_id)))


@router.delete("/{script_id}")
async def delete_script(
    script_id: str,
    db: DbSession,
    admin: ScriptManageAdmin,
) -> dict:
    await script_service.delete_script(db, admin, _parse_id(script_id))
    return ok({"success": True})
