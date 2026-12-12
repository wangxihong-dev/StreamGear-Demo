# -*- coding: utf-8 -*-
"""
FastAPI 应用入口（同步端点）。

- lifespan 中后台线程初始化识别引擎并预热（未就绪时上传接口返回 5030）；
- 统一异常处理（422→4000、IntegrityError→4090/4091/4092、未捕获→5000）；
- APP_ENV=dev 时挂载 /uploads 静态目录（生产由 Nginx 托管）。
"""
from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.v1.admin import router as admin_router
from app.api.v1.admin_batches import router as admin_batches_router
from app.api.v1.admin_ledger import router as admin_ledger_router
from app.api.v1.admin_records import router as admin_records_router
from app.api.v1.admin_reminders import router as admin_reminders_router
from app.api.v1.admin_rooms import router as admin_rooms_router
from app.api.v1.admin_todos import router as admin_todos_router
from app.api.v1.asset_types import router as asset_types_router
from app.api.v1.batches import router as batches_router
from app.api.v1.claims import router as claims_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.exports import router as exports_router
from app.api.v1.feishu import router as feishu_router
from app.api.v1.health import router as health_router
from app.api.v1.host_photos import router as host_photos_router
from app.api.v1.managers import router as managers_router
from app.api.v1.records import router as records_router
from app.api.v1.recognition import router as recognition_router
from app.api.v1.rooms import router as rooms_router
from app.api.v1.submit import router as submit_router
from app.core.config import get_settings
from app.core.exception_handlers import register_exception_handlers
from app.recognition.engine import get_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("streamgear")

API_PREFIX = "/api/v1"


def _ensure_dirs() -> None:
    """确保上传根目录与临时目录存在。"""
    settings = get_settings()
    root = settings.upload_path
    (root / ".tmp").mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _ensure_dirs()
    # 后台线程预热识别引擎：应用立即可服务，未就绪时上传接口返回 5030
    engine = get_engine()
    thread = threading.Thread(target=engine.initialize, name="ocr-warmup", daemon=True)
    thread.start()
    logger.info("识别引擎预热已在后台线程启动")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="StreamGear 后端", version="0.1.0", lifespan=lifespan)

    # 异常处理
    register_exception_handlers(app)

    # 路由
    for r in (
        health_router,
        batches_router,
        rooms_router,
        claims_router,
        managers_router,
        host_photos_router,
        recognition_router,
        records_router,
        submit_router,
        feishu_router,
        asset_types_router,
        admin_router,
        admin_batches_router,
        admin_rooms_router,
        admin_records_router,
        admin_todos_router,
        admin_ledger_router,
        admin_reminders_router,
        dashboard_router,
        exports_router,
    ):
        app.include_router(r, prefix=API_PREFIX)

    # 开发环境由后端托管照片静态目录（生产由 Nginx 托管，见 deployment 2.3）
    if settings.is_dev:
        upload_root = settings.upload_path
        upload_root.mkdir(parents=True, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=str(upload_root)), name="uploads")

    return app


app = create_app()
