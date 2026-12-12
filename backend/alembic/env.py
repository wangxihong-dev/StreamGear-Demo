# -*- coding: utf-8 -*-
"""
Alembic 迁移环境。

- 连接串不写死：从环境变量 DATABASE_URL（app.core.config）读取；
- 导入 app.db.base 与全部模型（app.db.models 包内统一 import），
  保证 autogenerate 能看到全部表/索引/生成列。
"""
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

# 确保 backend 目录在 sys.path（以模块方式运行 alembic 时一般已具备）
from app.core.config import get_settings
from app.db.base import Base
import app.db.models  # noqa: F401  触发模型注册

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 注入环境变量中的连接串
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
