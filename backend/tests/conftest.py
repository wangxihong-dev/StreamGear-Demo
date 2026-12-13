# -*- coding: utf-8 -*-
"""
pytest 公共夹具。

- 测试库固定为 streamgear_test（需先 alembic upgrade head 建库，含 84 房间/11 类型种子）；
- 照片上传目录指向临时目录，不污染 uploads/；
- 每个用例结束清理事务数据（记录/认领/批次），保留种子房间与预置类型；
- 不启动 FastAPI lifespan（识别引擎不预热），识别相关用例 monkeypatch _recognize。
"""
import os
import tempfile
from pathlib import Path

# 必须在 import app 之前设置环境变量
_TEST_UPLOAD_DIR = Path(tempfile.mkdtemp(prefix="streamgear_test_uploads_"))
os.environ.setdefault(
    "DATABASE_URL",
    "mysql+pymysql://root:@127.0.0.1:3306/streamgear_test?charset=utf8mb4",
)
from sqlalchemy.engine import make_url

_test_db = make_url(os.environ["DATABASE_URL"])
if _test_db.database != "streamgear_test":
    raise RuntimeError("The backend test suite needs a dedicated database named streamgear_test.")
os.environ["UPLOAD_DIR"] = str(_TEST_UPLOAD_DIR)
os.environ["APP_ENV"] = "dev"
# 测试口令固定为默认值，避免开发机 .env 改了 ADMIN_PASSWORD 导致鉴权用例不稳定
# （环境变量优先级高于 .env；admin_client 夹具与 test_security 均按此默认口令）。
os.environ["ADMIN_PASSWORD"] = "change_me_admin"

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.db.models.device_record import DeviceRecord
from app.db.models.host_photo import HostPhoto
from app.db.models.room_claim import RoomClaim
from app.db.models.room import Room
from app.db.models.stocktake import Stocktake
from app.db.models.asset_type_dict import AssetTypeDict
from app.main import app

PREFIX = "/api/v1"


@pytest.fixture
def db():
    """每个用例一个独立 Session，并在结束后清理事务数据。"""
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture(autouse=True)
def _clean_db():
    """用例后清理：记录/认领/批次全部删除，新增房间与 user 类型字典删除，种子保留。"""
    yield
    s = SessionLocal()
    try:
        s.query(HostPhoto).delete(synchronize_session=False)
        s.query(DeviceRecord).update(
            {DeviceRecord.duplicate_ref_record_id: None}, synchronize_session=False
        )
        s.query(DeviceRecord).delete(synchronize_session=False)
        s.query(RoomClaim).delete(synchronize_session=False)
        s.query(Stocktake).delete(synchronize_session=False)
        # 自引用 fk_dict_merged RESTRICT：先清合并引用再删 user 类型
        s.query(AssetTypeDict).filter(AssetTypeDict.source == "user").update(
            {AssetTypeDict.merged_to_dict_id: None}, synchronize_session=False
        )
        s.query(AssetTypeDict).filter(AssetTypeDict.source == "user").delete(
            synchronize_session=False
        )
        s.query(Room).filter(Room.room_no.like("T%")).delete(synchronize_session=False)
        s.commit()
    finally:
        s.close()


@pytest.fixture
def client():
    """H5 视角（无 admin cookie）。不启动 lifespan（识别引擎由各用例 monkeypatch）。"""
    return TestClient(app)


@pytest.fixture
def admin_client():
    """后台视角（已登录 cookie）。不启动 lifespan。"""
    c = TestClient(app)
    r = c.post(f"{PREFIX}/admin/auth/login", json={"password": "change_me_admin"})
    assert r.json()["code"] == 0
    return c


# ---------------- 业务辅助函数 ----------------
def make_full_zone_batch(db, name="刘队长"):
    """幂等创建当天集中批次并返回。"""
    from app.services import batch_service
    return batch_service.create_full_zone_today(db, name)


def make_daily_batch(db):
    from app.services import batch_service
    return batch_service.get_or_create_daily(db)


def seed_rooms(db):
    """返回 {room_no: room_id}（种子 84 房间）。"""
    return {r.room_no: r.room_id for r in db.query(Room).all()}


def claim(db, batch_id, room_ids, name, _legacy_color=None, **kwargs):
    """直接走认领服务；忽略旧用例遗留的颜色位置参数。"""
    from app.services import claim_service
    from app.schemas.claim import ClaimSubmitBody

    body = ClaimSubmitBody(batch_id=batch_id,
                           claimer_name=name, room_ids=room_ids)
    return claim_service.submit_claims(db, body)


def make_record(db, batch, room, name="张三", *,
                asset_no="2091000001", status="normal",
                is_damaged=0, code_type="manual", confidence="manual",
                asset_type="采集卡", asset_name="采集卡",
                tag_photo_path=None, tag_thumb_path=None):
    """直接插入一条记录（绕过查重），供统计/消息/看板等用例。"""
    import datetime
    rec = DeviceRecord(
        batch_id=batch.batch_id,
        batch_type=batch.batch_type,
        room_id=room.room_id,
        room_no=room.room_no,
        room_type=room.room_type,
        floor=room.floor,
        claim_type="zone" if batch.batch_type == "full_zone" else "self",
        photographer_role="tech" if batch.batch_type == "full_zone" else "store_manager",
        photographer_name=name,
        asset_no=asset_no,
        asset_type=asset_type,
        asset_name=asset_name,
        brand=None,
        sku=None,
        code_type=code_type,
        confidence=confidence,
        status=status,
        is_damaged=is_damaged,
        need_recheck=0,
        tag_photo_path=tag_photo_path or "",
        tag_thumb_path=tag_thumb_path,
        ocr_raw_text=None,
        retry_count=0,
        is_deleted=0,
        shot_at=datetime.datetime.now(),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
