import re
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.models import Activity, AdminUser, Form, FormField
from app.schemas.form import FormFieldIn, FormSaveRequest
from app.services.activities import _load_activity, ensure_activity_scope
from app.services.serializers import form_dict
from app.utils.snowflake import next_id

FIELD_KEY_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,49}$")
ALLOWED_TYPES = {
    "text",
    "textarea",
    "number",
    "phone",
    "idcard",
    "date",
    "datetime",
    "radio",
    "checkbox",
    "select",
    "image",
    "file",
    "region",
    "description",
    "agreement",
}
CHOICE_TYPES = {"radio", "checkbox", "select"}


async def _published_form(session: AsyncSession, activity: Activity) -> Form | None:
    if activity.form_id is not None:
        form = await session.get(Form, activity.form_id)
        if form is not None:
            return form
    result = await session.execute(
        select(Form)
        .where(Form.activity_id == activity.id, Form.status == "published")
        .order_by(Form.version.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def _draft_form(session: AsyncSession, activity: Activity) -> Form | None:
    result = await session.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .where(Form.activity_id == activity.id, Form.status == "draft")
        .order_by(Form.version.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


def _validate_fields(fields: list[FormFieldIn]) -> None:
    keys: set[str] = set()
    for item in fields:
        if not FIELD_KEY_RE.fullmatch(item.key):
            raise AppError(40003, f"字段 key 不合法：{item.key}")
        if item.key in keys:
            raise AppError(40003, f"字段 key 重复：{item.key}")
        keys.add(item.key)
        if item.type not in ALLOWED_TYPES:
            raise AppError(40003, f"字段类型不支持：{item.type}")
        if item.type in CHOICE_TYPES:
            if not item.options:
                raise AppError(40003, f"字段 {item.label} 必须配置选项")
            for option in item.options:
                if "label" not in option or "value" not in option:
                    raise AppError(40003, f"字段 {item.label} 的选项格式不正确")


async def get_form(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any] | None:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    published = await _published_form(session, activity)
    draft = await _draft_form(session, activity)
    target = draft or published
    if target is None:
        return None
    # 重新按 fields 预加载，避免 get 缓存缺少 fields
    result = await session.execute(
        select(Form).options(selectinload(Form.fields)).where(Form.id == target.id)
    )
    target = result.scalar_one()
    data = form_dict(target)
    data["publishedVersion"] = published.version if published else None
    data["hasDraft"] = draft is not None
    return data


async def save_form(
    session: AsyncSession,
    admin: AdminUser,
    activity_id: int,
    payload: FormSaveRequest,
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    if activity.status == "cancelled":
        raise AppError(42301, "活动已取消，不能编辑表单")

    _validate_fields(payload.fields)

    draft = await _draft_form(session, activity)
    if draft is None:
        max_version = await session.scalar(
            select(func.max(Form.version)).where(Form.activity_id == activity.id)
        )
        draft = Form(
            id=next_id(),
            activity_id=activity.id,
            title=payload.title,
            description=payload.description,
            version=int(max_version or 0) + 1,
            status="draft",
            created_by=admin.id,
        )
        session.add(draft)
        await session.flush()
    else:
        draft.title = payload.title
        draft.description = payload.description
        await session.execute(delete(FormField).where(FormField.form_id == draft.id))

    for index, item in enumerate(payload.fields):
        session.add(
            FormField(
                id=next_id(),
                form_id=draft.id,
                field_key=item.key,
                type=item.type,
                label=item.label,
                placeholder=item.placeholder,
                required=int(item.required),
                options=item.options,
                default_value=item.defaultValue,
                validation=item.validation,
                help_text=item.helpText,
                sort=index,
                conditional=item.conditional,
                status=item.status,
            )
        )

    await session.commit()
    result = await session.execute(
        select(Form).options(selectinload(Form.fields)).where(Form.id == draft.id)
    )
    return form_dict(result.scalar_one())


async def publish_form(
    session: AsyncSession, admin: AdminUser, activity_id: int
) -> dict[str, Any]:
    activity = await _load_activity(session, activity_id)
    await ensure_activity_scope(session, admin, activity)
    draft = await _draft_form(session, activity)
    if draft is None:
        raise AppError(42301, "没有待发布的表单草稿")

    enabled_fields = [item for item in draft.fields if item.status == 1]
    if not enabled_fields:
        raise AppError(42303, "表单至少需要一个启用字段")

    draft.status = "published"
    draft.published_at = datetime.now()
    activity.form_id = draft.id
    activity.version += 1
    form_id = draft.id
    await session.commit()
    result = await session.execute(
        select(Form).options(selectinload(Form.fields)).where(Form.id == form_id)
    )
    return form_dict(result.scalar_one())

