from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.relay import RelayCreateRequest, RelayUpdateRequest
from app.services import relays as relay_service
from app.services.relays import parse_entry_id, parse_relay_id
from app.utils.response import ok

router = APIRouter(prefix="/relays", tags=["admin-relays"])

RelayAdmin = Annotated[AdminUser, Depends(require_permission("relay:manage"))]


@router.get("")
async def list_relays(
    db: DbSession,
    admin: RelayAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    keyword: str | None = Query(default=None, max_length=100),
    visible: str | None = Query(default=None, max_length=10),
    status: str | None = Query(default=None, max_length=20),
) -> dict:
    del admin
    return ok(
        await relay_service.list_relays(
            db,
            page=page,
            page_size=page_size,
            keyword=keyword,
            visible=visible,
            status=status,
        )
    )


@router.post("")
async def create_relay(
    payload: RelayCreateRequest,
    db: DbSession,
    admin: RelayAdmin,
) -> dict:
    return ok(await relay_service.create_relay(db, admin, payload))


@router.get("/{relay_id}")
async def get_relay(
    relay_id: str,
    db: DbSession,
    admin: RelayAdmin,
) -> dict:
    del admin
    return ok(
        await relay_service.get_relay_detail(db, parse_relay_id(relay_id))
    )


@router.put("/{relay_id}")
async def update_relay(
    relay_id: str,
    payload: RelayUpdateRequest,
    db: DbSession,
    admin: RelayAdmin,
) -> dict:
    return ok(
        await relay_service.update_relay(
            db, admin, parse_relay_id(relay_id), payload
        )
    )


@router.delete("/{relay_id}")
async def delete_relay(
    relay_id: str,
    db: DbSession,
    admin: RelayAdmin,
) -> dict:
    del admin
    await relay_service.delete_relay(db, parse_relay_id(relay_id))
    return ok(None)


@router.delete("/{relay_id}/entries/{entry_id}")
async def delete_relay_entry(
    relay_id: str,
    entry_id: str,
    db: DbSession,
    admin: RelayAdmin,
) -> dict:
    del admin
    return ok(
        await relay_service.delete_relay_entry(
            db, parse_relay_id(relay_id), parse_entry_id(entry_id)
        )
    )
