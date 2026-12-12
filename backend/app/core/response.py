# -*- coding: utf-8 -*-
"""
统一响应体、业务异常与错误码（api-contract 第 1、2 节，冻结）。

- 统一 Envelope：``{code, message, data}``；
- 业务码与 HTTP 状态对齐（4090 对应 409）；
- 分页结构统一为 ``{page, page_size, total, items}``。
"""
from __future__ import annotations

from datetime import datetime, date
from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel

from app.core.config import DATETIME_FORMAT, DATE_FORMAT

# ---------------- 业务错误码（api-contract 2，逐字冻结） ----------------
CODE_OK = 0
CODE_PARAM_INVALID = 4000
CODE_SUBMIT_CONFIRM = 4001
CODE_NOT_LOGGED_IN = 4010
CODE_WRONG_PASSWORD = 4011
CODE_FORBIDDEN = 4030
CODE_NOT_FOUND = 4040
CODE_DUPLICATE_RECORD = 4090
CODE_CLAIM_CONFLICT = 4091
CODE_ROOM_NAME_DUPLICATE = 4092
CODE_ROOM_HAS_RECORDS = 4093
CODE_STATUS_NOT_ALLOWED = 4094
# v0.3 批次删除/重复（api-contract 4.7/4.5，均 HTTP 409）
CODE_BATCH_NOT_EMPTY = 4095
CODE_BATCH_ALREADY_EXISTS = 4096
CODE_BATCH_CLOSED = 4230
CODE_FILE_TOO_LARGE = 4130
CODE_UNSUPPORTED_MEDIA = 4150
CODE_ENGINE_WARMING = 5030
CODE_RECOGNIZE_TIMEOUT = 5040
CODE_INTERNAL_ERROR = 5000

# 错误码 -> HTTP 状态码
HTTP_STATUS_BY_CODE: dict[int, int] = {
    CODE_PARAM_INVALID: 400,
    CODE_SUBMIT_CONFIRM: 400,
    CODE_NOT_LOGGED_IN: 401,
    CODE_WRONG_PASSWORD: 401,
    CODE_FORBIDDEN: 403,
    CODE_NOT_FOUND: 404,
    CODE_DUPLICATE_RECORD: 409,
    CODE_CLAIM_CONFLICT: 409,
    CODE_ROOM_NAME_DUPLICATE: 409,
    CODE_ROOM_HAS_RECORDS: 409,
    CODE_STATUS_NOT_ALLOWED: 409,
    CODE_BATCH_NOT_EMPTY: 409,
    CODE_BATCH_ALREADY_EXISTS: 409,
    CODE_BATCH_CLOSED: 423,
    CODE_FILE_TOO_LARGE: 413,
    CODE_UNSUPPORTED_MEDIA: 415,
    CODE_ENGINE_WARMING: 503,
    5031: 503,
    CODE_RECOGNIZE_TIMEOUT: 504,
    CODE_INTERNAL_ERROR: 500,
}

T = TypeVar("T")


class Envelope(BaseModel, Generic[T]):
    """统一响应体。"""

    code: int = CODE_OK
    message: str = "success"
    data: Optional[T] = None


class PageData(BaseModel, Generic[T]):
    """统一分页结构（api-contract 1.4）。"""

    page: int
    page_size: int
    total: int
    items: List[T]

    @classmethod
    def build(cls, page: int, page_size: int, total: int, items: list) -> "PageData":
        return cls(page=page, page_size=page_size, total=total, items=items)


class BusinessError(Exception):
    """业务异常：携带业务码、中文提示与可选 data。"""

    def __init__(self, code: int, message: str, data: Any = None) -> None:
        self.code = code
        self.message = message
        self.data = data
        super().__init__(message)


# ---------------- 常用业务异常快捷构造 ----------------
def param_error(message: str = "请求参数校验失败", data: Any = None) -> BusinessError:
    return BusinessError(CODE_PARAM_INVALID, message, data)


def not_found(message: str = "资源不存在", data: Any = None) -> BusinessError:
    return BusinessError(CODE_NOT_FOUND, message, data)


def forbidden(message: str = "没有操作权限", data: Any = None) -> BusinessError:
    return BusinessError(CODE_FORBIDDEN, message, data)


def duplicate_record(message: str = "该设备已拍过", data: Any = None) -> BusinessError:
    return BusinessError(CODE_DUPLICATE_RECORD, message, data)


def claim_conflict(message: str = "该房间已被他人认领", data: Any = None) -> BusinessError:
    return BusinessError(CODE_CLAIM_CONFLICT, message, data)


def room_name_duplicate(message: str = "房间名称已存在，请加区分", data: Any = None) -> BusinessError:
    return BusinessError(CODE_ROOM_NAME_DUPLICATE, message, data)


def room_has_records(message: str = "该房间已有清点记录，仅可停用", data: Any = None) -> BusinessError:
    return BusinessError(CODE_ROOM_HAS_RECORDS, message, data)


def status_not_allowed(message: str = "当前状态不允许该操作", data: Any = None) -> BusinessError:
    return BusinessError(CODE_STATUS_NOT_ALLOWED, message, data)


def batch_closed(message: str = "当天批次已结束，为只读状态", data: Any = None) -> BusinessError:
    return BusinessError(CODE_BATCH_CLOSED, message, data)


def batch_not_empty(message: str = "该批次非空，无法直接删除", data: Any = None) -> BusinessError:
    """4095 非空批次普通删除拒绝（data 携带 device_count/claim_count）。"""
    return BusinessError(CODE_BATCH_NOT_EMPTY, message, data)


def batch_already_exists(message: str = "该批次已存在", data: Any = None) -> BusinessError:
    """4096 PC 自主创建时同日期同类型有效批次已存在。"""
    return BusinessError(CODE_BATCH_ALREADY_EXISTS, message, data)


# ---------------- 时间序列化 ----------------
def fmt_datetime(value: Optional[datetime]) -> Optional[str]:
    """datetime -> 'YYYY-MM-DD HH:mm:ss'（None 原样返回，用于可空时间）。"""
    if value is None:
        return None
    return value.strftime(DATETIME_FORMAT)


def fmt_date(value: Optional[date]) -> Optional[str]:
    """date -> 'YYYY-MM-DD'。"""
    if value is None:
        return None
    return value.strftime(DATE_FORMAT)


def envelope(code: int = CODE_OK, message: str = "success", data: Any = None) -> dict:
    return {"code": code, "message": message, "data": data}
