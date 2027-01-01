from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RelayProject(Base):
    __tablename__ = "relay_project"
    __table_args__ = {"comment": "接龙项目"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    title: Mapped[str] = mapped_column(String(100), nullable=False, comment="接龙主题")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="接龙说明")
    remark_example: Mapped[str | None] = mapped_column(
        String(200), nullable=True, comment="报名模板示例"
    )
    visible: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0", comment="小程序可见"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="open", server_default="open"
    )
    capacity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="预设接龙人数，0表示不限",
    )
    phone_required: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=0,
        server_default="0",
        comment="是否需要填写手机号",
    )
    activity_time: Mapped[str | None] = mapped_column(
        String(100), nullable=True, comment="活动时间（后台填写）"
    )
    last_seq: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    sort: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("admin_user.id", ondelete="SET NULL"), nullable=True
    )
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("admin_user.id", ondelete="SET NULL"), nullable=True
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


class RelayEntry(Base):
    __tablename__ = "relay_entry"
    __table_args__ = (
        UniqueConstraint("project_id", "seq", name="uk_relay_entry_seq"),
        {"comment": "接龙记录"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    project_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("relay_project.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="接龙项目ID",
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("user.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="用户ID",
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False, comment="接龙顺序号")
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="confirmed",
        server_default="confirmed",
        comment="confirmed接龙 waitlisted候补接龙",
    )
    remark: Mapped[str] = mapped_column(String(200), nullable=False, comment="名字")
    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="手机号，仅后台可见"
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
