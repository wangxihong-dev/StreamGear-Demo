# -*- coding: utf-8 -*-
"""全部 ORM 模型统一导入（alembic env.py 与应用共享）。"""
from app.db.models.asset_type_dict import AssetTypeDict
from app.db.models.device_record import DeviceRecord
from app.db.models.host_photo import HostPhoto
from app.db.models.room import Room
from app.db.models.room_claim import RoomClaim
from app.db.models.stocktake import Stocktake

__all__ = [
    "AssetTypeDict",
    "DeviceRecord",
    "HostPhoto",
    "Room",
    "RoomClaim",
    "Stocktake",
]
