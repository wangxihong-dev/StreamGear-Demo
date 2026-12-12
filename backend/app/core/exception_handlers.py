# -*- coding: utf-8 -*-
"""
全局异常处理注册：
- BusinessError -> 对应业务码与 HTTP 状态；
- Pydantic 请求校验错误（422）统一收敛为 4000；
- SQLAlchemy IntegrityError 按唯一约束名映射 4090/4091/4092；
- 未捕获异常 -> 5000。
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.response import (
    HTTP_STATUS_BY_CODE,
    BusinessError,
    CODE_CLAIM_CONFLICT,
    CODE_DUPLICATE_RECORD,
    CODE_INTERNAL_ERROR,
    CODE_PARAM_INVALID,
    CODE_ROOM_NAME_DUPLICATE,
    envelope,
)

logger = logging.getLogger(__name__)

# 唯一约束/索引名 -> 业务码（database.md 冻结命名）
_INTEGRITY_CODE_MAP = {
    "uk_record_dedup": (CODE_DUPLICATE_RECORD, "该设备已拍过"),
    "uk_claim_active": (CODE_CLAIM_CONFLICT, "该房间已被他人认领"),
    "uk_room_name": (CODE_ROOM_NAME_DUPLICATE, "房间名称已存在，请加区分"),
}


def _json_from_envelope(code: int, message: str, data=None, http_status: int | None = None):
    status = http_status if http_status is not None else HTTP_STATUS_BY_CODE.get(code, 500)
    return JSONResponse(status_code=status, content=envelope(code=code, message=message, data=data))


def _build_validation_message(exc: RequestValidationError) -> str:
    """从 422 错误中提取第一条可读提示。"""
    errors = exc.errors()
    if not errors:
        return "请求参数校验失败"
    first = errors[0]
    loc = ".".join(str(p) for p in first.get("loc", []) if p not in ("body", "query", "path"))
    detail = first.get("msg", "参数不合法")
    return f"{loc} {detail}".strip() if loc else detail


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(BusinessError)
    async def _handle_business(request: Request, exc: BusinessError):
        return _json_from_envelope(exc.code, exc.message, exc.data)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(request: Request, exc: RequestValidationError):
        return _json_from_envelope(CODE_PARAM_INVALID, _build_validation_message(exc))

    @app.exception_handler(IntegrityError)
    async def _handle_integrity(request: Request, exc: IntegrityError):
        # 同一连接因异常失效，确保 Session 最终回滚（请求中间件会关闭 Session）
        text = str(exc.orig) if exc.orig is not None else str(exc)
        logger.warning("数据库完整性冲突：%s", text[:500])
        for name, (code, message) in _INTEGRITY_CODE_MAP.items():
            if name in text:
                return _json_from_envelope(code, message)
        # 未识别的完整性冲突：服务端错误，避免泄漏原始 SQL
        logger.exception("未映射的 IntegrityError")
        return _json_from_envelope(CODE_INTERNAL_ERROR, "服务繁忙，请稍后重试")

    @app.exception_handler(Exception)
    async def _handle_unknown(request: Request, exc: Exception):
        logger.exception("未捕获异常")
        return _json_from_envelope(CODE_INTERNAL_ERROR, "服务繁忙，请稍后重试")
