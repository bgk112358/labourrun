"""开发环境 C 端演示数据。

幂等：按活动标题判断，已存在则跳过。
运行（容器内）：
    cd /workspace
    PYTHONPATH=/workspace .venv/bin/python scripts/seed_demo.py
"""

import asyncio
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.models import Activity, ActivitySession, AdminUser, Category, Form, FormField, User
from app.utils.snowflake import next_id

DEMO_OPENID = "dev:demo"
DEMO_PHONE = "13800000000"
DEMO_MEMBER_NO = "10001"


async def _first_category(session) -> Category:
    result = await session.execute(select(Category).where(Category.status == 1).order_by(Category.sort))
    category = result.scalars().first()
    if category is None:
        category = Category(id=next_id(), name="其他", sort=99, status=1)
        session.add(category)
        await session.flush()
    return category


async def _ensure_demo_user(session) -> User:
    result = await session.execute(select(User).where(User.openid == DEMO_OPENID))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            id=next_id(),
            openid=DEMO_OPENID,
            nickname="演示用户",
            phone=DEMO_PHONE,
            real_name="张三",
            member_no=DEMO_MEMBER_NO,
            status=1,
            last_login_at=datetime.now(),
        )
        session.add(user)
        await session.flush()
    else:
        user.nickname = user.nickname or "演示用户"
        user.phone = user.phone or DEMO_PHONE
        user.real_name = user.real_name or "张三"
        user.member_no = user.member_no or DEMO_MEMBER_NO
    return user


def _field(activity_form_id: int, key: str, type_: str, label: str, sort: int, required: bool = True, options=None):
    return FormField(
        id=next_id(),
        form_id=activity_form_id,
        field_key=key,
        type=type_,
        label=label,
        required=int(required),
        options=options,
        sort=sort,
        status=1,
    )


async def _create_activity(
    session,
    admin: AdminUser,
    category: Category,
    *,
    title: str,
    mode: str,
    quota: int,
    fields,
    sessions=(),  # list[dict]
    waitlist_enabled: bool = False,
    require_member_no: bool = False,
):
    exists = await session.scalar(
        select(Activity.id).where(Activity.title == title, Activity.deleted_at.is_(None))
    )
    if exists:
        print(f"skip existing: {title}")
        return

    now = datetime.now()
    activity_id = next_id()
    form_id = next_id()
    start = (now + timedelta(days=10)).replace(hour=9, minute=0, second=0, microsecond=0)
    signup_start = now - timedelta(days=1)
    signup_end = now + timedelta(days=7)
    end = start + timedelta(hours=3)

    activity = Activity(
        id=activity_id,
        title=title,
        subtitle="开发环境演示活动",
        cover_url=f"https://picsum.photos/seed/{activity_id}/800/450",
        category_id=category.id,
        summary="用于小程序 C 端联调的演示活动",
        content="<p>这是开发环境演示活动，可直接用于报名流程联调。</p>",
        organizer="职工活动中心",
        contact_name="活动管理员",
        contact_phone="13800000000",
        signup_start_at=signup_start,
        signup_end_at=signup_end,
        start_at=start,
        end_at=end,
        location_name="职工活动中心",
        address="示例路 1 号",
        quota=quota,
        registration_mode=mode,
        waitlist_enabled=int(waitlist_enabled),
        pending_occupies_quota=1,
        require_member_no=int(require_member_no),
        fee=0,
        status="published",
        published_at=now,
        created_by=admin.id,
        form_id=form_id,
        sort=0,
    )
    form = Form(
        id=form_id,
        activity_id=activity_id,
        title="报名信息",
        description="请如实填写报名信息",
        version=1,
        status="published",
        published_at=now,
        created_by=admin.id,
    )
    session.add(activity)
    session.add(form)
    for index, item in enumerate(fields):
        session.add(
            _field(
                form_id,
                item["key"],
                item["type"],
                item["label"],
                index,
                item.get("required", True),
                item.get("options"),
            )
        )
    for index, item in enumerate(sessions):
        session.add(
            ActivitySession(
                id=next_id(),
                activity_id=activity_id,
                name=item["name"],
                start_at=item["start"],
                end_at=item["end"],
                location_name="职工活动中心",
                address="示例路 1 号",
                quota=item["quota"],
                sort=index,
                status=1,
            )
        )
    print(f"created activity: {title} ({activity_id})")


async def main() -> None:
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        admin = await session.scalar(select(AdminUser).order_by(AdminUser.id).limit(1))
        if admin is None:
            raise SystemExit("没有管理员账号，请先启动后端完成 bootstrap_admin")
        category = await _first_category(session)
        await _ensure_demo_user(session)
        now = datetime.now()
        common_fields = [
            {"key": "name", "type": "text", "label": "姓名"},
            {"key": "phone", "type": "phone", "label": "手机号"},
            {"key": "department", "type": "text", "label": "部门/单位"},
            {"key": "remark", "type": "textarea", "label": "备注", "required": False},
        ]
        await _create_activity(
            session,
            admin,
            category,
            title="【演示】周末羽毛球活动",
            mode="fcfs",
            quota=30,
            fields=common_fields,
            waitlist_enabled=True,
        )
        await _create_activity(
            session,
            admin,
            category,
            title="【演示】书法兴趣班",
            mode="audit",
            quota=20,
            fields=[
                {"key": "name", "type": "text", "label": "姓名"},
                {"key": "phone", "type": "phone", "label": "手机号"},
                {
                    "key": "experience",
                    "type": "select",
                    "label": "书法基础",
                    "options": [
                        {"label": "零基础", "value": "none"},
                        {"label": "有基础", "value": "basic"},
                    ],
                },
                {"key": "remark", "type": "textarea", "label": "备注", "required": False},
            ],
            sessions=[
                {
                    "name": "上午场",
                    "start": (now + timedelta(days=10)).replace(hour=9, minute=0, second=0, microsecond=0),
                    "end": (now + timedelta(days=10)).replace(hour=12, minute=0, second=0, microsecond=0),
                    "quota": 10,
                },
                {
                    "name": "下午场",
                    "start": (now + timedelta(days=10)).replace(hour=14, minute=0, second=0, microsecond=0),
                    "end": (now + timedelta(days=10)).replace(hour=17, minute=0, second=0, microsecond=0),
                    "quota": 10,
                },
            ],
            waitlist_enabled=True,
        )
        await _create_activity(
            session,
            admin,
            category,
            title="【演示】职工健康讲座",
            mode="fcfs",
            quota=50,
            fields=common_fields,
            sessions=[
                {
                    "name": "讲座场",
                    "start": (now + timedelta(days=12)).replace(hour=14, minute=0, second=0, microsecond=0),
                    "end": (now + timedelta(days=12)).replace(hour=16, minute=0, second=0, microsecond=0),
                    "quota": 50,
                }
            ],
        )
        await session.commit()
    await engine.dispose()
    print("demo seed done")


if __name__ == "__main__":
    asyncio.run(main())
