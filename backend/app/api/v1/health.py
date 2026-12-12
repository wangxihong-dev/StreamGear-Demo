# -*- coding: utf-8 -*-
"""健康检查（部署验证用）。"""
from fastapi import APIRouter

from app.core.config import get_settings
from app.core.response import envelope
from app.recognition.engine import get_engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    """返回服务与识别引擎就绪状态。"""
    settings = get_settings()
    engine = get_engine()
    return envelope(
        data={
            "status": "ok",
            "app_env": settings.APP_ENV,
            "engine_ready": engine.ready,
            "engine_error": engine.error,
        }
    )
