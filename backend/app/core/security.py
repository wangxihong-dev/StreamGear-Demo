# -*- coding: utf-8 -*-
"""
后台固定口令校验与无状态签名 Cookie（architecture 10、api-contract 13.1）。

- 口令用 ``hmac.compare_digest`` 常量时间比较；
- 登录成功后用 itsdangerous ``URLSafeTimedSerializer`` 签发 token，
  密钥由 ``ADMIN_PASSWORD + 固定盐`` 派生，载荷 ``{"role":"admin"}``，
  有效期 ``ADMIN_TOKEN_TTL_HOURS``；
- Cookie：``admin_token``、HttpOnly、Path=/api、SameSite=Lax（内网 HTTP 不设 Secure）。
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime
from typing import Optional

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import get_settings
from app.core.response import DATETIME_FORMAT

COOKIE_NAME = "admin_token"
COOKIE_PATH = "/api"
ROLE_ADMIN = "admin"


def _derive_secret_key() -> str:
    """由口令 + 固定盐派生签名密钥（不直接把口令作为序列化密钥）。"""
    settings = get_settings()
    raw = f"{settings.ADMIN_TOKEN_SALT}:{settings.ADMIN_PASSWORD}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(_derive_secret_key(), salt="admin-cookie")


def verify_password(password: str) -> bool:
    """常量时间比较口令。"""
    expected = get_settings().ADMIN_PASSWORD
    return hmac.compare_digest(password.encode("utf-8"), expected.encode("utf-8"))


def create_token() -> str:
    """签发后台 token。"""
    return _serializer().dumps({"role": ROLE_ADMIN})


def parse_token(token: str) -> Optional[dict]:
    """校验 token 签名与有效期；无效/过期返回 None。"""
    settings = get_settings()
    max_age = settings.ADMIN_TOKEN_TTL_HOURS * 3600
    try:
        payload = _serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(payload, dict) or payload.get("role") != ROLE_ADMIN:
        return None
    return payload


def token_max_age_seconds() -> int:
    return get_settings().ADMIN_TOKEN_TTL_HOURS * 3600


def expires_at(now: datetime) -> str:
    """登录响应中的过期时间字符串。"""
    from datetime import timedelta

    exp = now + timedelta(seconds=token_max_age_seconds())
    return exp.strftime(DATETIME_FORMAT)
