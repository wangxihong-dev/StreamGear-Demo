# -*- coding: utf-8 -*-
"""记录接口请求体（api-contract 8.4~8.8）。

上传/手动/无码为 multipart 表单，参数直接在路由里声明（FastAPI 的 Form/File），
本文件只放 JSON 类请求体。
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ConfirmBody(BaseModel):
    """8.4 黄分支确认/修改。"""

    asset_no: str = Field(min_length=1, max_length=64)
    photographer_name: str = Field(min_length=1, max_length=64)


class RecordEditBody(BaseModel):
    """8.6 编辑记录（只传需要改的字段，非 None 才更新）。"""

    operator_name: str = Field(min_length=1, max_length=64)
    asset_no: Optional[str] = Field(default=None, max_length=64)
    asset_type: Optional[str] = Field(default=None, max_length=64)
    asset_name: Optional[str] = Field(default=None, max_length=255)
    brand: Optional[str] = Field(default=None, max_length=128)
    sku: Optional[str] = Field(default=None, max_length=128)


class DamageCancelBody(BaseModel):
    """8.7 取消损坏。"""

    operator_name: str = Field(min_length=1, max_length=64)


class RecordDeleteBody(BaseModel):
    """8.8 软删除误拍。"""

    operator_name: str = Field(min_length=1, max_length=64)
