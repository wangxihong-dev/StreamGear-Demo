# -*- coding: utf-8 -*-
"""后台口令接口请求体（api-contract 13.1）。"""
from __future__ import annotations

from pydantic import BaseModel, Field


class LoginBody(BaseModel):
    password: str = Field(min_length=1, max_length=128)
