from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import AdminUser, OperationLog, User


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


async def list_operation_logs(
    session: AsyncSession,
    page: int,
    page_size: int,
    keyword: str | None = None,
    action: str | None = None,
    operator_id: str | None = None,
) -> dict[str, Any]:
    if page < 1 or page_size < 1 or page_size > 100:
        raise AppError(40003, "分页参数不合法")
    filters = []
    if keyword:
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                OperationLog.action.like(token),
                OperationLog.target_type.like(token),
                OperationLog.ip.like(token),
                OperationLog.user_agent.like(token),
            )
        )
    if action:
        filters.append(OperationLog.action.like(f"%{action.strip()}%"))
    if operator_id:
        try:
            filters.append(OperationLog.operator_id == int(operator_id))
        except (TypeError, ValueError) as exc:
            raise AppError(40003, "操作人ID不合法") from exc

    total = await session.scalar(
        select(func.count()).select_from(OperationLog).where(*filters)
    )
    result = await session.execute(
        select(OperationLog)
        .where(*filters)
        .order_by(OperationLog.created_at.desc(), OperationLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    logs = list(result.scalars().all())
    admin_ids = {
        item.operator_id
        for item in logs
        if item.operator_id is not None and item.operator_type == "admin"
    }
    user_ids = {
        item.operator_id
        for item in logs
        if item.operator_id is not None and item.operator_type == "user"
    }
    admins: dict[int, AdminUser] = {}
    if admin_ids:
        admins_result = await session.execute(
            select(AdminUser).where(AdminUser.id.in_(admin_ids))
        )
        admins = {item.id: item for item in admins_result.scalars().all()}
    users: dict[int, User] = {}
    if user_ids:
        users_result = await session.execute(
            select(User).where(User.id.in_(user_ids))
        )
        users = {item.id: item for item in users_result.scalars().all()}
    return {
        "list": [
            {
                "id": str(item.id),
                "operatorType": item.operator_type,
                "operator": (
                    {
                        "id": str(item.operator_id),
                        "username": admins[item.operator_id].username,
                        "name": admins[item.operator_id].real_name
                        or admins[item.operator_id].username,
                    }
                    if item.operator_type == "admin"
                    and item.operator_id is not None
                    and item.operator_id in admins
                    else (
                        {
                            "id": str(item.operator_id),
                            "username": "",
                            "name": users[item.operator_id].nickname or "微信用户",
                        }
                        if item.operator_type == "user"
                        and item.operator_id is not None
                        and item.operator_id in users
                        else None
                    )
                ),
                "action": item.action,
                "targetType": item.target_type,
                "targetId": str(item.target_id) if item.target_id is not None else None,
                "detail": item.detail,
                "ip": item.ip,
                "userAgent": item.user_agent,
                "createdAt": _dt(item.created_at),
            }
            for item in logs
        ],
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
    }
