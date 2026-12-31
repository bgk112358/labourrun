from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.admin import AdminUser
    from app.models.category import Category


class Activity(Base):
    __tablename__ = "activity"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(200), nullable=True)
    cover_url: Mapped[str] = mapped_column(String(500), nullable=False)
    image_urls: Mapped[list | None] = mapped_column(JSON, nullable=True)
    category_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("category.id"), nullable=False
    )
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    organizer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    signup_start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    signup_end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    location_name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    quota: Mapped[int | None] = mapped_column(Integer, nullable=True)
    registration_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    waitlist_enabled: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    pending_occupies_quota: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    require_member_no: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    submit_list_visibility: Mapped[str] = mapped_column(
        String(20), nullable=False, default="hidden", server_default="hidden"
    )
    submit_display_timing: Mapped[str] = mapped_column(
        String(20), nullable=False, default="after_submit", server_default="after_submit"
    )
    submit_display_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    submit_display_images: Mapped[list | None] = mapped_column(JSON, nullable=True)
    registration_notice: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_registrations_per_user: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    payment_timeout_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15, server_default="15"
    )
    refund_policy: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    checkin_enabled: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    checkin_methods: Mapped[list | None] = mapped_column(JSON, nullable=True)
    checkin_radius: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checkin_before_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default="30"
    )
    checkin_after_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    remind_before_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=120, server_default="120"
    )
    remind_enabled: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    share_title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    share_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    view_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    form_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("admin_user.id"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

    category: Mapped["Category"] = relationship(lazy="joined")
    creator: Mapped["AdminUser"] = relationship(lazy="joined")
    sessions: Mapped[list["ActivitySession"]] = relationship(
        back_populates="activity",
        cascade="all, delete-orphan",
        order_by="ActivitySession.sort",
        lazy="selectin",
    )
    staff: Mapped[list["ActivityStaff"]] = relationship(
        back_populates="activity",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class ActivitySession(Base):
    __tablename__ = "activity_session"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    activity_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("activity.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    location_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    quota: Mapped[int] = mapped_column(Integer, nullable=False)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    form_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

    activity: Mapped[Activity] = relationship(back_populates="sessions")


class ActivityStaff(Base):
    __tablename__ = "activity_staff"
    __table_args__ = (
        UniqueConstraint("activity_id", "admin_id", name="uk_staff_activity_admin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    activity_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("activity.id"), nullable=False
    )
    admin_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("admin_user.id"), nullable=False
    )
    staff_role: Mapped[str] = mapped_column(String(20), nullable=False, default="checkin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    activity: Mapped[Activity] = relationship(back_populates="staff")
    admin: Mapped["AdminUser"] = relationship(lazy="joined")
