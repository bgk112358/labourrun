import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.deps import CurrentUser, DbSession
from app.core.exceptions import AppError
from app.core.security import decode_token
from app.db.session import SessionLocal
from app.schemas.buzzer import (
    BuzzerAnswerRequest,
    BuzzerChannelCreateRequest,
    BuzzerChannelJoinRequest,
    BuzzerInitiatorRequest,
    BuzzerJudgeRequest,
    BuzzerOwnerTransferRequest,
    BuzzerRoundCreateRequest,
)
from app.services import buzzer as buzzer_service
from app.services.buzzer_ws import hub
from app.utils.response import ok

router = APIRouter(prefix="/buzzer", tags=["buzzer"])


def _id(value: str, message: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise AppError(40401, message) from exc


@router.get("/channels")
async def channels(db: DbSession, user: CurrentUser) -> dict:
    return ok({"list": await buzzer_service.lobby(db, user)})


@router.post("/channels")
async def create_channel(payload: BuzzerChannelCreateRequest, db: DbSession, user: CurrentUser) -> dict:
    return ok(await buzzer_service.create_channel(db, user, payload))


@router.post("/channels/join")
async def join_channel(payload: BuzzerChannelJoinRequest, db: DbSession, user: CurrentUser) -> dict:
    return ok(await buzzer_service.join_channel(db, user, payload))


@router.get("/channels/{channel_id}")
async def channel_state(channel_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(await buzzer_service.get_state(db, user, _id(channel_id, "频道不存在")))


@router.post("/channels/{channel_id}/leave")
async def leave_channel(channel_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(await buzzer_service.leave_channel(db, user, _id(channel_id, "频道不存在")))


@router.post("/channels/{channel_id}/transfer-owner")
async def transfer_owner(
    channel_id: str,
    payload: BuzzerOwnerTransferRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await buzzer_service.transfer_owner(db, user, _id(channel_id, "频道不存在"), payload))


@router.post("/channels/{channel_id}/dissolve")
async def dissolve_channel(channel_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(await buzzer_service.dissolve_channel(db, user, _id(channel_id, "频道不存在")))


@router.post("/channels/{channel_id}/initiator")
async def set_initiator(
    channel_id: str,
    payload: BuzzerInitiatorRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await buzzer_service.set_initiator(db, user, _id(channel_id, "频道不存在"), payload))


@router.post("/channels/{channel_id}/rounds")
async def create_round(
    channel_id: str,
    payload: BuzzerRoundCreateRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(await buzzer_service.create_round(db, user, _id(channel_id, "频道不存在"), payload))


@router.post("/channels/{channel_id}/rounds/{round_id}/start")
async def start_round(channel_id: str, round_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(
        await buzzer_service.start_round(
            db,
            user,
            _id(channel_id, "频道不存在"),
            _id(round_id, "题目不存在"),
        )
    )


@router.post("/channels/{channel_id}/rounds/{round_id}/buzz")
async def buzz_round(channel_id: str, round_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(
        await buzzer_service.buzz(
            db,
            user,
            _id(channel_id, "频道不存在"),
            _id(round_id, "题目不存在"),
        )
    )


@router.post("/channels/{channel_id}/rounds/{round_id}/answer")
async def submit_answer(
    channel_id: str,
    round_id: str,
    payload: BuzzerAnswerRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await buzzer_service.submit_answer(
            db,
            user,
            _id(channel_id, "频道不存在"),
            _id(round_id, "题目不存在"),
            payload,
        )
    )


@router.post("/channels/{channel_id}/rounds/{round_id}/reveal")
async def reveal_round(channel_id: str, round_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(
        await buzzer_service.reveal_round(
            db,
            user,
            _id(channel_id, "频道不存在"),
            _id(round_id, "题目不存在"),
        )
    )


@router.post("/channels/{channel_id}/rounds/{round_id}/judge")
async def judge_round(
    channel_id: str,
    round_id: str,
    payload: BuzzerJudgeRequest,
    db: DbSession,
    user: CurrentUser,
) -> dict:
    return ok(
        await buzzer_service.judge_round(
            db,
            user,
            _id(channel_id, "频道不存在"),
            _id(round_id, "题目不存在"),
            payload,
        )
    )


@router.post("/channels/{channel_id}/destroy-confirm")
async def destroy_confirm(channel_id: str, db: DbSession, user: CurrentUser) -> dict:
    return ok(await buzzer_service.confirm_destroy(db, user, _id(channel_id, "频道不存在")))


@router.websocket("/ws")
async def buzzer_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    channel_id = 0
    user_id = 0
    user = None
    try:
        channel_id = int(websocket.query_params.get("channelId") or "")
        token = websocket.query_params.get("token") or ""
        payload = decode_token(token)
        if payload.get("type") != "user" or not payload.get("sub"):
            raise AppError(40001, "登录凭证无效")
        user_id = int(payload["sub"])
        async with SessionLocal() as session:
            user, _channel, _member = await buzzer_service.ws_auth_member(session, user_id, channel_id)
    except AppError as exc:
        try:
            await websocket.send_text(
                json.dumps(
                    {"type": "error", "data": {"code": exc.code, "message": exc.message}},
                    ensure_ascii=False,
                )
            )
            code = 4401 if exc.code == 40001 else 4403
            if exc.code == 40401:
                code = 4404
            await websocket.close(code=code)
        except Exception:
            pass
        return
    except Exception:
        try:
            await websocket.close(code=4400)
        except Exception:
            pass
        return

    conn = hub.register(channel_id, user_id, websocket)
    try:
        async with SessionLocal() as session:
            state = await buzzer_service.ws_initial_state(session, user, channel_id)
        await websocket.send_text(json.dumps({"type": "state", "reason": "init", "data": state}, ensure_ascii=False))
        try:
            await buzzer_service.notify_presence(channel_id)
        except Exception:
            pass
        while True:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except Exception:
                continue
            if isinstance(message, dict) and message.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong", "serverTimeMs": buzzer_service.now_ms()}))
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        hub.unregister(channel_id, conn)
        try:
            await buzzer_service.notify_presence(channel_id)
        except Exception:
            pass
