from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BuzzerChannel(Base):
    __tablename__ = "buzzer_channel"
    __table_args__ = {"comment": "快抢答频道"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    owner_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    initiator_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", server_default="active")
    destroy_requested_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    destroy_force_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    destroy_requested_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    deleted_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    delete_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class BuzzerMember(Base):
    __tablename__ = "buzzer_member"
    __table_args__ = (
        UniqueConstraint("channel_id", "user_id", name="uk_buzzer_member_channel_user"),
        {"comment": "快抢答频道成员"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("buzzer_channel.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("user.id", ondelete="CASCADE"), nullable=False)
    active: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1")
    joined_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    left_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    total_effective_ms: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class BuzzerRound(Base):
    __tablename__ = "buzzer_round"
    __table_args__ = {"comment": "快抢答题目回合"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("buzzer_channel.id", ondelete="CASCADE"),
        nullable=False,
    )
    round_no: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    question: Mapped[str] = mapped_column(String(500), nullable=False)
    options_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    correct_option: Mapped[str | None] = mapped_column(String(2), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=60, server_default="60")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ready", server_default="ready")
    created_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    start_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    end_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    revealed_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    finished_at_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    finish_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    winner_user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    correct_answer_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class BuzzerParticipation(Base):
    __tablename__ = "buzzer_participation"
    __table_args__ = (
        UniqueConstraint("round_id", "user_id", name="uk_buzzer_part_round_user"),
        {"comment": "快抢答参与状态"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    round_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("buzzer_round.id", ondelete="CASCADE"),
        nullable=False,
    )
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    early_penalty_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    early_tapped_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    buzzed_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    locked_until_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    wrong_options: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class BuzzerAnswer(Base):
    __tablename__ = "buzzer_answer"
    __table_args__ = {"comment": "快抢答作答记录"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    round_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("buzzer_round.id", ondelete="CASCADE"),
        nullable=False,
    )
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    option: Mapped[str | None] = mapped_column(String(2), nullable=True)
    answer_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_correct: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0")
    penalty_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    effective_ms: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    submitted_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())


class BuzzerDestroyConfirm(Base):
    __tablename__ = "buzzer_destroy_confirm"
    __table_args__ = (
        UniqueConstraint("channel_id", "user_id", name="uk_buzzer_destroy_channel_user"),
        {"comment": "快抢答频道销毁确认"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("buzzer_channel.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    confirmed_at_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
