# -*- coding: utf-8 -*-
"""0005 主机照片独立存储；清理房间颜色与批次地图历史结构。

upgrade：新建 host_photo；删除 room_claim/device_record 的颜色列和 stocktake 的地图 JSON 列。
downgrade：恢复三张旧表的列结构；删除 host_photo。业务数据由迁移前全库备份恢复。
"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_TABLE_SUFFIX = "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"

CREATE_HOST_PHOTO = """
CREATE TABLE host_photo (
    host_photo_id      BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    batch_id           BIGINT UNSIGNED NOT NULL,
    room_id            BIGINT UNSIGNED NOT NULL,
    photographer_role  VARCHAR(16) NOT NULL,
    photographer_name  VARCHAR(64) NOT NULL,
    photo_path         VARCHAR(500) NOT NULL,
    thumb_path         VARCHAR(500) NULL,
    shot_at            DATETIME NOT NULL,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (host_photo_id),
    KEY idx_host_photo_batch_room (batch_id, room_id, shot_at),
    CONSTRAINT fk_host_photo_batch FOREIGN KEY (batch_id)
        REFERENCES stocktake (batch_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_host_photo_room FOREIGN KEY (room_id)
        REFERENCES room (room_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) %s
""" % _TABLE_SUFFIX


def upgrade() -> None:
    op.execute(CREATE_HOST_PHOTO)
    op.execute("ALTER TABLE room_claim DROP COLUMN zone_color")
    op.execute("ALTER TABLE device_record DROP COLUMN zone_color")
    op.execute("ALTER TABLE stocktake DROP COLUMN batch_maps")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS host_photo")
    op.execute("ALTER TABLE room_claim ADD COLUMN zone_color VARCHAR(16) NULL AFTER room_id")
    op.execute("ALTER TABLE device_record ADD COLUMN zone_color VARCHAR(16) NULL AFTER floor")
    op.execute(
        "ALTER TABLE stocktake ADD COLUMN batch_maps JSON NULL "
        "COMMENT '批次地图条目数组[{map_id,path,uploaded_at,uploaded_by_name}]，随批次保存' "
        "AFTER batch_name"
    )
