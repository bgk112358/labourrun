import secrets
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    AstroAspect,
    AstroHouse,
    AstroPlanet,
    AstroSign,
    DivinationCulture,
    DivinationRecord,
    DreamEntry,
    FortuneSign,
    IChingHexagram,
    TarotCard,
    TarotSpread,
    User,
)
from app.schemas.divination import (
    AstroAspectUpdateRequest,
    AstroHouseUpdateRequest,
    AstrologyChartRequest,
    AstrologySynastryRequest,
    AstroPlanetUpdateRequest,
    AstroSignUpdateRequest,
    DivinationCultureSaveRequest,
    IChingCastRequest,
    IChingUpdateRequest,
    TarotCardUpdateRequest,
    TarotDrawRequest,
    TarotSpreadSaveRequest,
)
from app.services import astrology
from app.services.china_cities import get_city, search_cities
from app.utils.snowflake import next_id

CATEGORY_TEXT = {
    "tarot": "塔罗牌",
    "astrology": "占星术",
    "iching": "周易",
    "fortune": "玄武解签",
    "dream": "周公解梦",
}
CATEGORY_LIMIT = 10
DISCLAIMER = "结果仅供文化娱乐与自我探索参考，不构成任何医疗、投资、法律或人生决策建议。"


def dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def parse_record_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "记录不存在") from exc


async def _create_record(
    session: AsyncSession,
    user_id: int,
    category: str,
    title: str,
    question: str | None,
    input_data: dict[str, Any],
    result_data: dict[str, Any],
) -> DivinationRecord:
    record = DivinationRecord(
        id=next_id(),
        user_id=user_id,
        category=category,
        title=title[:200],
        question=(question or "").strip()[:500] or None,
        input_json=input_data,
        result_json=result_data,
        created_at=datetime.now(),
    )
    session.add(record)
    await session.flush()
    rows = await session.execute(
        select(DivinationRecord.id)
        .where(
            DivinationRecord.user_id == user_id,
            DivinationRecord.category == category,
        )
        .order_by(DivinationRecord.created_at.desc(), DivinationRecord.id.desc())
    )
    ids = list(rows.scalars().all())
    if len(ids) > CATEGORY_LIMIT:
        await session.execute(delete(DivinationRecord).where(DivinationRecord.id.in_(ids[CATEGORY_LIMIT:])))
    await session.commit()
    await session.refresh(record)
    return record


# ---------------- 公共内容 ----------------


def city_list(keyword: str | None = None) -> list[dict]:
    return search_cities(keyword)


async def get_signs(session: AsyncSession) -> list[dict]:
    rows = list((await session.execute(select(AstroSign))).scalars().all())
    by_code = {item.code: item for item in rows}
    result = []
    for code, _, _, _ in astrology.SIGNS:
        item = by_code.get(code)
        if item is None:
            continue
        result.append(
            {
                "code": item.code,
                "nameCn": item.name_cn,
                "nameEn": item.name_en,
                "dates": item.dates,
                "element": item.element,
                "modality": item.modality,
                "keywords": item.keywords,
                "description": item.description,
                "personality": item.personality,
                "love": item.love,
                "career": item.career,
                "compatibility": item.compatibility,
            }
        )
    return result


async def get_tarot_spreads(session: AsyncSession, include_disabled: bool = False) -> list[dict]:
    stmt = select(TarotSpread)
    if not include_disabled:
        stmt = stmt.where(TarotSpread.enabled == 1)
    rows = list((await session.execute(stmt.order_by(TarotSpread.sort.desc(), TarotSpread.code.asc()))).scalars().all())
    return [
        {
            "code": item.code,
            "name": item.name,
            "description": item.description,
            "positions": item.positions if isinstance(item.positions, list) else [],
            "cardCount": item.card_count,
            "enabled": bool(item.enabled),
            "sort": item.sort,
        }
        for item in rows
    ]


def _tarot_card_dict(card: TarotCard) -> dict[str, Any]:
    return {
        "cardNo": card.card_no,
        "nameCn": card.name_cn,
        "nameEn": card.name_en,
        "arcana": card.arcana,
        "suit": card.suit,
        "suitCn": card.suit_cn,
        "number": card.number,
        "keyword": card.keyword,
        "keywordsUpright": card.keywords_upright,
        "meaningUpright": card.meaning_upright,
        "meaningReversed": card.meaning_reversed,
        "element": card.element,
        "astrology": card.astrology,
    }


async def get_tarot_cards(session: AsyncSession) -> list[dict]:
    rows = list((await session.execute(select(TarotCard).order_by(TarotCard.card_no.asc()))).scalars().all())
    return [_tarot_card_dict(item) for item in rows]


async def draw_tarot(session: AsyncSession, user: User, payload: TarotDrawRequest) -> dict[str, Any]:
    spread = (
        await session.execute(select(TarotSpread).where(TarotSpread.code == payload.spreadCode))
    ).scalar_one_or_none()
    if spread is None or spread.enabled != 1:
        raise AppError(40401, "牌阵不存在或已下架")
    count = int(spread.card_count or 0)
    if count <= 0 or count > 12:
        raise AppError(40003, "牌阵配置异常")
    cards = list((await session.execute(select(TarotCard))).scalars().all())
    if len(cards) < count:
        raise AppError(50000, "塔罗牌库未配置完整")
    rng = secrets.SystemRandom()
    picked = rng.sample(cards, count)
    positions = spread.positions if isinstance(spread.positions, list) else []
    result_cards = []
    for index, card in enumerate(picked):
        reversed_flag = rng.choice([True, False])
        position = positions[index] if index < len(positions) else f"第{index + 1}张"
        result_cards.append(
            {
                "position": position,
                "cardNo": card.card_no,
                "nameCn": card.name_cn,
                "nameEn": card.name_en,
                "arcana": card.arcana,
                "suitCn": card.suit_cn,
                "element": card.element,
                "keyword": card.keyword,
                "orientation": "reversed" if reversed_flag else "upright",
                "orientationText": "逆位" if reversed_flag else "正位",
                "keywords": card.keywords_upright,
                "meaning": card.meaning_reversed if reversed_flag else card.meaning_upright,
            }
        )
    result = {
        "spreadCode": spread.code,
        "spreadName": spread.name,
        "spreadDescription": spread.description,
        "question": (payload.question or "").strip() or None,
        "cards": result_cards,
        "disclaimer": DISCLAIMER,
    }
    title = spread.name
    record = await _create_record(
        session,
        user.id,
        "tarot",
        title,
        payload.question,
        {"spreadCode": spread.code, "question": payload.question},
        result,
    )
    result["recordId"] = str(record.id)
    return result


async def get_iching_hexagrams(session: AsyncSession) -> list[dict]:
    rows = list((await session.execute(select(IChingHexagram).order_by(IChingHexagram.seq.asc()))).scalars().all())
    return [_hexagram_dict(item) for item in rows]


def _hexagram_dict(item: IChingHexagram) -> dict[str, Any]:
    return {
        "seq": item.seq,
        "name": item.name,
        "fullName": item.full_name,
        "symbol": item.symbol,
        "upperTrigram": item.upper_trigram,
        "lowerTrigram": item.lower_trigram,
        "binary": item.binary,
        "keywords": item.keywords,
        "interpretation": item.interpretation,
        "advice": item.advice,
    }


def _coin_line(rng: secrets.SystemRandom) -> int:
    total = 0
    for _ in range(3):
        total += 3 if rng.random() < 0.5 else 2
    return total


async def cast_iching(session: AsyncSession, user: User, payload: IChingCastRequest) -> dict[str, Any]:
    coin_rng = secrets.SystemRandom()
    values = [_coin_line(coin_rng) for _ in range(6)]
    lines = []
    original_bits = []
    changed_bits = []
    moving_lines = []
    for pos, value in enumerate(values, start=1):
        is_yang = value in (7, 9)
        is_moving = value in (6, 9)
        bit = "1" if is_yang else "0"
        original_bits.append(bit)
        changed_bits.append(("0" if is_yang else "1") if is_moving else bit)
        if is_moving:
            moving_lines.append(pos)
        lines.append(
            {
                "position": pos,
                "value": value,
                "yinYang": "yang" if is_yang else "yin",
                "moving": is_moving,
                "symbol": "—" if is_yang else "--",
                "valueText": {
                    6: "老阴（动爻）",
                    7: "少阳",
                    8: "少阴",
                    9: "老阳（动爻）",
                }[value],
            }
        )
    rows = list((await session.execute(select(IChingHexagram))).scalars().all())
    by_binary = {item.binary: item for item in rows}
    original = by_binary.get("".join(original_bits))
    if original is None:
        raise AppError(50000, "六十四卦数据未配置完整")
    changed = None
    if moving_lines:
        changed_item = by_binary.get("".join(changed_bits))
        if changed_item is not None:
            changed = _hexagram_dict(changed_item)
    result = {
        "method": payload.method,
        "methodText": "时间起卦" if payload.method == "time" else "铜钱起卦",
        "question": (payload.question or "").strip() or None,
        "lines": lines,
        "original": _hexagram_dict(original),
        "changed": changed,
        "movingLines": moving_lines,
        "disclaimer": DISCLAIMER,
    }
    title = f"{original.full_name} · 周易起卦"
    record = await _create_record(
        session,
        user.id,
        "iching",
        title,
        payload.question,
        {
            "method": payload.method,
            "question": payload.question,
            "values": values,
        },
        result,
    )
    result["recordId"] = str(record.id)
    return result


# ---------------- 占星术 ----------------


async def create_astrology_chart(session: AsyncSession, user: User, payload: AstrologyChartRequest) -> dict[str, Any]:
    city = get_city(payload.cityId)
    if city is None:
        raise AppError(40003, "请选择出生城市")
    try:
        birth_local = datetime.strptime(f"{payload.birthDate} {payload.birthTime}", "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise AppError(40003, "出生日期或时间格式不正确") from exc
    if birth_local.year < 1900 or birth_local.year > 2100:
        raise AppError(40003, "仅支持 1900-2100 年之间的出生时间")
    if birth_local > datetime.now():
        raise AppError(40003, "出生时间不能晚于当前时间")

    chart = astrology.calculate_chart(
        birth_local,
        city["lat"],
        city["lng"],
        city["timezone"],
        payload.houseSystem,
    )

    signs = {item.code: item for item in (await session.execute(select(AstroSign))).scalars().all()}
    planets_db = {item.code: item for item in (await session.execute(select(AstroPlanet))).scalars().all()}
    houses_db = {item.house_no: item for item in (await session.execute(select(AstroHouse))).scalars().all()}
    aspects_db = list((await session.execute(select(AstroAspect))).scalars().all())
    aspect_rules = [
        {
            "code": item.code,
            "angle": item.angle,
            "name_cn": item.name_cn,
            "symbol": item.symbol,
            "nature": item.nature,
            "orb": item.orb,
            "description": item.description,
        }
        for item in aspects_db
    ]

    planets_result = []
    for item in chart["planets"]:
        planet_meta = planets_db.get(item["code"])
        sign_meta = signs.get(item["sign"]["code"])
        house_meta = houses_db.get(item["house"])
        meaning = planet_meta.meaning if planet_meta else ""
        sign_keywords = sign_meta.keywords if sign_meta and sign_meta.keywords else ""
        house_desc = house_meta.description if house_meta and house_meta.description else ""
        interpretation = (
            f"{meaning} 落在{item['sign']['name']}，表现为{sign_keywords or item['sign']['name']}的特质；"
            f"位于第{item['house']}宫，{house_desc}"
        ).strip()
        planets_result.append(
            {
                "code": item["code"],
                "name": planet_meta.name_cn if planet_meta else item["name"],
                "symbol": planet_meta.symbol if planet_meta else "",
                "keywords": planet_meta.keywords if planet_meta else "",
                "meaning": meaning,
                "longitude": item["longitude"],
                "sign": item["sign"],
                "house": item["house"],
                "houseName": house_meta.name if house_meta else f"第{item['house']}宫",
                "retrograde": item["retrograde"],
                "interpretation": interpretation,
            }
        )

    houses_result = []
    for item in chart["houses"]:
        meta = houses_db.get(item["house"])
        houses_result.append(
            {
                **item,
                "name": meta.name if meta else f"第{item['house']}宫",
                "keywords": meta.keywords if meta else "",
                "description": meta.description if meta else "",
            }
        )

    aspects = astrology.compute_aspects(chart["planets"], chart["angles"], aspect_rules)
    for item in aspects:
        item["interpretation"] = (
            f"{item['point1Name']}与{item['point2Name']}呈{item['aspectName']}"
            f"（{item['nature']}，容许度{item['orb']}°）：{item['description']}"
        )

    asc = chart["angles"]["asc"]
    mc = chart["angles"]["mc"]
    angles = {
        "asc": {
            "name": "上升",
            "longitude": asc["longitude"],
            "sign": {k: asc[k] for k in ("code", "name", "element", "modality", "degree", "degreeText")},
        },
        "mc": {
            "name": "天顶",
            "longitude": mc["longitude"],
            "sign": {k: mc[k] for k in ("code", "name", "element", "modality", "degree", "degreeText")},
        },
    }
    sun = next((p for p in planets_result if p["code"] == "sun"), None)
    moon = next((p for p in planets_result if p["code"] == "moon"), None)
    elements = chart["elements"]
    modalities = chart["modalities"]
    dominant_element = max(elements, key=elements.get)
    dominant_modality = max(modalities, key=modalities.get)
    summary = (
        f"太阳{sun['sign']['name'] if sun else ''}、月亮{moon['sign']['name'] if moon else ''}、"
        f"上升{asc['name']}。{dominant_element}能量较突出，{dominant_modality}特质较明显。"
    )
    birth_info = {
        "birthDate": payload.birthDate,
        "birthTime": payload.birthTime,
        "cityId": city["id"],
        "cityName": city["name"],
        "province": city["province"],
        "lat": city["lat"],
        "lng": city["lng"],
        "timezone": city["timezone"],
    }
    result = {
        "kind": "natal",
        "birth": birth_info,
        "houseSystem": payload.houseSystem,
        "houseSystemText": "整宫制" if payload.houseSystem == "whole" else "普拉西度",
        "question": (payload.question or "").strip() or None,
        "summary": summary,
        "planets": planets_result,
        "angles": angles,
        "houses": houses_result,
        "aspects": aspects,
        "elements": elements,
        "modalities": modalities,
        "disclaimer": DISCLAIMER,
    }
    title = f"出生星盘 · {city['name']} {payload.birthDate}"
    record = await _create_record(
        session,
        user.id,
        "astrology",
        title,
        payload.question,
        {**birth_info, "houseSystem": payload.houseSystem},
        result,
    )
    result["recordId"] = str(record.id)
    return result


def _prepare_birth(birth_date: str, birth_time: str, city_id: str) -> tuple[datetime, dict[str, Any]]:
    city = get_city(city_id)
    if city is None:
        raise AppError(40003, "请选择出生城市")
    try:
        birth_local = datetime.strptime(f"{birth_date} {birth_time}", "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise AppError(40003, "出生日期或时间格式不正确") from exc
    if birth_local.year < 1900 or birth_local.year > 2100:
        raise AppError(40003, "仅支持 1900-2100 年之间的出生时间")
    if birth_local > datetime.now():
        raise AppError(40003, "出生时间不能晚于当前时间")
    return birth_local, city


def _side_summary(chart: dict, city: dict, birth_date: str, birth_time: str) -> dict:
    by_code = {item["code"]: item for item in chart["planets"]}
    sun = by_code["sun"]
    moon = by_code["moon"]
    asc = chart["angles"]["asc"]
    planets = []
    for item in chart["planets"]:
        planets.append(
            {
                "code": item["code"],
                "name": item["name"],
                "longitude": item["longitude"],
                "sign": item["sign"],
                "house": item["house"],
                "retrograde": item["retrograde"],
            }
        )
    return {
        "birth": {
            "birthDate": birth_date,
            "birthTime": birth_time,
            "cityId": city["id"],
            "cityName": city["name"],
            "province": city["province"],
            "lat": city["lat"],
            "lng": city["lng"],
            "timezone": city["timezone"],
        },
        "bigThree": {
            "sun": {
                "sign": sun["sign"]["name"],
                "element": sun["sign"]["element"],
                "modality": sun["sign"]["modality"],
                "degreeText": sun["sign"]["degreeText"],
            },
            "moon": {
                "sign": moon["sign"]["name"],
                "element": moon["sign"]["element"],
                "modality": moon["sign"]["modality"],
                "degreeText": moon["sign"]["degreeText"],
            },
            "asc": {
                "sign": asc["name"],
                "element": asc["element"],
                "modality": asc["modality"],
                "degreeText": asc["degreeText"],
            },
        },
        "elements": chart["elements"],
        "modalities": chart["modalities"],
        "planets": planets,
    }


ELEMENT_PAIRS = {
    frozenset({"火象", "风象"}),
    frozenset({"土象", "水象"}),
}


async def create_synastry_chart(session: AsyncSession, user: User, payload: AstrologySynastryRequest) -> dict[str, Any]:
    birth_a, city_a = _prepare_birth(payload.personA.birthDate, payload.personA.birthTime, payload.personA.cityId)
    birth_b, city_b = _prepare_birth(payload.personB.birthDate, payload.personB.birthTime, payload.personB.cityId)
    chart_a = astrology.calculate_chart(birth_a, city_a["lat"], city_a["lng"], city_a["timezone"], payload.houseSystem)
    chart_b = astrology.calculate_chart(birth_b, city_b["lat"], city_b["lng"], city_b["timezone"], payload.houseSystem)
    aspect_rows = list((await session.execute(select(AstroAspect))).scalars().all())
    aspect_rules = [
        {
            "code": item.code,
            "angle": item.angle,
            "name_cn": item.name_cn,
            "symbol": item.symbol,
            "nature": item.nature,
            "orb": item.orb,
            "description": item.description,
        }
        for item in aspect_rows
    ]
    aspects = astrology.compute_synastry_aspects(chart_a["planets"], chart_b["planets"], aspect_rules)
    for item in aspects:
        item["interpretation"] = (
            f"{item['point1Name']}与{item['point2Name']}呈{item['aspectName']}"
            f"（{item['nature']}，容许度{item['orb']}°）：{item['description']}"
        )
    side_a = _side_summary(chart_a, city_a, payload.personA.birthDate, payload.personA.birthTime)
    side_b = _side_summary(chart_b, city_b, payload.personB.birthDate, payload.personB.birthTime)
    harmonious = sum(1 for item in aspects if item["nature"] == "和谐")
    challenging = sum(1 for item in aspects if item["nature"] == "挑战")
    score = 60 + harmonious * 3 - challenging * 2
    elem_a = max(side_a["elements"], key=side_a["elements"].get)
    elem_b = max(side_b["elements"], key=side_b["elements"].get)
    if elem_a == elem_b:
        score += 4
    elif frozenset({elem_a, elem_b}) in ELEMENT_PAIRS:
        score += 3
    score = max(35, min(95, int(round(score))))
    if score >= 80:
        score_level = "和谐默契"
        advice = (
            "两人的星盘互动中有较多和谐能量，相处时容易理解与支持对方。"
            "保持真诚沟通，同时给彼此留出独立空间，关系会更稳定。"
        )
    elif score >= 65:
        score_level = "互补成长"
        advice = (
            "两人之间既有吸引力也有需要磨合的地方，差异可以成为彼此成长的契机。多表达真实需求，避免把小事积累成误解。"
        )
    elif score >= 50:
        score_level = "需要磨合"
        advice = (
            "两人的节奏和表达方式存在一定差异，重要问题适合提前沟通、建立约定。"
            "尊重不同，不必强求一致，耐心比急着改变对方更重要。"
        )
    else:
        score_level = "差异较大"
        advice = (
            "两人的性格能量和互动方式差异较明显，相处时容易产生误解。"
            "保持边界、就事论事地沟通，会更有利于关系的舒适与长久。"
        )
    summary = (
        f"A：太阳{side_a['bigThree']['sun']['sign']}、月亮{side_a['bigThree']['moon']['sign']}、"
        f"上升{side_a['bigThree']['asc']['sign']}；B：太阳{side_b['bigThree']['sun']['sign']}、"
        f"月亮{side_b['bigThree']['moon']['sign']}、上升{side_b['bigThree']['asc']['sign']}。"
        f"合盘互动指数 {score} 分（{score_level}）。"
    )
    result = {
        "kind": "synastry",
        "houseSystem": payload.houseSystem,
        "houseSystemText": "整宫制" if payload.houseSystem == "whole" else "普拉西度",
        "question": (payload.question or "").strip() or None,
        "personA": side_a,
        "personB": side_b,
        "aspects": aspects,
        "score": score,
        "scoreLevel": score_level,
        "summary": summary,
        "advice": advice,
        "disclaimer": DISCLAIMER,
    }
    title = f"合盘 · {city_a['name']} × {city_b['name']}"
    record = await _create_record(
        session,
        user.id,
        "astrology",
        title,
        payload.question,
        {
            "personA": payload.personA.model_dump(),
            "personB": payload.personB.model_dump(),
            "houseSystem": payload.houseSystem,
        },
        result,
    )
    result["recordId"] = str(record.id)
    return result


# ---------------- 记录 ----------------


def _record_dict(item: DivinationRecord, include_result: bool = True) -> dict[str, Any]:
    data = {
        "id": str(item.id),
        "category": item.category,
        "categoryText": CATEGORY_TEXT.get(item.category, item.category),
        "title": item.title,
        "question": item.question,
        "createdAt": dt(item.created_at),
    }
    if include_result:
        data["result"] = item.result_json
    return data


async def list_records(session: AsyncSession, user: User, category: str | None = None) -> list[dict]:
    stmt = select(DivinationRecord).where(DivinationRecord.user_id == user.id)
    if category:
        if category not in CATEGORY_TEXT:
            raise AppError(40003, "记录类型参数不合法")
        stmt = stmt.where(DivinationRecord.category == category)
    rows = await session.execute(stmt.order_by(DivinationRecord.created_at.desc(), DivinationRecord.id.desc()))
    return [_record_dict(item, include_result=True) for item in rows.scalars().all()]


async def get_record(session: AsyncSession, user: User, record_id: int) -> dict[str, Any]:
    item = (
        await session.execute(
            select(DivinationRecord).where(
                DivinationRecord.id == record_id,
                DivinationRecord.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise AppError(40401, "记录不存在")
    return _record_dict(item, include_result=True)


async def delete_record(session: AsyncSession, user: User, record_id: int) -> None:
    item = (
        await session.execute(
            select(DivinationRecord).where(
                DivinationRecord.id == record_id,
                DivinationRecord.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise AppError(40401, "记录不存在")
    await session.delete(item)
    await session.commit()


# ---------------- 后台内容管理 ----------------


async def admin_list_records(
    session: AsyncSession,
    *,
    page: int,
    page_size: int,
    category: str | None = None,
    keyword: str | None = None,
) -> dict[str, Any]:
    filters = []
    if category and category != "all":
        if category not in CATEGORY_TEXT:
            raise AppError(40003, "记录类型参数不合法")
        filters.append(DivinationRecord.category == category)
    if keyword and keyword.strip():
        token = f"%{keyword.strip()}%"
        filters.append(
            or_(
                User.nickname.like(token),
                User.real_name.like(token),
                User.phone.like(token),
                DivinationRecord.title.like(token),
                DivinationRecord.question.like(token),
            )
        )
    total = await session.scalar(
        select(func.count())
        .select_from(DivinationRecord)
        .join(User, User.id == DivinationRecord.user_id)
        .where(*filters)
    )
    rows = await session.execute(
        select(DivinationRecord, User)
        .join(User, User.id == DivinationRecord.user_id)
        .where(*filters)
        .order_by(DivinationRecord.created_at.desc(), DivinationRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = []
    for record, user in rows.all():
        items.append(
            {
                "id": str(record.id),
                "userId": str(user.id),
                "nickname": user.nickname or "微信用户",
                "realName": user.real_name,
                "phone": user.phone,
                "category": record.category,
                "categoryText": CATEGORY_TEXT.get(record.category, record.category),
                "title": record.title,
                "question": record.question,
                "createdAt": dt(record.created_at),
            }
        )
    cat_rows = await session.execute(
        select(DivinationRecord.category, func.count()).group_by(DivinationRecord.category)
    )
    cat_counts = {cat: int(cnt) for cat, cnt in cat_rows.all()}
    stats = [
        {
            "category": code,
            "categoryText": text,
            "count": cat_counts.get(code, 0),
        }
        for code, text in CATEGORY_TEXT.items()
    ]
    return {
        "list": items,
        "page": page,
        "pageSize": page_size,
        "total": int(total or 0),
        "stats": stats,
    }


async def admin_get_record(session: AsyncSession, record_id: int) -> dict[str, Any]:
    row = (
        await session.execute(
            select(DivinationRecord, User)
            .join(User, User.id == DivinationRecord.user_id)
            .where(DivinationRecord.id == record_id)
        )
    ).first()
    if row is None:
        raise AppError(40401, "记录不存在")
    record, user = row
    return {
        "id": str(record.id),
        "userId": str(user.id),
        "nickname": user.nickname or "微信用户",
        "realName": user.real_name,
        "phone": user.phone,
        "category": record.category,
        "categoryText": CATEGORY_TEXT.get(record.category, record.category),
        "title": record.title,
        "question": record.question,
        "createdAt": dt(record.created_at),
        "input": record.input_json,
        "result": record.result_json,
    }


async def admin_list_tarot_cards(session: AsyncSession) -> list[dict]:
    return await get_tarot_cards(session)


async def admin_update_tarot_card(session: AsyncSession, card_no: int, payload: TarotCardUpdateRequest) -> dict:
    card = await session.get(TarotCard, card_no)
    if card is None:
        raise AppError(40401, "塔罗牌不存在")
    card.keyword = (payload.keyword or "").strip() or None
    card.keywords_upright = (payload.keywords_upright or "").strip() or None
    card.meaning_upright = (payload.meaning_upright or "").strip() or None
    card.meaning_reversed = (payload.meaning_reversed or "").strip() or None
    card.element = (payload.element or "").strip() or None
    card.astrology = (payload.astrology or "").strip() or None
    await session.commit()
    await session.refresh(card)
    return _tarot_card_dict(card)


async def admin_save_spread(session: AsyncSession, code: str | None, payload: TarotSpreadSaveRequest) -> dict:
    spread_code = (code or payload.code).strip().lower()
    if not spread_code:
        raise AppError(40003, "牌阵编码不能为空")
    positions = [str(item).strip() for item in payload.positions if str(item).strip()]
    if not positions:
        raise AppError(40003, "请至少填写一个牌位名称")
    spread = await session.get(TarotSpread, spread_code)
    if spread is None:
        spread = TarotSpread(
            code=spread_code,
            name="",
            positions=[],
            card_count=len(positions),
        )
        session.add(spread)
    spread.name = payload.name.strip()
    spread.description = (payload.description or "").strip() or None
    spread.positions = positions
    spread.card_count = len(positions)
    spread.enabled = int(payload.enabled)
    spread.sort = payload.sort
    await session.commit()
    await session.refresh(spread)
    return {
        "code": spread.code,
        "name": spread.name,
        "description": spread.description,
        "positions": spread.positions,
        "cardCount": spread.card_count,
        "enabled": bool(spread.enabled),
        "sort": spread.sort,
    }


async def admin_delete_spread(session: AsyncSession, code: str) -> None:
    spread = await session.get(TarotSpread, code)
    if spread is None:
        raise AppError(40401, "牌阵不存在")
    await session.delete(spread)
    await session.commit()


def _sign_admin_dict(item: AstroSign) -> dict:
    return {
        "code": item.code,
        "nameCn": item.name_cn,
        "nameEn": item.name_en,
        "dates": item.dates,
        "element": item.element,
        "modality": item.modality,
        "keywords": item.keywords,
        "description": item.description,
        "personality": item.personality,
        "love": item.love,
        "career": item.career,
        "compatibility": item.compatibility,
    }


async def admin_update_sign(session: AsyncSession, code: str, payload: AstroSignUpdateRequest) -> dict:
    item = await session.get(AstroSign, code)
    if item is None:
        raise AppError(40401, "星座不存在")
    item.name_cn = payload.name_cn.strip()
    item.dates = (payload.dates or "").strip() or None
    item.element = (payload.element or "").strip() or None
    item.modality = (payload.modality or "").strip() or None
    item.keywords = (payload.keywords or "").strip() or None
    item.description = (payload.description or "").strip() or None
    item.personality = (payload.personality or "").strip() or None
    item.love = (payload.love or "").strip() or None
    item.career = (payload.career or "").strip() or None
    item.compatibility = (payload.compatibility or "").strip() or None
    await session.commit()
    await session.refresh(item)
    return _sign_admin_dict(item)


def _planet_admin_dict(item: AstroPlanet) -> dict:
    return {
        "code": item.code,
        "nameCn": item.name_cn,
        "nameEn": item.name_en,
        "symbol": item.symbol,
        "keywords": item.keywords,
        "meaning": item.meaning,
        "sort": item.sort,
    }


async def admin_update_planet(session: AsyncSession, code: str, payload: AstroPlanetUpdateRequest) -> dict:
    item = await session.get(AstroPlanet, code)
    if item is None:
        raise AppError(40401, "行星不存在")
    item.name_cn = payload.name_cn.strip()
    item.keywords = (payload.keywords or "").strip() or None
    item.meaning = (payload.meaning or "").strip() or None
    item.sort = payload.sort
    await session.commit()
    await session.refresh(item)
    return _planet_admin_dict(item)


def _house_admin_dict(item: AstroHouse) -> dict:
    return {
        "houseNo": item.house_no,
        "name": item.name,
        "keywords": item.keywords,
        "description": item.description,
    }


async def admin_update_house(session: AsyncSession, house_no: int, payload: AstroHouseUpdateRequest) -> dict:
    item = await session.get(AstroHouse, house_no)
    if item is None:
        raise AppError(40401, "宫位不存在")
    item.name = payload.name.strip()
    item.keywords = (payload.keywords or "").strip() or None
    item.description = (payload.description or "").strip() or None
    await session.commit()
    await session.refresh(item)
    return _house_admin_dict(item)


def _aspect_admin_dict(item: AstroAspect) -> dict:
    return {
        "code": item.code,
        "angle": item.angle,
        "nameCn": item.name_cn,
        "symbol": item.symbol,
        "nature": item.nature,
        "orb": item.orb,
        "description": item.description,
    }


async def admin_update_aspect(session: AsyncSession, code: str, payload: AstroAspectUpdateRequest) -> dict:
    item = await session.get(AstroAspect, code)
    if item is None:
        raise AppError(40401, "相位不存在")
    item.name_cn = payload.name_cn.strip()
    item.nature = (payload.nature or "").strip() or None
    item.orb = payload.orb
    item.description = (payload.description or "").strip() or None
    await session.commit()
    await session.refresh(item)
    return _aspect_admin_dict(item)


def _hexagram_admin_dict(item: IChingHexagram) -> dict:
    return _hexagram_dict(item)


async def admin_update_hexagram(session: AsyncSession, seq: int, payload: IChingUpdateRequest) -> dict:
    item = await session.get(IChingHexagram, seq)
    if item is None:
        raise AppError(40401, "卦象不存在")
    item.name = payload.name.strip()
    item.full_name = payload.full_name.strip()
    item.keywords = (payload.keywords or "").strip() or None
    item.interpretation = (payload.interpretation or "").strip() or None
    item.advice = (payload.advice or "").strip() or None
    await session.commit()
    await session.refresh(item)
    return _hexagram_admin_dict(item)


async def admin_list_planets(session: AsyncSession) -> list[dict]:
    rows = await session.execute(select(AstroPlanet).order_by(AstroPlanet.sort.asc(), AstroPlanet.code.asc()))
    return [_planet_admin_dict(item) for item in rows.scalars().all()]


async def admin_list_houses(session: AsyncSession) -> list[dict]:
    rows = await session.execute(select(AstroHouse).order_by(AstroHouse.house_no.asc()))
    return [_house_admin_dict(item) for item in rows.scalars().all()]


async def admin_list_aspects(session: AsyncSession) -> list[dict]:
    rows = await session.execute(select(AstroAspect).order_by(AstroAspect.angle.asc()))
    return [_aspect_admin_dict(item) for item in rows.scalars().all()]


async def admin_list_hexagrams(session: AsyncSession) -> list[dict]:
    rows = await session.execute(select(IChingHexagram).order_by(IChingHexagram.seq.asc()))
    return [_hexagram_admin_dict(item) for item in rows.scalars().all()]


async def admin_list_signs(session: AsyncSession) -> list[dict]:
    rows = await session.execute(select(AstroSign))
    by_code = {item.code: item for item in rows.scalars().all()}
    return [_sign_admin_dict(by_code[code]) for code in [item[0] for item in astrology.SIGNS] if code in by_code]


# ---------------- 文化对照与运营统计 ----------------


def _culture_dict(item: DivinationCulture, admin: bool = False) -> dict[str, Any]:
    data = {
        "id": str(item.id),
        "category": item.category,
        "title": item.title,
        "subtitle": item.subtitle,
        "content": item.content,
        "sort": item.sort,
    }
    if admin:
        data["status"] = bool(item.status)
        data["updatedAt"] = dt(item.updated_at)
    return data


async def get_public_culture(session: AsyncSession) -> list[dict]:
    rows = await session.execute(
        select(DivinationCulture)
        .where(DivinationCulture.status == 1)
        .order_by(DivinationCulture.sort.desc(), DivinationCulture.id.asc())
    )
    return [_culture_dict(item) for item in rows.scalars().all()]


async def admin_list_culture(session: AsyncSession) -> list[dict]:
    rows = await session.execute(
        select(DivinationCulture).order_by(DivinationCulture.sort.desc(), DivinationCulture.id.asc())
    )
    return [_culture_dict(item, admin=True) for item in rows.scalars().all()]


def _parse_culture_id(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "文化内容不存在") from exc


async def admin_save_culture(
    session: AsyncSession, culture_id: int | None, payload: DivinationCultureSaveRequest
) -> dict:
    title = payload.title.strip()
    content = payload.content.strip()
    if not title:
        raise AppError(40003, "请输入标题")
    if not content:
        raise AppError(40003, "请输入正文内容")
    item = await session.get(DivinationCulture, culture_id) if culture_id else None
    if culture_id and item is None:
        raise AppError(40401, "文化内容不存在")
    if item is None:
        item = DivinationCulture(id=next_id())
        session.add(item)
    item.category = payload.category.strip() or "元素对照"
    item.title = title
    item.subtitle = (payload.subtitle or "").strip() or None
    item.content = content
    item.sort = payload.sort
    item.status = int(payload.status)
    await session.commit()
    await session.refresh(item)
    return _culture_dict(item, admin=True)


async def admin_delete_culture(session: AsyncSession, culture_id: str) -> None:
    item = await session.get(DivinationCulture, _parse_culture_id(culture_id))
    if item is None:
        raise AppError(40401, "文化内容不存在")
    await session.delete(item)
    await session.commit()


async def admin_stats(session: AsyncSession) -> dict[str, Any]:
    total_records = int(await session.scalar(select(func.count()).select_from(DivinationRecord)) or 0)
    total_users = int(await session.scalar(select(func.count(func.distinct(DivinationRecord.user_id)))) or 0)
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_records = int(
        await session.scalar(
            select(func.count()).select_from(DivinationRecord).where(DivinationRecord.created_at >= today_start)
        )
        or 0
    )
    category_rows = await session.execute(
        select(DivinationRecord.category, func.count()).group_by(DivinationRecord.category)
    )
    category_counts = {cat: int(cnt) for cat, cnt in category_rows.all()}
    category_stats = [
        {
            "category": code,
            "categoryText": text,
            "count": category_counts.get(code, 0),
        }
        for code, text in CATEGORY_TEXT.items()
    ]

    # 最近 7 天趋势
    week_start = today_start - timedelta(days=6)
    trend_rows = await session.execute(
        select(
            func.date_format(DivinationRecord.created_at, "%Y-%m-%d"),
            func.count(),
        )
        .where(DivinationRecord.created_at >= week_start)
        .group_by(func.date_format(DivinationRecord.created_at, "%Y-%m-%d"))
    )
    trend_map = {str(day): int(cnt) for day, cnt in trend_rows.all()}
    today_date = date.today()
    trend = []
    for offset in range(6, -1, -1):
        day = (today_date - timedelta(days=offset)).isoformat()
        trend.append({"date": day, "count": trend_map.get(day, 0)})

    # 塔罗牌阵使用排行
    tarot_rows = await session.execute(
        select(DivinationRecord.title, func.count())
        .where(DivinationRecord.category == "tarot")
        .group_by(DivinationRecord.title)
        .order_by(func.count().desc())
        .limit(10)
    )
    tarot_ranking = [{"name": name, "count": int(count)} for name, count in tarot_rows.all()]

    # 占星类型（本命盘/合盘）
    kind_expr = func.json_unquote(func.json_extract(DivinationRecord.result_json, "$.kind"))
    kind_rows = await session.execute(
        select(kind_expr, func.count()).where(DivinationRecord.category == "astrology").group_by(kind_expr)
    )
    kind_counts = {"natal": 0, "synastry": 0}
    for kind, count in kind_rows.all():
        key = kind or "natal"
        kind_counts[key] = kind_counts.get(key, 0) + int(count)
    astrology_stats = [
        {"kind": "natal", "label": "出生星盘", "count": kind_counts.get("natal", 0)},
        {"kind": "synastry", "label": "双人合盘", "count": kind_counts.get("synastry", 0)},
    ]

    content_counts = {
        "tarotCards": int(await session.scalar(select(func.count()).select_from(TarotCard)) or 0),
        "spreads": int(await session.scalar(select(func.count()).select_from(TarotSpread)) or 0),
        "enabledSpreads": int(
            await session.scalar(select(func.count()).select_from(TarotSpread).where(TarotSpread.enabled == 1)) or 0
        ),
        "signs": int(await session.scalar(select(func.count()).select_from(AstroSign)) or 0),
        "hexagrams": int(await session.scalar(select(func.count()).select_from(IChingHexagram)) or 0),
        "culture": int(await session.scalar(select(func.count()).select_from(DivinationCulture)) or 0),
        "fortuneSigns": int(await session.scalar(select(func.count()).select_from(FortuneSign)) or 0),
        "dreamEntries": int(await session.scalar(select(func.count()).select_from(DreamEntry)) or 0),
    }
    return {
        "totalRecords": total_records,
        "totalUsers": total_users,
        "todayRecords": today_records,
        "categoryStats": category_stats,
        "trend": trend,
        "tarotRanking": tarot_ranking,
        "astrologyStats": astrology_stats,
        "contentCounts": content_counts,
    }
