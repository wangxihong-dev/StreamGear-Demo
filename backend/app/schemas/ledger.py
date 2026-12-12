# -*- coding: utf-8 -*-
"""20.1/20.2 全局台账 schema（GET 查询参数；台账行在 ledger_service 内构造）。

- 有码设备跨全部有效批次按编号分组取最新一条（trackable=true）；
- 无码设备仅在指定批次内返回，每条独立成行（trackable=false）。
"""
from __future__ import annotations

# 无码设备无唯一编号时的统一错误提示（AT-112）
NO_CODE_HISTORY_MESSAGE = "无码设备无唯一编号，不提供历史轨迹"
