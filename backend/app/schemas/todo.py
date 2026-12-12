# -*- coding: utf-8 -*-
"""19.1 异常待办工作台 schema（GET 查询参数，明细条目在 todo_service 内构造）。"""
from __future__ import annotations

# 六类待办（计数键顺序，api-contract 19.1）；前 5 类为记录维度，unsubmitted 为房间维度。
RECORD_TODO_TYPES = ("uncertain", "duplicate_code", "no_code", "damaged", "recheck")
ALL_TODO_TYPES = RECORD_TODO_TYPES + ("unsubmitted",)
