import asyncio
import json
import logging
import time
import urllib.parse
import urllib.request
from typing import Any

from app.core.config import settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_JSCODE_URL = "https://api.weixin.qq.com/sns/jscode2session"
_ACCESS_TOKEN_URL = "https://api.weixin.qq.com/cgi-bin/token"
_PHONE_URL = "https://api.weixin.qq.com/wxa/business/getuserphonenumber"
_SUBSCRIBE_SEND_URL = "https://api.weixin.qq.com/cgi-bin/message/subscribe/send"

_access_token: str | None = None
_access_token_expire_at = 0.0
_access_token_lock = asyncio.Lock()


def _request_json(url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=settings.wechat_api_timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        logger.warning("wechat request failed: %s", exc)
        raise AppError(50000, "微信接口异常，请稍后重试") from exc
    try:
        result = json.loads(body)
    except json.JSONDecodeError as exc:
        logger.warning("wechat returned non-json: %s", body[:200])
        raise AppError(50000, "微信接口异常，请稍后重试") from exc
    return result if isinstance(result, dict) else {}


def _raise_wechat_error(result: dict[str, Any], action: str) -> None:
    errcode = result.get("errcode")
    if not errcode:
        return
    logger.warning("wechat %s error: code=%s msg=%s", action, errcode, result.get("errmsg"))
    if errcode in {40029, 40163, 45011, 40003}:
        raise AppError(40003, "微信登录凭证无效或已过期")
    raise AppError(50000, "微信接口异常，请稍后重试")


def _require_credentials() -> tuple[str, str]:
    if not settings.wechat_appid or not settings.wechat_secret:
        raise AppError(50000, "微信登录未配置")
    return settings.wechat_appid, settings.wechat_secret


async def jscode2session(code: str) -> dict[str, Any]:
    appid, secret = _require_credentials()
    query = urllib.parse.urlencode(
        {
            "appid": appid,
            "secret": secret,
            "js_code": code,
            "grant_type": "authorization_code",
        }
    )
    result = await asyncio.to_thread(_request_json, f"{_JSCODE_URL}?{query}")
    _raise_wechat_error(result, "jscode2session")
    openid = result.get("openid")
    if not openid:
        raise AppError(40003, "微信登录凭证无效")
    return result


async def get_access_token() -> str:
    global _access_token, _access_token_expire_at
    if _access_token and time.time() < _access_token_expire_at:
        return _access_token

    async with _access_token_lock:
        if _access_token and time.time() < _access_token_expire_at:
            return _access_token
        appid, secret = _require_credentials()
        query = urllib.parse.urlencode(
            {
                "grant_type": "client_credential",
                "appid": appid,
                "secret": secret,
            }
        )
        result = await asyncio.to_thread(_request_json, f"{_ACCESS_TOKEN_URL}?{query}")
        _raise_wechat_error(result, "access_token")
        token = result.get("access_token")
        if not token:
            raise AppError(50000, "微信接口异常，请稍后重试")
        _access_token = str(token)
        _access_token_expire_at = time.time() + max(
            int(result.get("expires_in") or 7200) - 300, 60
        )
        return _access_token


async def get_phone_number(code: str) -> str:
    token = await get_access_token()
    query = urllib.parse.urlencode({"access_token": token})
    result = await asyncio.to_thread(
        _request_json, f"{_PHONE_URL}?{query}", {"code": code}
    )
    _raise_wechat_error(result, "getuserphonenumber")
    info = result.get("phone_info") or {}
    phone = info.get("purePhoneNumber") or info.get("phoneNumber")
    if not phone:
        raise AppError(40003, "手机号授权凭证无效")
    return str(phone)


def clear_access_token() -> None:
    global _access_token, _access_token_expire_at
    _access_token = None
    _access_token_expire_at = 0.0


async def send_subscribe_message(
    openid: str,
    template_id: str,
    data: dict[str, Any],
    page: str | None = None,
    miniprogram_state: str | None = None,
) -> dict[str, Any]:
    """发送微信订阅消息，返回微信原始结果；网络异常时抛出 AppError。"""
    payload: dict[str, Any] = {
        "touser": openid,
        "template_id": template_id,
        "data": data,
        "lang": "zh_CN",
        "miniprogram_state": miniprogram_state
        or settings.wechat_subscribe_miniprogram_state
        or "formal",
    }
    if page:
        payload["page"] = page
    result: dict[str, Any] = {}
    for attempt in range(2):
        token = await get_access_token()
        query = urllib.parse.urlencode({"access_token": token})
        result = await asyncio.to_thread(
            _request_json, f"{_SUBSCRIBE_SEND_URL}?{query}", payload
        )
        errcode = int(result.get("errcode") or 0)
        if errcode in {40001, 40014, 42001} and attempt == 0:
            clear_access_token()
            continue
        return result
    return result
