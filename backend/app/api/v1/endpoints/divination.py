from pathlib import Path

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse

from app.api.deps import CurrentUser, DbSession
from app.core.exceptions import AppError
from app.schemas.divination import (
    AstrologyChartRequest,
    AstrologySynastryRequest,
    DivinationInterpretRequest,
    DreamAnalyzeRequest,
    FortuneDrawRequest,
    IChingCastRequest,
    TarotDrawRequest,
)
from app.services import divination as divination_service
from app.services import divination_interpret, fortune_dream
from app.services.divination import parse_record_id
from app.utils.response import ok

router = APIRouter(prefix="/divination", tags=["divination"])

TAROT_IMAGE_TOTAL = 78
TAROT_IMAGE_DIR = Path(__file__).resolve().parents[3] / "static" / "tarot"


@router.get("/cities")
async def cities(keyword: str | None = Query(default=None, max_length=50)) -> dict:
    return ok({"list": divination_service.city_list(keyword)})


@router.get("/culture")
async def culture(db: DbSession) -> dict:
    return ok({"list": await divination_service.get_public_culture(db)})


@router.get("/signs")
async def signs(db: DbSession) -> dict:
    return ok({"list": await divination_service.get_signs(db)})


@router.get("/tarot/spreads")
async def tarot_spreads(db: DbSession) -> dict:
    return ok({"list": await divination_service.get_tarot_spreads(db)})


@router.get("/tarot/cards")
async def tarot_cards(db: DbSession) -> dict:
    return ok({"list": await divination_service.get_tarot_cards(db)})


@router.get("/tarot/card-image/{card_no}")
async def tarot_card_image(card_no: str) -> FileResponse:
    try:
        number = int(card_no)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, "牌面不存在") from exc
    if number < 0 or number >= TAROT_IMAGE_TOTAL:
        raise AppError(40401, "牌面不存在")
    path = TAROT_IMAGE_DIR / f"card_{number:02d}.jpg"
    if not path.is_file():
        raise AppError(40401, "牌面不存在")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.post("/tarot/draw")
async def tarot_draw(
    payload: TarotDrawRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await divination_service.draw_tarot(db, user, payload))


@router.post("/astrology/chart")
async def astrology_chart(
    payload: AstrologyChartRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await divination_service.create_astrology_chart(db, user, payload))


@router.post("/astrology/synastry")
async def astrology_synastry(
    payload: AstrologySynastryRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await divination_service.create_synastry_chart(db, user, payload))


@router.get("/iching/hexagrams")
async def iching_hexagrams(db: DbSession) -> dict:
    return ok({"list": await divination_service.get_iching_hexagrams(db)})


@router.post("/iching/cast")
async def iching_cast(
    payload: IChingCastRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await divination_service.cast_iching(db, user, payload))


@router.post("/fortune/draw")
async def fortune_draw(
    payload: FortuneDrawRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await fortune_dream.draw_fortune(db, user, payload))


@router.post("/dream/analyze")
async def dream_analyze(
    payload: DreamAnalyzeRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await fortune_dream.analyze_dream(db, user, payload))


@router.get("/dream/hot")
async def dream_hot(db: DbSession) -> dict:
    return ok({"list": await fortune_dream.dream_hot(db)})


@router.post("/interpret")
async def interpret(
    payload: DivinationInterpretRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await divination_interpret.interpret_record(db, user, payload))


@router.get("/records")
async def records(
    db: DbSession,
    user: CurrentUser,
    category: str | None = Query(default=None, max_length=20),
) -> dict:
    return ok({"list": await divination_service.list_records(db, user, category)})


@router.get("/records/{record_id}")
async def record_detail(
    record_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await divination_service.get_record(db, user, parse_record_id(record_id)))


@router.delete("/records/{record_id}")
async def record_delete(
    record_id: str,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    await divination_service.delete_record(db, user, parse_record_id(record_id))
    return ok(None)
