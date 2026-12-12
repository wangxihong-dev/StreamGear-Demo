# -*- coding: utf-8 -*-
"""18.1 后台手动新增 / 18.2 编辑补全 / 18.3 重复处理 schema（application/json）。

multipart/form-data 由路由直接解析 Form/File（FastAPI 无法在同一接口同时绑定
JSON Body 与 Form），两类入参在路由层归一化为同一 dict 后交 service。
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, field_validator, model_validator


class ManualCreateRequest(BaseModel):
    """18.1 仅文本 JSON 请求（不能携带任何照片；损坏请改用 multipart）。"""

    # 目标批次；缺省由 service 判定：系统无任何批次 → 4000 引导先建批次（AT-106）
    batch_id: Optional[int] = None
    asset_no: Optional[str] = None
    # 类型/名称在 service 校验非空（缺失统一 4000，而非 422）
    asset_type: Optional[str] = None
    asset_name: Optional[str] = None
    brand: Optional[str] = None
    sku: Optional[str] = None
    is_damaged: int = 0
    damage_desc: Optional[str] = None
    operator_name: Optional[str] = None

    @field_validator("is_damaged")
    @classmethod
    def _check_damaged(cls, v: int) -> int:
        if v not in (0, 1):
            raise ValueError("is_damaged 只能为 0 或 1")
        return v


class AdminUpdateRequest(BaseModel):
    """18.2 后台编辑补全 JSON（纯文本；照片操作必须 multipart）。

    文本字段按"非 None 才更新"；is_damaged 传 0 取消损坏、传 1 标记损坏。
    """

    operator_name: str
    asset_no: Optional[str] = None
    asset_type: Optional[str] = None
    asset_name: Optional[str] = None
    brand: Optional[str] = None
    sku: Optional[str] = None
    is_damaged: Optional[int] = None
    damage_desc: Optional[str] = None

    @field_validator("is_damaged")
    @classmethod
    def _check_damaged(cls, v):
        if v is not None and v not in (0, 1):
            raise ValueError("is_damaged 只能为 0 或 1")
        return v


class DupHandleRequest(BaseModel):
    """18.3 重复编码处理。"""

    operator_name: str
    dup_handle_status: str
    dup_handle_remark: Optional[str] = None

    @model_validator(mode="after")
    def _check(self):
        if self.dup_handle_status not in ("pending", "relabeled", "resolved"):
            raise ValueError("dup_handle_status 只能为 pending/relabeled/resolved")
        if self.dup_handle_remark and len(self.dup_handle_remark) > 255:
            raise ValueError("dup_handle_remark 长度不能超过 255")
        return self
