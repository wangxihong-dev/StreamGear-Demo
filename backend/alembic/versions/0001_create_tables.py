# -*- coding: utf-8 -*-
"""0001 创建全部 5 张表、索引、外键、生成列（database.md 2~7 节）。

采用显式 DDL（autogenerate 对生成列/JSON/索引名是误判高发区，故人工逐字核对落地）。
"""
from alembic import op

# revision identifiers
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_TABLE_SUFFIX = "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"

CREATE_STOCKTAKE = """
CREATE TABLE stocktake (
    batch_id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    batch_type      VARCHAR(16)  NOT NULL COMMENT 'full_zone/daily',
    batch_name      VARCHAR(64)  NOT NULL,
    batch_date      DATE         NOT NULL COMMENT '批次日期',
    created_by_name VARCHAR(64)  NULL,
    closed_by_name  VARCHAR(64)  NULL,
    status          VARCHAR(16)  NOT NULL DEFAULT 'open',
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at       DATETIME     NULL,
    PRIMARY KEY (batch_id),
    UNIQUE KEY uk_stocktake_date_type (batch_date, batch_type),
    KEY idx_stocktake_type_date (batch_type, batch_date)
) %s
""" % _TABLE_SUFFIX

CREATE_ROOM = """
CREATE TABLE room (
    room_id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    room_name           VARCHAR(64)  NOT NULL COMMENT '显示名称，全局唯一',
    room_no             VARCHAR(32)  NULL COMMENT '业务编号',
    room_type           VARCHAR(16)  NOT NULL COMMENT 'live_room/storage/other',
    floor               INT          NULL,
    owner_store_manager VARCHAR(64)  NULL,
    enabled             TINYINT(1)   NOT NULL DEFAULT 1,
    remark              VARCHAR(255) NULL,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (room_id),
    UNIQUE KEY uk_room_name (room_name),
    KEY idx_room_filter (enabled, room_type, floor),
    KEY idx_room_owner (owner_store_manager)
) %s
""" % _TABLE_SUFFIX

CREATE_ROOM_CLAIM = """
CREATE TABLE room_claim (
    claim_id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    batch_id           BIGINT UNSIGNED NOT NULL,
    room_id            BIGINT UNSIGNED NOT NULL,
    zone_color         VARCHAR(16)  NULL,
    claim_type         VARCHAR(16)  NOT NULL DEFAULT 'zone',
    claimer_name       VARCHAR(64)  NOT NULL,
    status             VARCHAR(16)  NOT NULL DEFAULT 'active',
    claimed_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reassigned_to_name VARCHAR(64)  NULL,
    reassigned_by_name VARCHAR(64)  NULL,
    reassigned_at      DATETIME     NULL,
    active_key         BIGINT UNSIGNED
        GENERATED ALWAYS AS (CASE WHEN `status` = 'active' THEN room_id ELSE NULL END) STORED,
    PRIMARY KEY (claim_id),
    UNIQUE KEY uk_claim_active (batch_id, room_id, active_key),
    KEY idx_claim_batch_claimer (batch_id, claimer_name),
    KEY idx_claim_room (batch_id, room_id),
    KEY idx_claim_status (status),
    CONSTRAINT fk_claim_batch FOREIGN KEY (batch_id)
        REFERENCES stocktake (batch_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_claim_room FOREIGN KEY (room_id)
        REFERENCES room (room_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) %s
""" % _TABLE_SUFFIX

CREATE_DEVICE_RECORD = """
CREATE TABLE device_record (
    record_id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    batch_id               BIGINT UNSIGNED NOT NULL,
    batch_type             VARCHAR(16)  NOT NULL,
    room_id                BIGINT UNSIGNED NOT NULL,
    room_name_snapshot     VARCHAR(64)  NULL,
    room_no                VARCHAR(32)  NULL,
    room_type              VARCHAR(16)  NOT NULL,
    floor                  INT          NULL,
    zone_color             VARCHAR(16)  NULL,
    claim_type             VARCHAR(16)  NOT NULL,
    photographer_role      VARCHAR(16)  NOT NULL,
    photographer_name      VARCHAR(64)  NOT NULL,
    asset_no               VARCHAR(64)  NULL,
    asset_type             VARCHAR(64)  NOT NULL,
    asset_name             VARCHAR(255) NOT NULL,
    brand                  VARCHAR(128) NULL,
    sku                    VARCHAR(128) NULL,
    code_type              VARCHAR(16)  NOT NULL,
    confidence             VARCHAR(16)  NOT NULL,
    status                 VARCHAR(20)  NOT NULL DEFAULT 'normal',
    is_damaged             TINYINT(1)   NOT NULL DEFAULT 0,
    need_recheck           TINYINT(1)   NOT NULL DEFAULT 0,
    tag_photo_path         VARCHAR(500) NOT NULL,
    tag_thumb_path         VARCHAR(500) NULL,
    damage_photo_paths     JSON         NULL,
    damage_thumb_paths     JSON         NULL,
    damage_desc            VARCHAR(500) NULL,
    duplicate_ref_room     VARCHAR(64)  NULL,
    duplicate_ref_record_id BIGINT UNSIGNED NULL,
    ocr_raw_text           TEXT         NULL,
    retry_count            INT          NOT NULL DEFAULT 0,
    is_deleted             TINYINT(1)   NOT NULL DEFAULT 0,
    deleted_by_name        VARCHAR(64)  NULL,
    deleted_at             DATETIME(6)  NULL,
    dedup_key              DATETIME(6)
        GENERATED ALWAYS AS (IFNULL(deleted_at, '1970-01-01 00:00:00.000000')) STORED
        COMMENT '去重锚点：有效记录=固定常量(1970)，软删除=删除时刻(微秒)，解决唯一索引对NULL不生效',
    shot_at                DATETIME     NOT NULL,
    submitted_at           DATETIME     NULL,
    created_at             DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at             DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (record_id),
    UNIQUE KEY uk_record_dedup (batch_id, room_id, asset_no, dedup_key),
    KEY idx_record_room_list (batch_id, room_id, is_deleted),
    KEY idx_record_batch_asset (batch_id, asset_no),
    KEY idx_record_asset (asset_no),
    KEY idx_record_photographer (photographer_name, batch_id),
    KEY idx_record_status (batch_id, status),
    KEY idx_record_dashboard (batch_id, room_id, is_deleted, submitted_at),
    KEY idx_record_damaged (is_damaged),
    KEY idx_record_shot_at (shot_at),
    CONSTRAINT fk_record_batch FOREIGN KEY (batch_id)
        REFERENCES stocktake (batch_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_record_room FOREIGN KEY (room_id)
        REFERENCES room (room_id) ON DELETE RESTRICT ON UPDATE RESTRICT,
    CONSTRAINT fk_record_dupref FOREIGN KEY (duplicate_ref_record_id)
        REFERENCES device_record (record_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) %s
""" % _TABLE_SUFFIX

CREATE_ASSET_TYPE_DICT = """
CREATE TABLE asset_type_dict (
    dict_id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    type_name          VARCHAR(64)  NOT NULL,
    source             VARCHAR(16)  NOT NULL DEFAULT 'user',
    created_by_name    VARCHAR(64)  NULL,
    created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    enabled            TINYINT(1)   NOT NULL DEFAULT 1,
    merged_to_dict_id  BIGINT UNSIGNED NULL,
    PRIMARY KEY (dict_id),
    UNIQUE KEY uk_dict_type_name (type_name),
    KEY idx_dict_enabled (enabled, source),
    CONSTRAINT fk_dict_merged FOREIGN KEY (merged_to_dict_id)
        REFERENCES asset_type_dict (dict_id) ON DELETE RESTRICT ON UPDATE RESTRICT
) %s
""" % _TABLE_SUFFIX


def upgrade() -> None:
    # 被引用表先建：stocktake、room，再 room_claim/device_record（含外键）
    op.execute(CREATE_STOCKTAKE)
    op.execute(CREATE_ROOM)
    op.execute(CREATE_ROOM_CLAIM)
    op.execute(CREATE_DEVICE_RECORD)
    op.execute(CREATE_ASSET_TYPE_DICT)


def downgrade() -> None:
    # 反向删除（外键依赖顺序）
    op.execute("DROP TABLE IF EXISTS asset_type_dict")
    op.execute("DROP TABLE IF EXISTS device_record")
    op.execute("DROP TABLE IF EXISTS room_claim")
    op.execute("DROP TABLE IF EXISTS room")
    op.execute("DROP TABLE IF EXISTS stocktake")
