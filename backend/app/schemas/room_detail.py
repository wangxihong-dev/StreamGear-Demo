# -*- coding: utf-8 -*-
"""17.1 房间详情相关 schema（响应以 dict 组装，这里仅放查询默认值与分页约定）。"""
from __future__ import annotations

# 房间详情设备明细默认分页大小（api-contract 17.1，同 1.4）
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
