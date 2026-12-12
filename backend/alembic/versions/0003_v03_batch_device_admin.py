# -*- coding: utf-8 -*-
"""0003 v0.3 批次管理与设备后台增强（database.md 9.3）。

- stocktake：新增 batch_maps（批次地图 JSON）、is_deleted/deleted_at（软删），
  以及 active_key STORED 生成列；唯一约束由 (batch_date, batch_type)
  改造为 (batch_date, batch_type, active_key)，与 room_claim.active_key 同构；
- device_record：新增重复编码处理四字段 dup_handle_status/remark/by_name/at
  与 idx_record_dup_handle 索引。

全部用显式手写 SQL（op.execute）：生成列、唯一约束改造是 autogenerate 误判高发区，
不依赖 autogenerate，保证与 ORM 模型逐字对齐、alembic check 零漂移。

downgrade 前置条件（database.md 9.3.2 / deployment.md 4.5）：
回滚恢复旧唯一约束 (batch_date, batch_type) 前，库内不得存在多条同日期同类型
（含已软删）批次，否则会冲突；回滚前先在测试库演练并处理软删数据。
"""
from alembic import op

# revision identifiers
revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


# ---------------- upgrade ----------------
# ① stocktake 增加地图、软删字段与 active_key 生成列
_STOCKTAKE_ADD_COLUMNS = """
ALTER TABLE stocktake
    ADD COLUMN batch_maps JSON NULL
        COMMENT '批次地图条目数组[{map_id,path,uploaded_at,uploaded_by_name}]，随批次保存'
        AFTER batch_name,
    ADD COLUMN is_deleted TINYINT(1) NOT NULL DEFAULT 0 AFTER status,
    ADD COLUMN deleted_at DATETIME NULL AFTER closed_at,
    ADD COLUMN active_key TINYINT UNSIGNED
        GENERATED ALWAYS AS (CASE WHEN is_deleted = 0 THEN 1 ELSE NULL END) STORED
        AFTER is_deleted
"""

# ② 删除旧唯一约束（batch_date, batch_type）
_STOCKTAKE_DROP_OLD_UK = "ALTER TABLE stocktake DROP INDEX uk_stocktake_date_type"

# ③ 新建三列唯一约束（batch_date, batch_type, active_key）
_STOCKTAKE_ADD_NEW_UK = (
    "ALTER TABLE stocktake ADD UNIQUE KEY uk_stocktake_date_type "
    "(batch_date, batch_type, active_key)"
)

# ④ device_record 增加重复编码处理四字段 + 索引
_RECORD_ADD_DUP_COLUMNS = """
ALTER TABLE device_record
    ADD COLUMN dup_handle_status VARCHAR(16) NOT NULL DEFAULT 'pending'
        COMMENT 'pending/relabeled/resolved' AFTER duplicate_ref_record_id,
    ADD COLUMN dup_handle_remark VARCHAR(255) NULL AFTER dup_handle_status,
    ADD COLUMN dup_handle_by_name VARCHAR(64) NULL AFTER dup_handle_remark,
    ADD COLUMN dup_handle_at DATETIME NULL AFTER dup_handle_by_name,
    ADD INDEX idx_record_dup_handle (batch_id, dup_handle_status)
"""


# ---------------- downgrade ----------------
# ⑤ device_record 删重复处理索引与四字段
_RECORD_DROP_DUP_COLUMNS = """
ALTER TABLE device_record
    DROP INDEX idx_record_dup_handle,
    DROP COLUMN dup_handle_at,
    DROP COLUMN dup_handle_by_name,
    DROP COLUMN dup_handle_remark,
    DROP COLUMN dup_handle_status
"""

# ⑥ stocktake 恢复旧唯一约束（前置：无多条同日期同类型批次，含软删）
_STOCKTAKE_DROP_NEW_UK = "ALTER TABLE stocktake DROP INDEX uk_stocktake_date_type"
_STOCKTAKE_RESTORE_OLD_UK = (
    "ALTER TABLE stocktake ADD UNIQUE KEY uk_stocktake_date_type (batch_date, batch_type)"
)

# ⑦ stocktake 删除 active_key 与新增字段（先删生成列，再删普通列）
_STOCKTAKE_DROP_COLUMNS = """
ALTER TABLE stocktake
    DROP COLUMN active_key,
    DROP COLUMN deleted_at,
    DROP COLUMN is_deleted,
    DROP COLUMN batch_maps
"""


def upgrade() -> None:
    op.execute(_STOCKTAKE_ADD_COLUMNS)
    op.execute(_STOCKTAKE_DROP_OLD_UK)
    op.execute(_STOCKTAKE_ADD_NEW_UK)
    op.execute(_RECORD_ADD_DUP_COLUMNS)


def downgrade() -> None:
    # 先回退 device_record（无依赖）
    op.execute(_RECORD_DROP_DUP_COLUMNS)
    # stocktake：恢复旧唯一约束 → 再删 active_key 与新增字段
    op.execute(_STOCKTAKE_DROP_NEW_UK)
    op.execute(_STOCKTAKE_RESTORE_OLD_UK)
    op.execute(_STOCKTAKE_DROP_COLUMNS)
