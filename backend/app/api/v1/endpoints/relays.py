from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, OptionalUser, get_token_payload
from app.core.exceptions import AppError
from app.schemas.relay import RelayEntryRequest
from app.services import c_end_relays as relay_service
from app.services.relays import parse_entry_id, parse_relay_id
from app.utils.response import ok

router = APIRouter(prefix="/relays", tags=["relays"])


async def _current_user_id(
    payload: Annotated[dict, Depends(get_token_payload)],
) -> int:
    """仅解析登录用户ID，不提前占用数据库连接，保证写操作排队顺序。"""
    if payload.get("type") != "user":
        raise AppError(40001, "登录凭证无效", http_status=401)
    try:
        return int(payload.get("sub"))
    except (TypeError, ValueError) as exc:
        raise AppError(40001, "登录凭证无效", http_status=401) from exc


@router.get("")
async def list_relays(
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50, alias="pageSize"),
) -> dict:
    return ok(
        await relay_service.list_public_relays(
            db, page=page, page_size=page_size
        )
    )


@router.get("/{relay_id}")
async def relay_detail(
    relay_id: str,
    db: DbSession,
    user: OptionalUser,
) -> dict:
    return ok(
        await relay_service.get_public_relay(
            db, parse_relay_id(relay_id), user
        )
    )


@router.post("/{relay_id}/entries")
async def create_entry(
    relay_id: str,
    payload: RelayEntryRequest,
    db: DbSession,
    user_id: Annotated[int, Depends(_current_user_id)],
) -> dict:
    return ok(
        await relay_service.create_relay_entry(
            db, parse_relay_id(relay_id), user_id, payload.remark, payload.phone
        )
    )


@router.put("/{relay_id}/entries/{entry_id}")
async def update_entry(
    relay_id: str,
    entry_id: str,
    payload: RelayEntryRequest,
    db: DbSession,
    user_id: Annotated[int, Depends(_current_user_id)],
) -> dict:
    return ok(
        await relay_service.update_relay_entry(
            db,
            parse_relay_id(relay_id),
            parse_entry_id(entry_id),
            user_id,
            payload.remark,
            payload.phone,
        )
    )


@router.delete("/{relay_id}/entries/{entry_id}")
async def cancel_entry(
    relay_id: str,
    entry_id: str,
    db: DbSession,
    user_id: Annotated[int, Depends(_current_user_id)],
) -> dict:
    return ok(
        await relay_service.cancel_relay_entry(
            db,
            parse_relay_id(relay_id),
            parse_entry_id(entry_id),
            user_id,
        )
    )
