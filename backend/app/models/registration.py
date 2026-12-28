from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.activity import Activity, ActivitySession
    from app.models.admin import AdminUser
    from app.models.form import Form
    from app.models.payment import PaymentOrder
    from app.models.user import User


class Registration(Base):
    __tablename__ = "registration"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    registration_no: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False
    )
    batch_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    activity_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("activity.id"), nullable=False
    )
    session_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("activity_session.id"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user.id"), nullable=False
    )
    form_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("form.id"), nullable=False
    )
    form_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    form_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    member_no_snapshot: Mapped[str | None] = mapped_column(String(50), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    display_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    waitlist_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lottery_result: Mapped[str] = mapped_column(
        String(20), nullable=False, default="none", server_default="none"
    )
    audit_remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    audited_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("admin_user.id"), nullable=True
    )
    audited_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="self", server_default="self"
    )
    submit_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

    activity: Mapped["Activity"] = relationship(lazy="joined")
    session: Mapped[Optional["ActivitySession"]] = relationship(lazy="joined")
    user: Mapped["User"] = relationship(lazy="joined")
    form: Mapped["Form"] = relationship(lazy="joined")
    audits: Mapped[list["AuditRecord"]] = relationship(
        back_populates="registration",
        order_by="AuditRecord.created_at",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    checkin: Mapped[Optional["CheckIn"]] = relationship(
        back_populates="registration",
        uselist=False,
        lazy="selectin",
    )
    payment: Mapped[Optional["PaymentOrder"]] = relationship(
        back_populates="registration",
        uselist=False,
        lazy="selectin",
    )


class AuditRecord(Base):
    __tablename__ = "audit_record"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    registration_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("registration.id"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    operator_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("admin_user.id"), nullable=False
    )
    remark: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    registration: Mapped[Registration] = relationship(back_populates="audits")
    operator: Mapped["AdminUser"] = relationship(lazy="joined")


class CheckIn(Base):
    __tablename__ = "check_in"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    activity_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("activity.id"), nullable=False
    )
    session_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("activity_session.id"), nullable=True
    )
    registration_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("registration.id"), unique=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("user.id"), nullable=False
    )
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    checked_in_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7), nullable=True)
    distance_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    operator_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("admin_user.id"), nullable=True
    )
    device_info: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    registration: Mapped[Registration] = relationship(back_populates="checkin", lazy="joined")
    user: Mapped["User"] = relationship(lazy="joined")
    activity: Mapped["Activity"] = relationship(lazy="joined")
    session: Mapped[Optional["ActivitySession"]] = relationship(lazy="joined")
    operator: Mapped[Optional["AdminUser"]] = relationship(lazy="joined")
