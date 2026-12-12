# -*- coding: utf-8 -*-
"""飞书加签 HMAC-SHA256（key=`{timestamp}\\n{secret}`，msg=空串，base64）。"""
import base64
import hashlib
import hmac

from app.services import feishu_service


def _expected(timestamp: str, secret: str) -> str:
    key = f"{timestamp}\n{secret}".encode("utf-8")
    digest = hmac.new(key, msg=b"", digestmod=hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def test_build_sign_known_vector():
    ts, secret = "1599360473", "SECtest123"
    assert feishu_service.build_sign(ts, secret) == _expected(ts, secret)


def test_build_sign_format():
    sig = feishu_service.build_sign("1700000000", "SECx")
    raw = base64.b64decode(sig)  # 合法 base64
    assert len(raw) == 32  # SHA256 32 字节


def test_sign_changes_with_timestamp():
    s1 = feishu_service.build_sign("1700000000", "SECx")
    s2 = feishu_service.build_sign("1700000001", "SECx")
    assert s1 != s2


def test_sign_changes_with_secret():
    s1 = feishu_service.build_sign("1700000000", "SECx")
    s2 = feishu_service.build_sign("1700000000", "SECy")
    assert s1 != s2


def test_sign_uses_newline_key():
    """空串签名：若误用 secret 本身做 key 或把 key/msg 写反，结果不同。"""
    ts, secret = "1600000000", "SECabc"
    wrong = base64.b64encode(
        hmac.new(secret.encode("utf-8"), b"", hashlib.sha256).digest()
    ).decode()
    assert feishu_service.build_sign(ts, secret) != wrong
