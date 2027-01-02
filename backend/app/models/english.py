from datetime import datetime

from sqlalchemy import (
    JSON,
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


class EnglishPassage(Base):
    __tablename__ = "english_passage"
    __table_args__ = {"comment": "单向历文章"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    level: Mapped[str] = mapped_column(String(2), nullable=False, comment="CEFR等级")
    question_type: Mapped[str] = mapped_column(String(20), nullable=False, comment="题型")
    title: Mapped[str] = mapped_column(String(200), nullable=False, comment="标题")
    source: Mapped[str | None] = mapped_column(
        String(300), nullable=True, comment="题目/文章来源"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="英文正文")
    translation: Mapped[str | None] = mapped_column(Text, nullable=True, comment="中文全文翻译")
    status: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1", comment="1启用 0下架"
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


class EnglishQuestion(Base):
    __tablename__ = "english_question"
    __table_args__ = (
        UniqueConstraint("passage_id", "seq", name="uk_english_question_seq"),
        {"comment": "单向历题目"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="雪花ID")
    passage_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("english_passage.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="文章ID",
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False, comment="题号/空号")
    prompt: Mapped[str] = mapped_column(String(500), nullable=False, comment="题目")
    options: Mapped[list] = mapped_column(JSON, nullable=False, comment="四个选项")
    answer: Mapped[str] = mapped_column(String(1), nullable=False, comment="答案 A-D")
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True, comment="解析")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class EnglishVocab(Base):
    __tablename__ = "english_vocab"
    __table_args__ = {"comment": "单向历 CEFR 词汇表"}

    word: Mapped[str] = mapped_column(String(64), primary_key=True, comment="单词（小写）")
    level: Mapped[str] = mapped_column(String(2), nullable=False, index=True, comment="CEFR等级")
    pos: Mapped[str | None] = mapped_column(String(30), nullable=True, comment="词性")
    definition: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="英文释义"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
