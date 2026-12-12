# -*- coding: utf-8 -*-
"""
FastAPI 通用依赖：同步 Session、分页参数、后台鉴权。
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Cookie, Query

from app.core.response import BusinessError, CODE_NOT_LOGGED_IN
from app.core.security import COOKIE_NAME, parse_token
from app.db.session import get_db  # noqa: F401  （路由统一从 deps 导入）

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


@dataclass
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


def pagination(
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="每页条数"),
) -> Pagination:
    return Pagination(page=page, page_size=page_size)


def require_admin(admin_token: str | None = Cookie(default=None)) -> dict:
    """`/api/v1/admin/**` 强鉴权：无/错 token 抛 4010。"""
    if not admin_token:
        raise BusinessError(CODE_NOT_LOGGED_IN, "登录已过期，请重新输入口令")
    payload = parse_token(admin_token)
    if payload is None:
        raise BusinessError(CODE_NOT_LOGGED_IN, "登录已过期，请重新输入口令")
    return payload


def get_optional_admin(admin_token: str | None = Cookie(default=None)) -> dict | None:
    """共享接口用：带有效 admin cookie 返回载荷，否则返回 None（不报错）。"""
    if not admin_token:
        return None
    return parse_token(admin_token)
