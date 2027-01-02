from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PersonalityQuestion(Base):
    __tablename__ = "personality_question"
    __table_args__ = {"comment": "性格测试题目"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="题目ID")
    seq: Mapped[int] = mapped_column(Integer, nullable=False, unique=True, comment="题号")
    question: Mapped[str] = mapped_column(String(300), nullable=False, comment="题目")
    option_a: Mapped[str] = mapped_column(String(300), nullable=False, comment="选项A")
    option_b: Mapped[str] = mapped_column(String(300), nullable=False, comment="选项B")
    dimension: Mapped[str] = mapped_column(String(2), nullable=False, comment="维度")
    a_letter: Mapped[str] = mapped_column(String(1), nullable=False, comment="选A字母")
    b_letter: Mapped[str] = mapped_column(String(1), nullable=False, comment="选B字母")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class PersonalityType(Base):
    __tablename__ = "personality_type"
    __table_args__ = {"comment": "性格测试16型结果说明"}

    code: Mapped[str] = mapped_column(String(4), primary_key=True, comment="类型码")
    name: Mapped[str] = mapped_column(String(50), nullable=False, comment="类型名称")
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    traits: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[str | None] = mapped_column(Text, nullable=True)
    growth: Mapped[str | None] = mapped_column(Text, nullable=True)
    work_style: Mapped[str | None] = mapped_column(Text, nullable=True)
    relations: Mapped[str | None] = mapped_column(Text, nullable=True)
    careers: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class PersonalityResult(Base):
    __tablename__ = "personality_result"
    __table_args__ = {"comment": "性格测试记录"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        comment="用户ID",
    )
    type_code: Mapped[str] = mapped_column(
        String(4),
        ForeignKey("personality_type.code", ondelete="RESTRICT"),
        nullable=False,
        comment="结果类型码",
    )
    scores: Mapped[dict] = mapped_column(JSON, nullable=False, comment="四维得分")
    answers: Mapped[list] = mapped_column(JSON, nullable=False, comment="作答明细")
    duration_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="答题用时（秒）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
