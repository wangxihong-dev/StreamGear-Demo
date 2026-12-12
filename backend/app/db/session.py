# -*- coding: utf-8 -*-
"""
同步数据库引擎与会话工厂（严禁 async）。

- 连接池：pool_size=10、max_overflow=10（architecture 4.1）；
- 全程使用同步 Session，路由与 service 一律同步 def。
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import get_settings


def make_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        settings.DATABASE_URL,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=settings.DB_POOL_RECYCLE,
        pool_pre_ping=True,
        future=True,
    )


# 进程级单例引擎（由 main 的 lifespan 导入使用；脚本可自行创建）
engine: Engine = make_engine()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_db() -> Session:
    """FastAPI 依赖：每请求一个同步 Session，请求结束关闭。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
