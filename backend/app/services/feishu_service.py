# -*- coding: utf-8 -*-
"""飞书自定义机器人发送（architecture 8.3，api-contract 9.4）。

- 始终 200、逐条 results；失败 success=false 不阻塞复制；
- 加签：string_to_sign=f"{timestamp}\\n{secret}" 作 HMAC key，对空串 HMAC-SHA256 后 base64；
- secret 为空走关键词模式（不加签，模板含"设备"）；
- httpx 超时 10s。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
from typing import Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def build_sign(timestamp: str, secret: str) -> str:
    """飞书加签：key=timestamp\\nsecret，msg=空串。"""
    string_to_sign = f"{timestamp}\n{secret}"
    digest = hmac.new(
        string_to_sign.encode("utf-8"),
        msg=b"",
        digestmod=hashlib.sha256,
    ).digest()
    return base64.b64encode(digest).decode("utf-8")


def _post_one(webhook: str, secret: str, text: str, timeout: float) -> dict:
    """发送单条，返回 {success, feishu_code, error}。"""
    payload: dict = {
        "msg_type": "text",
        "content": {"text": text},
    }
    if secret:
        timestamp = str(int(time.time()))
        payload["timestamp"] = timestamp
        payload["sign"] = build_sign(timestamp, secret)
    try:
        resp = httpx.post(webhook, json=payload, timeout=timeout)
        body = resp.json()
        code = body.get("StatusCode", body.get("code", 0))
        if code in (0, None):
            return {"success": True, "feishu_code": 0, "error": None}
        return {
            "success": False,
            "feishu_code": code,
            "error": body.get("msg") or body.get("StatusMessage") or "飞书发送失败",
        }
    except Exception as exc:  # noqa: BLE001 - 网络失败不影响复制/提交
        logger.warning("飞书发送异常：%s", exc)
        return {"success": False, "feishu_code": None, "error": str(exc)}


def send_messages(role: str, items: list[dict]) -> dict:
    """按 role 路由两个 webhook 逐条发送。"""
    settings = get_settings()
    if role == "tech":
        webhook = settings.FEISHU_WEBHOOK_TECH_URL
        missing_msg = "未配置技术群 Webhook"
    else:
        webhook = settings.FEISHU_WEBHOOK_STORE_URL
        missing_msg = "未配置店长群 Webhook"

    results = []
    for item in items:
        if not webhook:
            results.append({
                "room_id": item["room_id"],
                "success": False,
                "feishu_code": None,
                "error": missing_msg,
            })
            continue
        outcome = _post_one(
            webhook, settings.FEISHU_WEBHOOK_SECRET, item["text"],
            settings.FEISHU_TIMEOUT_SECONDS,
        )
        results.append({"room_id": item["room_id"], **outcome})
    return {"results": results}
