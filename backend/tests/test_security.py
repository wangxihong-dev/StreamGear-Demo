# -*- coding: utf-8 -*-
"""后台口令校验与 itsdangerous 签名 token（architecture 10）。"""
from app.core import security


def test_password_constant_time():
    assert security.verify_password("change_me_admin") is True
    assert security.verify_password("wrong") is False
    assert security.verify_password("CHANGE_ME_ADMIN") is False  # 大小写敏感


def test_token_roundtrip():
    token = security.create_token()
    payload = security.parse_token(token)
    assert payload is not None
    assert payload.get("role") == "admin"
    assert security.token_max_age_seconds() == 12 * 3600


def test_token_tampered():
    token = security.create_token()
    assert security.parse_token(token + "x") is None
    assert security.parse_token("not-a-token") is None


def test_token_expired():
    from itsdangerous import SignatureExpired

    token = security.create_token()
    # max_age=-1 立即过期：序列化器抛 SignatureExpired，parse 链路会转 None
    try:
        security._serializer().loads(token, max_age=-1)
        assert False, "应当抛 SignatureExpired"
    except SignatureExpired:
        pass
