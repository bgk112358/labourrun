from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ThinkingTrainingRecord(Base):
    __tablename__ = "thinking_training_record"
    __table_args__ = {"comment": "思维训练时长记录"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        comment="用户ID",
    )
    level: Mapped[str] = mapped_column(String(20), nullable=False, comment="阶段")
    duration_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="训练时长（秒）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
