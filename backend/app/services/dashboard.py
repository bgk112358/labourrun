from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Activity,
    ActivityStaff,
    AdminUser,
    CheckIn,
    PaymentOrder,
    Registration,
    User,
)
from app.services.admin_auth import admin_data_scope


async def dashboard_stats(session: AsyncSession, admin: AdminUser) -> dict[str, Any]:
    scope_ids = None
    if admin_data_scope(admin) != "all":
        scope_ids = select(ActivityStaff.activity_id).where(
            ActivityStaff.admin_id == admin.id
        )

    activity_filters = [Activity.deleted_at.is_(None)]
    registration_filters = []
    checkin_filters = []
    payment_filters = []
    if scope_ids is not None:
        activity_filters.append(Activity.id.in_(scope_ids))
        registration_filters.append(Registration.activity_id.in_(scope_ids))
        checkin_filters.append(CheckIn.activity_id.in_(scope_ids))
        payment_filters.append(PaymentOrder.activity_id.in_(scope_ids))

    now = datetime.now()
    today = now.date()
    total_activities = await session.scalar(
        select(func.count()).select_from(Activity).where(*activity_filters)
    )
    published_activities = await session.scalar(
        select(func.count())
        .select_from(Activity)
        .where(*activity_filters, Activity.status == "published")
    )
    ongoing_activities = await session.scalar(
        select(func.count())
        .select_from(Activity)
        .where(
            *activity_filters,
            Activity.status == "published",
            Activity.start_at <= now,
            Activity.end_at >= now,
        )
    )
    total_registrations = await session.scalar(
        select(func.count()).select_from(Registration).where(*registration_filters)
    )
    pending_audits = await session.scalar(
        select(func.count())
        .select_from(Registration)
        .where(*registration_filters, Registration.status == "pending")
    )
    today_registrations = await session.scalar(
        select(func.count())
        .select_from(Registration)
        .where(
            *registration_filters,
            Registration.submitted_at >= func.curdate(),
        )
    )
    today_approved = await session.scalar(
        select(func.count())
        .select_from(Registration)
        .where(
            *registration_filters,
            Registration.status.in_({"approved", "checked_in"}),
            Registration.audited_at >= func.curdate(),
        )
    )
    today_checkins = await session.scalar(
        select(func.count())
        .select_from(CheckIn)
        .where(*checkin_filters, CheckIn.checked_in_at >= func.curdate())
    )
    today_paid_amount = await session.scalar(
        select(func.coalesce(func.sum(PaymentOrder.amount), 0)).where(
            *payment_filters,
            PaymentOrder.status == "paid",
            PaymentOrder.paid_at >= func.curdate(),
        )
    )
    pending_refunds = await session.scalar(
        select(func.count())
        .select_from(PaymentOrder)
        .where(*payment_filters, PaymentOrder.status == "refunding")
    )
    total_users = await session.scalar(select(func.count()).select_from(User))

    start_date = today - timedelta(days=6)
    registration_rows = await session.execute(
        select(
            func.date(Registration.submitted_at),
            func.count(),
        )
        .where(
            *registration_filters,
            Registration.submitted_at >= start_date,
        )
        .group_by(func.date(Registration.submitted_at))
    )
    registration_by_day = {
        str(day): int(count) for day, count in registration_rows.all()
    }
    checkin_rows = await session.execute(
        select(func.date(CheckIn.checked_in_at), func.count())
        .where(*checkin_filters, CheckIn.checked_in_at >= start_date)
        .group_by(func.date(CheckIn.checked_in_at))
    )
    checkin_by_day = {str(day): int(count) for day, count in checkin_rows.all()}
    paid_rows = await session.execute(
        select(func.date(PaymentOrder.paid_at), func.coalesce(func.sum(PaymentOrder.amount), 0))
        .where(
            *payment_filters,
            PaymentOrder.status == "paid",
            PaymentOrder.paid_at >= start_date,
        )
        .group_by(func.date(PaymentOrder.paid_at))
    )
    paid_by_day = {str(day): int(amount) for day, amount in paid_rows.all()}
    trend = []
    for offset in range(7):
        day = start_date + timedelta(days=offset)
        key = day.isoformat()
        trend.append(
            {
                "date": key,
                "registrations": registration_by_day.get(key, 0),
                "checkins": checkin_by_day.get(key, 0),
                "paidAmount": paid_by_day.get(key, 0),
            }
        )

    status_rows = await session.execute(
        select(Registration.status, func.count())
        .where(*registration_filters)
        .group_by(Registration.status)
    )
    status_distribution = {
        status: int(count) for status, count in status_rows.all()
    }

    ranking_rows = await session.execute(
        select(
            Registration.activity_id,
            func.count().label("registration_count"),
            func.sum(
                case(
                    (Registration.status.in_({"approved", "checked_in"}), 1),
                    else_=0,
                )
            ).label("approved_count"),
        )
        .join(Activity, Activity.id == Registration.activity_id)
        .where(*registration_filters, Activity.deleted_at.is_(None))
        .group_by(Registration.activity_id)
        .order_by(func.count().desc())
        .limit(5)
    )
    ranking_data = list(ranking_rows.all())
    activity_ids = [row[0] for row in ranking_data]
    activities_by_id: dict[int, Activity] = {}
    if activity_ids:
        activity_result = await session.execute(
            select(Activity).where(Activity.id.in_(activity_ids))
        )
        activities_by_id = {
            item.id: item for item in activity_result.scalars().all()
        }
    activity_ranking = []
    for activity_id, registration_count, approved_count in ranking_data:
        item = activities_by_id.get(activity_id)
        if item is None:
            continue
        activity_ranking.append(
            {
                "id": str(item.id),
                "title": item.title,
                "registrationCount": int(registration_count or 0),
                "approvedCount": int(approved_count or 0),
                "quota": item.quota,
                "startAt": item.start_at.isoformat() if item.start_at else None,
            }
        )

    todo = [
        {
            "type": "pending_audit",
            "title": "待审核报名",
            "count": int(pending_audits or 0),
            "path": "/registrations?status=pending",
        },
        {
            "type": "pending_refund",
            "title": "待处理退款",
            "count": int(pending_refunds or 0),
            "path": "/registrations",
        },
    ]

    return {
        "todayRegistrations": int(today_registrations or 0),
        "todayApproved": int(today_approved or 0),
        "todayPaidAmount": int(today_paid_amount or 0),
        "todayCheckins": int(today_checkins or 0),
        "pendingAudits": int(pending_audits or 0),
        "pendingRefunds": int(pending_refunds or 0),
        "ongoingActivities": int(ongoing_activities or 0),
        "totals": {
            "activities": int(total_activities or 0),
            "publishedActivities": int(published_activities or 0),
            "users": int(total_users or 0),
            "registrations": int(total_registrations or 0),
        },
        "trend": trend,
        "statusDistribution": status_distribution,
        "activityRanking": activity_ranking,
        "todo": todo,
    }
