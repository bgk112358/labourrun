from datetime import datetime

from sqlalchemy import BigInteger, DateTime, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    __tablename__ = "user"
    __table_args__ = {"comment": "小程序用户"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    openid: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, comment="微信openid"
    )
    unionid: Mapped[str | None] = mapped_column(
        String(64), nullable=True, index=True, comment="微信unionid"
    )
    nickname: Mapped[str | None] = mapped_column(String(64), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    real_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    member_no: Mapped[str | None] = mapped_column(
        String(50), nullable=True, index=True, comment="工会会员号"
    )
    status: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
