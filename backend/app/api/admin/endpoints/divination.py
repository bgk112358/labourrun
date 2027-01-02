from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.admin.deps import require_permission
from app.api.deps import DbSession
from app.core.exceptions import AppError
from app.models import AdminUser
from app.schemas.divination import (
    AstroAspectUpdateRequest,
    AstroHouseUpdateRequest,
    AstroPlanetUpdateRequest,
    AstroSignUpdateRequest,
    DivinationCultureSaveRequest,
    DreamEntrySaveRequest,
    FortuneSignUpdateRequest,
    IChingUpdateRequest,
    TarotCardUpdateRequest,
    TarotSpreadSaveRequest,
)
from app.services import divination as divination_service
from app.services import fortune_dream
from app.services.divination import parse_record_id
from app.utils.response import ok

router = APIRouter(prefix="/divination", tags=["admin-divination"])

DivinationAdmin = Annotated[AdminUser, Depends(require_permission("divination:manage"))]


def _int(value: str, message: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, message) from exc


@router.get("/records")
async def records(
    db: DbSession,
    admin: DivinationAdmin,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100, alias="pageSize"),
    category: str | None = Query(default=None, max_length=20),
    keyword: str | None = Query(default=None, max_length=100),
) -> dict:
    del admin
    return ok(
        await divination_service.admin_list_records(
            db, page=page, page_size=page_size, category=category, keyword=keyword
        )
    )


@router.get("/records/{record_id}")
async def record_detail(
    record_id: str,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_get_record(db, parse_record_id(record_id)))


@router.get("/stats")
async def stats(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok(await divination_service.admin_stats(db))


@router.get("/culture")
async def culture_list(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_culture(db)})


@router.post("/culture")
async def culture_create(
    payload: DivinationCultureSaveRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_save_culture(db, None, payload))


@router.put("/culture/{culture_id}")
async def culture_update(
    culture_id: str,
    payload: DivinationCultureSaveRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    try:
        cid = int(culture_id)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "文化内容不存在") from exc
    return ok(await divination_service.admin_save_culture(db, cid, payload))


@router.delete("/culture/{culture_id}")
async def culture_delete(
    culture_id: str,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    await divination_service.admin_delete_culture(db, culture_id)
    return ok(None)


@router.get("/tarot/cards")
async def tarot_cards(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_tarot_cards(db)})


@router.put("/tarot/cards/{card_no}")
async def update_tarot_card(
    card_no: str,
    payload: TarotCardUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_update_tarot_card(db, _int(card_no, "塔罗牌不存在"), payload))


@router.get("/tarot/spreads")
async def tarot_spreads(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.get_tarot_spreads(db, include_disabled=True)})


@router.post("/tarot/spreads")
async def create_spread(
    payload: TarotSpreadSaveRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_save_spread(db, payload.code, payload))


@router.put("/tarot/spreads/{code}")
async def update_spread(
    code: str,
    payload: TarotSpreadSaveRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_save_spread(db, code, payload))


@router.delete("/tarot/spreads/{code}")
async def delete_spread(
    code: str,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    await divination_service.admin_delete_spread(db, code)
    return ok(None)


@router.get("/signs")
async def signs(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_signs(db)})


@router.put("/signs/{code}")
async def update_sign(
    code: str,
    payload: AstroSignUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_update_sign(db, code, payload))


@router.get("/planets")
async def planets(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_planets(db)})


@router.put("/planets/{code}")
async def update_planet(
    code: str,
    payload: AstroPlanetUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_update_planet(db, code, payload))


@router.get("/houses")
async def houses(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_houses(db)})


@router.put("/houses/{house_no}")
async def update_house(
    house_no: str,
    payload: AstroHouseUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_update_house(db, _int(house_no, "宫位不存在"), payload))


@router.get("/aspects")
async def aspects(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_aspects(db)})


@router.put("/aspects/{code}")
async def update_aspect(
    code: str,
    payload: AstroAspectUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_update_aspect(db, code, payload))


@router.get("/hexagrams")
async def hexagrams(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await divination_service.admin_list_hexagrams(db)})


@router.put("/hexagrams/{seq}")
async def update_hexagram(
    seq: str,
    payload: IChingUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await divination_service.admin_update_hexagram(db, _int(seq, "卦象不存在"), payload))


@router.get("/fortune/signs")
async def fortune_signs(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await fortune_dream.admin_list_fortune_signs(db)})


@router.put("/fortune/signs/{sign_no}")
async def update_fortune_sign(
    sign_no: str,
    payload: FortuneSignUpdateRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await fortune_dream.admin_update_fortune_sign(db, _int(sign_no, "签文不存在"), payload))


@router.get("/dream/entries")
async def dream_entries(db: DbSession, admin: DivinationAdmin) -> dict:
    del admin
    return ok({"list": await fortune_dream.admin_list_dream_entries(db)})


@router.post("/dream/entries")
async def create_dream_entry(
    payload: DreamEntrySaveRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await fortune_dream.admin_save_dream_entry(db, None, payload))


@router.put("/dream/entries/{entry_id}")
async def update_dream_entry(
    entry_id: str,
    payload: DreamEntrySaveRequest,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    return ok(await fortune_dream.admin_save_dream_entry(db, _int(entry_id, "梦象词条不存在"), payload))


@router.delete("/dream/entries/{entry_id}")
async def delete_dream_entry(
    entry_id: str,
    db: DbSession,
    admin: DivinationAdmin,
) -> dict:
    del admin
    await fortune_dream.admin_delete_dream_entry(db, _int(entry_id, "梦象词条不存在"))
    return ok(None)
