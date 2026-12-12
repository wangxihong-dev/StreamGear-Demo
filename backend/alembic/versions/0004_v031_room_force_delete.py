# -*- coding: utf-8 -*-
"""0004 v0.3.1 房间强制级联软删（database.md 9.4）。

- room：新增 is_deleted/deleted_at（软删），以及 active_key STORED 生成列；
  唯一约束由 (room_name) 改造为 (room_name, active_key)，与 stocktake.active_key 同构；
- 只改 room 一张表，不新建表、不改其他表。

全部用显式手写 SQL（op.execute）：生成列、唯一约束改造是 autogenerate 误判高发区，
不依赖 autogenerate，保证与 ORM 模型逐字对齐、alembic check 零漂移。

downgrade 前置条件（database.md 9.4.2 / deployment.md 4.5）：
回滚恢复旧唯一约束 (room_name) 前，库内不得存在多条同名已软删房间（is_deleted=1），
否则会冲突；回滚前先在测试库演练并处理软删数据。
"""
from alembic import op

# revision identifiers
revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


# ---------------- upgrade ----------------
# ① room 增加软删数据列
_ROOM_ADD_COLUMNS = """
ALTER TABLE room
    ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0 AFTER enabled,
    ADD COLUMN deleted_at DATETIME NULL AFTER is_deleted
"""

# ② room 增加 active_key 生成列（依赖 is_deleted，必须在其之后）
_ROOM_ADD_ACTIVE_KEY = """
ALTER TABLE room
    ADD COLUMN active_key TINYINT UNSIGNED
        GENERATED ALWAYS AS (CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END) STORED
        AFTER deleted_at
"""

# ③ 删除旧唯一约束（room_name 单列）
_ROOM_DROP_OLD_UK = "ALTER TABLE room DROP INDEX uk_room_name"

# ④ 新建两列唯一约束（room_name, active_key）
_ROOM_ADD_NEW_UK = (
    "ALTER TABLE room ADD UNIQUE KEY uk_room_name (room_name, active_key)"
)


# ---------------- downgrade ----------------
# ⑤ room 恢复旧唯一约束（前置：无多条同名已软删房间）
_ROOM_DROP_NEW_UK = "ALTER TABLE room DROP INDEX uk_room_name"
_ROOM_RESTORE_OLD_UK = "ALTER TABLE room ADD UNIQUE KEY uk_room_name (room_name)"

# ⑥ room 删除 active_key 与新增字段（先删生成列，再删普通列）
_ROOM_DROP_COLUMNS = """
ALTER TABLE room
    DROP COLUMN active_key,
    DROP COLUMN deleted_at,
    DROP COLUMN is_deleted
"""


def upgrade() -> None:
    op.execute(_ROOM_ADD_COLUMNS)
    op.execute(_ROOM_ADD_ACTIVE_KEY)
    op.execute(_ROOM_DROP_OLD_UK)
    op.execute(_ROOM_ADD_NEW_UK)


def downgrade() -> None:
    op.execute(_ROOM_DROP_NEW_UK)
    op.execute(_ROOM_RESTORE_OLD_UK)
    op.execute(_ROOM_DROP_COLUMNS)
