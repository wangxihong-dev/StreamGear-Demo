# -*- coding: utf-8 -*-
"""
全局配置（pydantic-settings，全部走环境变量，禁止硬编码密钥）。

环境变量全表对齐 docs/deployment.md 第 3 节；阈值参数对齐 architecture 3.4。
"""
from __future__ import annotations

import functools
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# 统一时间格式（api-contract 1.2）
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"

# 单张照片上限（api-contract 1.5 / architecture 4.4：Nginx 12m，后端同口径）
UPLOAD_MAX_BYTES = 12 * 1024 * 1024
# 允许的照片扩展名（小写）
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_IMAGE_MEDIA = {"image/jpeg", "image/jpg", "image/png"}

class Settings(BaseSettings):
    """环境变量配置。

    本地开发时 .env 位于项目根（backend/ 的上级），容器内由 compose 直接注入环境变量；
    因此同时尝试当前目录与上级目录的 .env，都不存在也不报错（用默认值或环境变量）。
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- 数据库 ----
    DATABASE_URL: str = Field(
        default="mysql+pymysql://root:root@127.0.0.1:3306/streamgear?charset=utf8mb4",
        description="MySQL 连接串（PyMySQL 驱动）",
    )
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 3600

    # ---- 后台口令 ----
    ADMIN_PASSWORD: str = Field(default="change_me_admin", description="PC 后台固定口令")
    ADMIN_TOKEN_TTL_HOURS: int = 12
    # token 签名用的固定盐（与口令派生密钥，architecture 10）；非机密，仅用于派生
    ADMIN_TOKEN_SALT: str = "streamgear-admin-token-v1"

    # ---- 飞书 webhook ----
    FEISHU_WEBHOOK_TECH_URL: str = ""
    FEISHU_WEBHOOK_STORE_URL: str = ""
    FEISHU_WEBHOOK_SECRET: str = ""
    FEISHU_TIMEOUT_SECONDS: float = 10.0

    # ---- 照片存储 ----
    UPLOAD_DIR: str = "./uploads"

    # ---- 识别 ----
    OCR_DEVICE: str = "cpu"
    OCR_MODEL_DIR: str = "./models/paddleocr"
    OCR_CPU_THREADS: int = Field(default=2, ge=1, le=16)
    OCR_ACTIVE_UPLOADS: int = Field(default=4, ge=1, le=8)
    OCR_CONCURRENCY: int = Field(default=2, ge=1, le=8)
    RECOGNIZE_TIMEOUT_SECONDS: int = 30
    # 置信度分级阈值（architecture 3.4，初始值，评测后回写）
    OCR_GREEN_MIN_SCORE: float = 0.85
    OCR_YELLOW_MIN_SCORE: float = 0.60
    # 检测网络输入长边（px）。实测 1280 能检出标签上的小号资产编号，
    # 耗时与默认 960 基本持平；1600 检出率不再提升但耗时翻倍。
    OCR_DET_LIMIT_SIDE_LEN: int = 1280
    # 无候选兜底（橙分支）的完整 OCR 总预算（秒）：超过后不再补跑剩余方向，
    # 避免无标签照片把四方向全跑满（~6s）；成功路径（≤2 次完整 OCR）不受影响。
    OCR_FALLBACK_BUDGET_SECONDS: float = 4.5

    # ---- 应用 ----
    APP_ENV: str = "dev"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000

    @property
    def is_dev(self) -> bool:
        return self.APP_ENV.strip().lower() == "dev"

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        return p if p.is_absolute() else Path.cwd() / p

    @property
    def ocr_model_path(self) -> Path:
        p = Path(self.OCR_MODEL_DIR)
        return p if p.is_absolute() else Path.cwd() / p


@functools.lru_cache(maxsize=1)
def get_settings() -> Settings:
    """进程内单例配置（测试可用 get_settings.cache_clear() 复位）。"""
    return Settings()
