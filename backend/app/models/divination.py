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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DivinationRecord(Base):
    __tablename__ = "divination_record"
    __table_args__ = {"comment": "算什么使用记录"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    question: Mapped[str | None] = mapped_column(String(500), nullable=True)
    input_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    result_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())


class TarotCard(Base):
    __tablename__ = "tarot_card"
    __table_args__ = {"comment": "塔罗牌牌意"}

    card_no: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name_cn: Mapped[str] = mapped_column(String(50), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    arcana: Mapped[str] = mapped_column(String(20), nullable=False)
    suit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    suit_cn: Mapped[str | None] = mapped_column(String(20), nullable=True)
    number: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    keyword: Mapped[str | None] = mapped_column(String(100), nullable=True)
    keywords_upright: Mapped[str | None] = mapped_column(String(200), nullable=True)
    meaning_upright: Mapped[str | None] = mapped_column(Text, nullable=True)
    meaning_reversed: Mapped[str | None] = mapped_column(Text, nullable=True)
    element: Mapped[str | None] = mapped_column(String(20), nullable=True)
    astrology: Mapped[str | None] = mapped_column(String(50), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class TarotSpread(Base):
    __tablename__ = "tarot_spread"
    __table_args__ = {"comment": "塔罗牌阵"}

    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    positions: Mapped[list] = mapped_column(JSON, nullable=False)
    card_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    enabled: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1")
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class AstroSign(Base):
    __tablename__ = "astro_sign"
    __table_args__ = {"comment": "星座内容"}

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name_cn: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(20), nullable=False)
    dates: Mapped[str | None] = mapped_column(String(30), nullable=True)
    element: Mapped[str | None] = mapped_column(String(20), nullable=True)
    modality: Mapped[str | None] = mapped_column(String(20), nullable=True)
    keywords: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    personality: Mapped[str | None] = mapped_column(Text, nullable=True)
    love: Mapped[str | None] = mapped_column(Text, nullable=True)
    career: Mapped[str | None] = mapped_column(Text, nullable=True)
    compatibility: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class AstroPlanet(Base):
    __tablename__ = "astro_planet"
    __table_args__ = {"comment": "占星行星释义"}

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name_cn: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(20), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(10), nullable=True)
    keywords: Mapped[str | None] = mapped_column(String(200), nullable=True)
    meaning: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class AstroHouse(Base):
    __tablename__ = "astro_house"
    __table_args__ = {"comment": "占星宫位释义"}

    house_no: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    keywords: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class AstroAspect(Base):
    __tablename__ = "astro_aspect"
    __table_args__ = {"comment": "占星相位释义"}

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    angle: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    name_cn: Mapped[str] = mapped_column(String(30), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(10), nullable=True)
    nature: Mapped[str | None] = mapped_column(String(20), nullable=True)
    orb: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=6)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class IChingHexagram(Base):
    __tablename__ = "iching_hexagram"
    __table_args__ = {"comment": "周易六十四卦"}

    seq: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(20), nullable=False)
    full_name: Mapped[str] = mapped_column(String(50), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(10), nullable=True)
    upper_trigram: Mapped[str] = mapped_column(String(10), nullable=False)
    lower_trigram: Mapped[str] = mapped_column(String(10), nullable=False)
    binary: Mapped[str] = mapped_column(String(6), nullable=False)
    keywords: Mapped[str | None] = mapped_column(String(100), nullable=True)
    interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)
    advice: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class DivinationCulture(Base):
    __tablename__ = "divination_culture"
    __table_args__ = {"comment": "算什么文化对照内容"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="元素对照", server_default="元素对照")
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(200), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class FortuneSign(Base):
    __tablename__ = "fortune_sign"
    __table_args__ = {"comment": "算什么玄武灵签"}

    sign_no: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    title: Mapped[str] = mapped_column(String(50), nullable=False)
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    story: Mapped[str | None] = mapped_column(String(100), nullable=True)
    poem: Mapped[str] = mapped_column(Text, nullable=False)
    meaning: Mapped[str] = mapped_column(Text, nullable=False)
    advice: Mapped[str | None] = mapped_column(Text, nullable=True)
    keywords: Mapped[str | None] = mapped_column(String(200), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class DreamEntry(Base):
    __tablename__ = "dream_entry"
    __table_args__ = {"comment": "算什么周公解梦词条"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    keyword: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    aliases: Mapped[str | None] = mapped_column(String(500), nullable=True)
    category: Mapped[str] = mapped_column(String(30), nullable=False, default="其他", server_default="其他")
    luck: Mapped[str] = mapped_column(String(10), nullable=False, default="平", server_default="平")
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    traditional: Mapped[str] = mapped_column(Text, nullable=False)
    psychology: Mapped[str] = mapped_column(Text, nullable=False)
    advice: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.current_timestamp())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
