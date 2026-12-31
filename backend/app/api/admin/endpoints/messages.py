from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.models import AdminUser
from app.schemas.message import MessagePushRequest, MessageTemplateUpdateRequest
from app.services import messages as message_service
from app.utils.response import ok

router = APIRouter(prefix="/messages", tags=["admin-messages"])
MessageAdmin = Annotated[AdminUser, Depends(require_permission("message:manage"))]


@router.get("/templates")
async def message_templates(db: DbSession, admin: MessageAdmin) -> dict:
    return ok({"list": await message_service.get_admin_templates(db)})


@router.put("/templates/{code}")
async def update_message_template(
    code: str,
    payload: MessageTemplateUpdateRequest,
    db: DbSession,
    admin: MessageAdmin,
) -> dict:
    data = payload.model_dump(exclude_unset=True)
    return ok(await message_service.update_admin_template(db, code, data))


@router.get("/recipients")
async def message_recipients(
    db: DbSession,
    admin: MessageAdmin,
    activity_id: str = Query(alias="activityId"),
    session_id: str | None = Query(default=None, alias="sessionId"),
    statuses: str | None = Query(default=None),
) -> dict:
    status_list = (
        [item.strip() for item in statuses.split(",") if item.strip()]
        if statuses
        else ["approved", "checked_in"]
    )
    return ok(
        await message_service.get_recipients(
            db,
            admin,
            activity_id,
            session_id=session_id,
            statuses=status_list,
        )
    )


@router.post("/push")
async def push_message(
    payload: MessagePushRequest,
    db: DbSession,
    admin: MessageAdmin,
) -> dict:
    return ok(
        await message_service.push_manual_message(
            db,
            admin,
            payload.activityId,
            payload.sessionId,
            list(payload.statuses),
            payload.content,
            user_ids=payload.userIds,
            activity_name=payload.activityName,
            start_time=payload.startTime,
            location=payload.location,
        )
    )


@router.get("/records")
async def message_records(
    db: DbSession,
    admin: MessageAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    activity_id: str | None = Query(default=None, alias="activityId"),
    message_type: str | None = Query(default=None, alias="messageType"),
) -> dict:
    return ok(
        await message_service.list_message_records(
            db,
            admin,
            page,
            page_size,
            activity_id=activity_id,
            message_type=message_type,
        )
    )
