# -*- coding: utf-8 -*-
"""0002 幂等种子数据：84 间预置直播间 + 11 类预置资产类型（database.md 第 8 节）。

- 显式 INSERT 语句（不用 ORM），避免后续模型变动影响历史迁移回放；
- INSERT IGNORE 依赖 uk_room_name / uk_dict_type_name 做幂等，
  可重复执行、部分执行后重跑都不产生重复。
"""
from sqlalchemy import bindparam, text

from alembic import op

# revision identifiers
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# 预置房间号段：(起始, 结束, 楼层)
ROOM_RANGES = [
    (7101, 7122, 71),
    (7201, 7231, 72),
    (7332, 7362, 73),
]

# 预置资产类型（插入顺序固定，业务逻辑不得依赖具体 id）
PRESET_ASSET_TYPES = [
    "补光灯", "相机", "镜头", "采集卡", "监视器",
    "支架", "麦克风", "路由器", "灯罩", "散热器", "观摩台",
]


def _room_rows() -> list[tuple[str, str, str, int, int]]:
    rows = []
    for start, end, floor in ROOM_RANGES:
        for no in range(start, end + 1):
            rows.append((str(no), str(no), "live_room", floor, 1))
    return rows


def upgrade() -> None:
    bind = op.get_bind()

    # 84 个预置房间（room_name=room_no=号段数字字符串）
    room_sql = (
        "INSERT IGNORE INTO room "
        "(room_name, room_no, room_type, floor, enabled) VALUES "
        "(:room_name, :room_no, :room_type, :floor, :enabled)"
    )
    bind.execute(
        text(room_sql),
        [
            {"room_name": name, "room_no": no, "room_type": rtype, "floor": floor, "enabled": en}
            for name, no, rtype, floor, en in _room_rows()
        ],
    )

    # 11 个预置资产类型
    type_sql = (
        "INSERT IGNORE INTO asset_type_dict (type_name, source, enabled) "
        "VALUES (:type_name, 'preset', 1)"
    )
    bind.execute(text(type_sql), [{"type_name": t} for t in PRESET_ASSET_TYPES])


def downgrade() -> None:
    bind = op.get_bind()

    bind.execute(
        text("DELETE FROM asset_type_dict WHERE type_name IN :names").bindparams(
            bindparam("names", expanding=True)
        ),
        {"names": PRESET_ASSET_TYPES},
    )
    room_names = [name for name, _, _, _, _ in _room_rows()]
    bind.execute(
        text("DELETE FROM room WHERE room_name IN :names").bindparams(
            bindparam("names", expanding=True)
        ),
        {"names": room_names},
    )
